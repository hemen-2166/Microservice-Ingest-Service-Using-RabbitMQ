1. EC2 Instance Setup
Launched an Amazon Linux 2023 EC2 instance.

Ensured the instance had:

Correct VPC + subnet

Security group rules for SSH, RabbitMQ, Postgres (as needed)

IMDSv2 enabled (default on AL2023)

Connected using SSM Session Manager (no SSH keys needed).


2. IAM Role + Instance Profile for EC2
Created an IAM role for EC2 with:

AmazonS3FullAccess

AmazonSSMManagedInstanceCore

Attached the IAM role to the EC2 instance (instance profile).

Verified the role was active using:

Code
curl http://169.254.169.254/latest/meta-data/iam/security-credentials/

Confirmed temporary credentials were being issued correctly.

3. S3 Bucket Setup
Created S3 bucket: s3-bucket-dynatrace-test

Verified EC2 access to S3 using:

Code
aws s3 ls
Uploaded files from EC2 to S3 and vice‑versa.

4. Fixing SSM Session Manager Environment
Understood that SSM logs you in as ssm-user, not ec2-user.

Identified restricted directories (/usr/bin, /home/ec2-user).

Switched to a writable directory:

Code
cd /home/ssm-user
Used this directory for all project files.

5. Transferring Project Files from Windows → EC2
Zipped your project on Windows:

Code
ingest.zip
Uploaded to S3 using AWS CLI on Windows.

Downloaded on EC2:

Code
aws s3 cp s3://s3-bucket-dynatrace-test/ingest.zip .
unzip ingest.zip

6. Docker Installation & Configuration
Installed Docker on Amazon Linux 2023.

Started and enabled Docker:

Code
sudo systemctl start docker
sudo systemctl enable docker
Added ec2-user to docker group (initially).

Later added ssm-user to docker group:

Code
sudo usermod -aG docker ssm-user
Restarted SSM session to apply group membership.
Fixed Docker socket permissions when needed:

Code
sudo chmod 666 /var/run/docker.sock

7. Docker Compose Installation
Attempted DNF installation (not supported on AL2023).

Installed Docker Compose manually (binary method).

Verified:
Code
docker compose version

8. Preparing Microservice for Deployment
Extracted project into /home/ssm-user/Ingest-Microservice.

Modified .env file with correct environment variables.

Ensured docker-compose.yml and .env were in the same directory.

9. Running the Microservice
Started the service using:

Code
docker compose up -d

Verified containers:
Code
docker ps