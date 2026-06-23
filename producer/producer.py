import os
import time
import json
import random
import uuid
from datetime import datetime
import pika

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
    
    # Retry logic for connecting to RabbitMQ
    while True:
        try:
            print(f"Connecting to RabbitMQ at {host}:{port}...")
            connection = pika.BlockingConnection(parameters)
            return connection
        except pika.exceptions.AMQPConnectionError as e:
            print(f"RabbitMQ connection failed: {e}. Retrying in 5 seconds...")
            time.sleep(5)

def generate_order_event():
    products = [
        {"id": "PROD-001", "name": "Wireless Mouse", "price": 29.99},
        {"id": "PROD-002", "name": "Mechanical Keyboard", "price": 89.99},
        {"id": "PROD-003", "name": "USB-C Hub", "price": 34.50},
        {"id": "PROD-004", "name": "27-inch Monitor", "price": 249.99},
        {"id": "PROD-005", "name": "Noise Cancelling Headphones", "price": 120.00}
    ]
    
    product = random.choice(products)
    quantity = random.randint(1, 3)
    total_amount = round(product["price"] * quantity, 2)
    
    event = {
        "event_id": str(uuid.uuid4()),
        "order_id": str(uuid.uuid4())[:8].upper(),
        "user_id": f"USR-{random.randint(1000, 9999)}",
        "product_id": product["id"],
        "product_name": product["name"],
        "price": product["price"],
        "quantity": quantity,
        "total_amount": total_amount,
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "status": random.choice(["COMPLETED", "COMPLETED", "COMPLETED", "PENDING", "CANCELLED"])
    }
    return event

def main():
    queue_name = os.getenv("RABBITMQ_QUEUE", "order_stream")
    interval = int(os.getenv("PRODUCE_INTERVAL_SECONDS", 5))

    connection = get_rabbitmq_connection()
    channel = connection.channel()

    # Declare queue as durable
    channel.queue_declare(queue=queue_name, durable=True)
    print(f"Queue '{queue_name}' is declared and ready.")

    try:
        while True:
            event = generate_order_event()
            payload = json.dumps(event)
            
            channel.basic_publish(
                exchange="",
                routing_key=queue_name,
                body=payload,
                properties=pika.BasicProperties(
                    delivery_mode=2,  # make message persistent
                    content_type='application/json'
                )
            )
            print(f"[{datetime.now().strftime('%H:%M:%S')}] Sent Order Event: {event['order_id']} | Total: ${event['total_amount']}")
            time.sleep(interval)
            
    except KeyboardInterrupt:
        print("Stopping Producer...")
    finally:
        if connection and not connection.is_closed:
            connection.close()
            print("RabbitMQ connection closed.")

if __name__ == "__main__":
    main()
