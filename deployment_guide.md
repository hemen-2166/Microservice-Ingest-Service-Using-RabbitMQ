# AWS EC2 & Docker Deployment Guide

This guide walks you through provisioning the AWS infrastructure, installing dependencies, configuring IAM roles for S3, and deploying the microservices on a Linux EC2 instance.

---

> [!NOTE]
> **Pre-deployed EC2 instance (`t3.micro`)**:
> If you already have an AWS Linux (Amazon Linux 2 / Amazon Linux 2023) or Ubuntu `t3.micro` instance deployed, you can skip **Step 1: C (Launch Linux EC2 Instance)**.
> However, make sure to:
> 1. Attach the IAM Role to your existing instance (**Step 1: D**).
> 2. Ensure your instance's Security Group has ports `22` (SSH) and `15672` (RabbitMQ Management Console) open (**Step 1: C.6**).

---

## Architecture Flow Recap
1. **Producer** (running in Docker on Linux EC2) generates order JSON objects.
2. **RabbitMQ** (running in Docker on Linux EC2) acts as the queue message broker.
3. **Consumer** (running in Docker on Linux EC2) processes data and inserts it into **PostgreSQL** (running in Docker on Linux EC2).
4. **S3 Bucket** (AWS Cloud) archives raw payloads if configured.

---

## Step 1: Provision AWS Resources

### A. AWS S3 Bucket (Optional)
If you wish to archive raw payloads:
1. Log in to the **AWS Management Console**.
2. Navigate to **S3** and click **Create bucket**.
3. Choose a unique name (e.g., `streaming-poc-archive-<your-name>`), select your preferred region, and click **Create bucket** (leaving default settings).

### B. IAM Role for S3 Access (Recommended Security Practice)
Rather than writing AWS Access Keys inside files, we assign an **IAM Instance Profile** to the EC2 instance:
1. Navigate to **IAM** > **Roles** and click **Create role**.
2. Choose **AWS service** as the trusted entity and **EC2** as the use case.
3. Search for and check the **AmazonS3FullAccess** policy (or create a custom policy restricting access to your specific bucket).
4. Name the role `EC2-S3-Streaming-Access` and click **Create role**.

### C. Launch Linux EC2 Instance
1. Navigate to **EC2** and click **Launch instance**.
2. **Name**: `streaming-processor-linux`
3. **Application and OS Image (AMI)**: Select **Amazon Linux 2023** (or **Ubuntu Server 22.04 LTS**).
4. **Instance Type**: `t3.micro` or `t3.small` (t3.micro is eligible for Free Tier).
5. **Key Pair**: Select or create a key pair (`.pem` file) to SSH into the instance.
6. **Network Settings**:
   - Ensure **Auto-assign public IP** is enabled.
   - Select **Create security group**.
   - Configure **Inbound Security Group Rules**:
     - **Rule 1 (SSH)**: Port `22` allowed from `My IP` (for secure shell access).
     - **Rule 2 (RabbitMQ Management)**: Port `15672` allowed from `My IP` or `Anywhere` (so you can access the broker web UI).
     - **Rule 3 (Postgres - Optional)**: Port `5432` allowed from `My IP` (only if you want to connect to the DB directly from your local PC using DBeaver or pgAdmin).
7. Click **Launch instance**.

### D. Attach IAM Role to EC2
1. Go to your **EC2 Instances list** on the AWS Console.
2. Select your newly launched (or existing) instance.
3. Click **Actions** > **Security** > **Modify IAM role**.
4. Select `EC2-S3-Streaming-Access` from the list and click **Update IAM role**.

---

## Step 2: Install Docker on the Linux EC2 Instance

Depending on the operating system of your EC2 instance, follow **Option A** (Amazon Linux) or **Option B** (Ubuntu).

### Option A: Amazon Linux 2023 / Amazon Linux 2

1. Open your terminal (or PowerShell on Windows) and SSH into your EC2 instance using the `ec2-user` username:
   ```bash
   ssh -i /path/to/your-key.pem ec2-user@<EC2-PUBLIC-IP>
   ```
2. Update packages and install Docker:
   * **For Amazon Linux 2023**:
     ```bash
     sudo dnf update -y
     sudo dnf install -y docker
     ```
   * **For Amazon Linux 2**:
     ```bash
     sudo yum update -y
     sudo amazon-linux-extras install docker -y
     ```
3. Start the Docker service and enable it to run on boot:
   ```bash
   sudo systemctl start docker
   sudo systemctl enable docker
   ```
4. Add the `ec2-user` user to the `docker` group so you don't need `sudo` for every docker command:
   ```bash
   sudo usermod -aG docker ec2-user
   ```
5. Install the Docker Compose Plugin:
   * **For Amazon Linux 2023**:
     ```bash
     sudo curl -L "https://github.com/docker/compose/releases/download/v2.27.0/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose

     sudo chmod +x /usr/local/bin/docker-compose
     docker-compose version
     ```
   * **For Amazon Linux 2**:
     ```bash
     sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
     sudo chmod +x /usr/local/bin/docker-compose
     ```
6. **Crucial**: Log out of the SSH session and log back in to apply group changes:
   ```bash
   exit
   ssh -i /path/to/your-key.pem ec2-user@<EC2-PUBLIC-IP>
   ```
7. Verify installation:
   ```bash
   docker --version
   docker compose version
   ```

---

### Option B: Ubuntu Server

1. Open your terminal (or PowerShell on Windows) and SSH into your EC2 instance using the `ubuntu` username:
   ```bash
   ssh -i /path/to/your-key.pem ubuntu@<EC2-PUBLIC-IP>
   ```
2. Update the package database and install Docker:
   ```bash
   # Update packages
   sudo apt-get update -y

   # Install Docker prerequisites
   sudo apt-get install -y ca-certificates curl gnupg lsb-release

   # Add Docker’s official GPG key
   sudo mkdir -p /etc/apt/keyrings
   curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg

   # Set up the stable repository
   echo \
     "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu \
     $(lsb_release -cs) stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

   # Install Docker Engine & Docker Compose
   sudo apt-get update -y
   sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin
   ```
3. Start the Docker service and enable it:
   ```bash
   sudo systemctl start docker
   sudo systemctl enable docker
   sudo usermod -aG docker ubuntu
   ```
4. **Crucial**: Log out of the SSH session and log back in to apply group changes:
   ```bash
   exit
   ssh -i /path/to/your-key.pem ubuntu@<EC2-PUBLIC-IP>
   ```
5. Verify installation:
   ```bash
   docker --version
   docker compose version
   ```

---

## Step 3: Transfer Project Files to EC2

You can transfer the code files from your local computer to the EC2 instance using **SCP (Secure Copy Protocol)**.

From your local machine, run the appropriate command depending on your EC2 operating system (make sure you run this from the parent directory of `Ingest-Microservice`):

### For Amazon Linux:
```bash
scp -i /path/to/your-key.pem -r Ingest-Microservice ec2-user@<EC2-PUBLIC-IP>:~/
```

### For Ubuntu:
```bash
scp -i /path/to/your-key.pem -r Ingest-Microservice ubuntu@<EC2-PUBLIC-IP>:~/
```
*(Alternatively, you can initialize a git repository in `Ingest-Microservice`, push it to a private GitHub repository, and clone it on the EC2 instance.)*

---

## Step 4: Run the Microservice Stack

1. SSH back into the EC2 instance (if not already connected).
2. Change directory to the transferred folder:
   ```bash
   cd ~/Ingest-Microservice
   ```
3. (Optional) Edit the `.env` file to configure AWS S3 details:
   ```bash
   nano .env
   ```
   Modify `ENABLE_S3_ARCHIVE=true` and `AWS_S3_BUCKET_NAME=your-s3-bucket-name` if S3 archiving is desired. Press `Ctrl+O` then `Enter` to save, and `Ctrl+X` to exit.
4. Build and start all services in the background:
   ```bash
   docker compose up -d --build
   ```

---

## Step 5: Verify & Monitor Ingestion

### A. Monitor Container Logs
Check the status of your microservices by printing the logs:
```bash
# Follow all container logs
docker compose logs -f

# Follow only the producer logs
docker-compose logs -f producer

# Follow only the consumer logs
docker-compose logs -f consumer
```
You should see:
- `streaming_rabbitmq` starting up.
- `streaming_postgres` initializing the database.
- `producer` logging: `Sent Order Event: ORDER-XXXX | Total: $XX.XX` every 5 seconds.
- `consumer` logging: `Processing Order: ORDER-XXXX` followed by `Successfully processed and stored order`.

### B. Access RabbitMQ Management Console
1. Open your web browser and go to `http://<EC2-PUBLIC-IP>:15672`.
2. Login with the credentials defined in `.env` (default is Username: `user`, Password: `password`).
3. You can view real-time charts showing message rates, active connections, and queue depths.

### C. Connect directly to PostgreSQL inside the Container
To verify the database contains the streamed records:
1. Access the PostgreSQL client CLI inside the running database container:
   ```bash
   docker exec -it streaming_postgres psql -U postgres -d streaming_db
   ```
2. Query the `orders` table to view the newest events:
   ```sql
   -- List the 10 most recent orders
   SELECT order_id, product_name, price, quantity, total_amount, event_timestamp, status 
   FROM orders 
   ORDER BY processed_at DESC 
   LIMIT 10;

   -- Get aggregated statistics of completed transactions
   SELECT status, COUNT(*), SUM(total_amount) 
   FROM orders 
   GROUP BY status;

   -- Exit the PostgreSQL prompt
   \q
   ```

### D. Verify S3 Archives (If Enabled)
Go to your AWS console and open your S3 bucket. You should see folder structures like:
`raw_orders/year=2026/month=06/day=17/` populated with individual `.json` event files.

---

## Step 6: How to Shut Down

If you need to stop the streaming ingestion:
```bash
# Stop and remove containers, keeping the DB volumes intact
docker compose down

# Stop and remove containers AND wipe out postgres database data
docker compose down -v
```
