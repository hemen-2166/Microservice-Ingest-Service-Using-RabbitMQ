# Ingest-Microservice Stack

A modern, containerized data ingestion pipeline designed to stream, process, and persist transaction events in real-time. Built using RabbitMQ as the message broker, PostgreSQL as the relational data store, Python for the microservices, and Amazon S3 for raw payload archiving.

---

## Architecture Flow

```mermaid
graph TD
    A[Producer - Python] -->|Publish Order Event| B(RabbitMQ Queue)
    B -->|Consume Message| C[Consumer - Python]
    C -->|Insert Transaction| D[(PostgreSQL DB)]
    C -.->|Archive Raw JSON (Optional)| E[AWS S3 Bucket]
```

1. **Producer Service**: Generates mock transaction payloads (orders) at regular intervals and publishes them to a durable RabbitMQ queue.
2. **RabbitMQ Broker**: Handles queuing, message distribution, and durably guarantees delivery.
3. **Consumer Service**: Processes incoming messages, inserts formatted records into the PostgreSQL database, and uploads the raw payload to an S3 bucket if S3 archiving is enabled.
4. **PostgreSQL Database**: Persists processed structured orders for querying and reporting.
5. **Amazon S3**: Optional cloud storage bucket to archive historical raw event payloads.

---

## Repository Structure

```text
Ingest-Microservice/
├── consumer/
│   ├── Dockerfile         # Docker configuration for consumer service
│   ├── consumer.py        # Python script containing consumption & S3/DB logic
│   └── requirements.txt   # Python package dependencies
├── producer/
│   ├── Dockerfile         # Docker configuration for producer service
│   ├── producer.py        # Python script simulating transaction generation
│   └── requirements.txt   # Python package dependencies
├── .env                   # Configuration file (environment variables)
├── docker-compose.yml     # Multi-container orchestration definition
└── deployment_guide.md    # Detailed guide for deploying locally or on AWS EC2
```

---

## Local Development Quickstart

### Prerequisites
- [Docker & Docker Compose](https://www.docker.com/get-started) installed locally.

### Steps
1. **Clone & Navigate** to this project directory:
   ```bash
   cd Ingest-Microservice
   ```
2. **Configure Environment Variables**:
   Copy or configure the variables in `.env` (such as RabbitMQ logins, Postgres credentials, and S3 settings).
3. **Start the Stack**:
   ```bash
   docker compose up -d --build
   ```
4. **Verify Components**:
   - Access the RabbitMQ Management UI at `http://localhost:15672` (Default credentials: `user` / `password`).
   - Check container logs:
     ```bash
     docker compose logs -f
     ```

---

## Cloud & AWS EC2 Deployment

If you are deploying this stack to production or staging:
- The system is designed to run efficiently on an AWS EC2 **`t3.micro`** or **`t3.small`** instance.
- If you **already have an AWS Linux (Amazon Linux 2 / Amazon Linux 2023) or Ubuntu instance running**, please follow the step-by-step installation instructions in the [Deployment Guide](deployment_guide.md).

For step-by-step details on setting up EC2, attaching IAM roles for secure S3 access, configuring security groups, and installing Docker/Docker Compose on Amazon Linux or Ubuntu, see:
👉 **[AWS EC2 & Docker Deployment Guide](deployment_guide.md)**
