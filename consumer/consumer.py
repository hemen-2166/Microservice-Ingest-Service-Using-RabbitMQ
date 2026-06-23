import os
import sys
import time
import json
from datetime import datetime
import psycopg2
import pika
import boto3
from botocore.exceptions import BotoCoreError, ClientError

# Global AWS S3 client configurations
s3_client = None
s3_bucket = None
enable_s3 = False

def init_s3():
    global s3_client, s3_bucket, enable_s3
    enable_s3 = os.getenv("ENABLE_S3_ARCHIVE", "false").lower() == "true"
    s3_bucket = os.getenv("AWS_S3_BUCKET_NAME")
    region = os.getenv("AWS_REGION", "us-east-1")

    if enable_s3:
        if not s3_bucket:
            print("S3 Archiving is enabled, but AWS_S3_BUCKET_NAME is not set. S3 archive will be disabled.")
            enable_s3 = False
            return
        
        try:
            # Boto3 will check standard environment variables or instance IAM profile
            print(f"Initializing AWS S3 client (Region: {region}, Bucket: {s3_bucket})...")
            s3_client = boto3.client("s3", region_name=region)
            print("AWS S3 client initialized successfully.")
        except Exception as e:
            print(f"Failed to initialize AWS S3 client: {e}. S3 archive will be disabled.")
            enable_s3 = False

def upload_to_s3(event_id, payload_str):
    if not enable_s3 or not s3_client:
        return
    
    # Path format: raw_orders/year=YYYY/month=MM/day=DD/event_id.json
    now = datetime.utcnow()
    s3_key = f"raw_orders/year={now.strftime('%Y')}/month={now.strftime('%m')}/day={now.strftime('%d')}/{event_id}.json"
    
    try:
        s3_client.put_object(
            Bucket=s3_bucket,
            Key=s3_key,
            Body=payload_str,
            ContentType="application/json"
        )
        print(f"Archived event {event_id} to S3 at s3://{s3_bucket}/{s3_key}")
    except (BotoCoreError, ClientError) as e:
        print(f"Failed to archive event {event_id} to S3: {e}")

def get_db_connection():
    db_host = os.getenv("DB_HOST", "localhost")
    db_port = int(os.getenv("DB_PORT", 5432))
    db_user = os.getenv("DB_USER", "postgres")
    db_password = os.getenv("DB_PASSWORD", "postgrespassword")
    db_name = os.getenv("DB_NAME", "streaming_db")

    # Retry logic for Database connection
    while True:
        try:
            print(f"Connecting to database at {db_host}:{db_port}...")
            conn = psycopg2.connect(
                host=db_host,
                port=db_port,
                user=db_user,
                password=db_password,
                dbname=db_name
            )
            return conn
        except psycopg2.OperationalError as e:
            print(f"Database connection failed: {e}. Retrying in 5 seconds...")
            time.sleep(5)

def init_db(conn):
    try:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS orders (
                    id SERIAL PRIMARY KEY,
                    event_id VARCHAR(50) UNIQUE NOT NULL,
                    order_id VARCHAR(50) NOT NULL,
                    user_id VARCHAR(50) NOT NULL,
                    product_id VARCHAR(50) NOT NULL,
                    product_name VARCHAR(100) NOT NULL,
                    price NUMERIC(10, 2) NOT NULL,
                    quantity INT NOT NULL,
                    total_amount NUMERIC(10, 2) NOT NULL,
                    event_timestamp TIMESTAMP WITH TIME ZONE NOT NULL,
                    status VARCHAR(20) NOT NULL,
                    processed_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
                );
            """)
            conn.commit()
            print("Database tables initialized successfully.")
    except Exception as e:
        print(f"Error creating database table: {e}")
        conn.rollback()
        sys.exit(1)

def get_rabbitmq_connection():
    host = os.getenv("RABBITMQ_HOST", "localhost")
    port = int(os.getenv("RABBITMQ_PORT", 5672))
    user = os.getenv("RABBITMQ_USER", "user")
    password = os.getenv("RABBITMQ_PASS", "password")

    credentials = pika.PlainCredentials(user, password)
    parameters = pika.ConnectionParameters(
        host=host,
        port=port,
        credentials=credentials,
        connection_attempts=10,
        retry_delay=5
    )

    while True:
        try:
            print(f"Connecting to RabbitMQ at {host}:{port}...")
            connection = pika.BlockingConnection(parameters)
            return connection
        except pika.exceptions.AMQPConnectionError as e:
            print(f"RabbitMQ connection failed: {e}. Retrying in 5 seconds...")
            time.sleep(5)

def callback(ch, method, properties, body, db_conn):
    try:
        # 1. Parse JSON payload
        payload_str = body.decode('utf-8')
        event = json.loads(payload_str)
        
        event_id = event.get("event_id")
        order_id = event.get("order_id")
        user_id = event.get("user_id")
        product_id = event.get("product_id")
        product_name = event.get("product_name")
        price = event.get("price")
        quantity = event.get("quantity")
        total_amount = event.get("total_amount")
        timestamp_str = event.get("timestamp")
        status = event.get("status")
        
        print(f"Processing Order: {order_id} | Product: {product_name} | User: {user_id}")

        # 2. Insert into PostgreSQL
        with db_conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO orders (
                    event_id, order_id, user_id, product_id, product_name, 
                    price, quantity, total_amount, event_timestamp, status
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (event_id) DO NOTHING;
                """,
                (event_id, order_id, user_id, product_id, product_name, 
                 price, quantity, total_amount, timestamp_str, status)
            )
            db_conn.commit()

        # 3. Upload raw payload to AWS S3 (if enabled)
        upload_to_s3(event_id, payload_str)

        # 4. Acknowledge message
        ch.basic_ack(delivery_tag=method.delivery_tag)
        print(f"Successfully processed and stored order {order_id}")

    except json.JSONDecodeError as e:
        print(f"Failed to parse JSON message: {e}. Message will be rejected.")
        # Ack to avoid queue blockage if message format is invalid (or send to Dead Letter Exchange)
        ch.basic_ack(delivery_tag=method.delivery_tag)
    except psycopg2.DatabaseError as e:
        print(f"Database error while saving transaction: {e}. Rolling back...")
        db_conn.rollback()
        # Nack message and requeue so it can be retried later
        ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
        time.sleep(2)  # slow down consumption slightly during db failure
    except Exception as e:
        print(f"Unexpected error processing message: {e}")
        ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)

def main():
    queue_name = os.getenv("RABBITMQ_QUEUE", "order_stream")

    # Initialize components
    init_s3()
    
    db_conn = get_db_connection()
    init_db(db_conn)

    rmq_conn = get_rabbitmq_connection()
    channel = rmq_conn.channel()

    # Declare durable queue (in case broker wasn't initialized)
    channel.queue_declare(queue=queue_name, durable=True)
    
    # Pre-fetch 1 message at a time to distribute load fairly
    channel.basic_qos(prefetch_count=1)
    
    # Bind consumption handler
    on_message_callback = lambda ch, method, properties, body: callback(ch, method, properties, body, db_conn)
    channel.basic_consume(queue=queue_name, on_message_callback=on_message_callback)

    print("Consumer is ready and waiting for messages. Press Ctrl+C to exit.")
    
    try:
        channel.start_consuming()
    except KeyboardInterrupt:
        print("Stopping Consumer...")
    finally:
        if rmq_conn and not rmq_conn.is_closed:
            rmq_conn.close()
        if db_conn:
            db_conn.close()
        print("Connections closed.")

if __name__ == "__main__":
    main()
