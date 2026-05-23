terraform {
  required_version = ">= 1.0.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region                      = var.aws_region
  access_key                  = "test"
  secret_key                  = "test"
  skip_credentials_validation = true
  skip_metadata_api_check     = true
  skip_requesting_account_id  = true
  s3_use_path_style           = true

  # Redirect resource management to LocalStack endpoint instead of live AWS
  endpoints {
    ec2            = "http://localhost:4566"
    s3             = "http://localhost:4566"
    sts            = "http://localhost:4566"
    iam            = "http://localhost:4566"
    route53        = "http://localhost:4566"
    apigateway     = "http://localhost:4566"
    cloudwatch     = "http://localhost:4566"
    dynamodb       = "http://localhost:4566"
    lambda         = "http://localhost:4566"
    sns            = "http://localhost:4566"
    sqs            = "http://localhost:4566"
    redshift       = "http://localhost:4566"
    rds            = "http://localhost:4566"
    elasticache    = "http://localhost:4566"
    kinesis        = "http://localhost:4566"
    kms            = "http://localhost:4566"
    firehose       = "http://localhost:4566"
    secretsmanager = "http://localhost:4566"
  }
}

locals {
  common_tags = {
    Project     = var.project
    Environment = var.environment
    Owner       = var.owner
    ManagedBy   = "terraform"
  }
}

# Network Setup
module "network" {
  source = "./modules/network"

  vpc_cidr           = "10.20.0.0/16"
  subnet_cidrs       = ["10.20.1.0/24", "10.20.2.0/24"]
  availability_zones = ["${var.aws_region}a", "${var.aws_region}b"]
  tags               = local.common_tags
}

# Security Group
resource "aws_security_group" "web_sg" {
  name        = "${var.project}-${var.environment}-web-sg"
  description = "Security group for staging web tier"
  vpc_id      = module.network.vpc_id

  ingress {
    description = "Allow inbound HTTP"
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  ingress {
    description = "Allow inbound HTTPS"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  # Hardened Ingress Rule
  ingress {
    description = "Allow inbound SSH (Secure Default)"
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = [var.ssh_ingress_cidr]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = merge(
    local.common_tags,
    {
      Name = "${var.project}-${var.environment}-web-sg"
    }
  )
}

# Healthy Active Servers
resource "aws_instance" "web" {
  count                  = 2
  ami                    = "ami-0c55b159cbfafe1f0"
  instance_type          = "t3.micro"
  subnet_id              = module.network.subnet_ids[count.index]
  vpc_security_group_ids = [aws_security_group.web_sg.id]

  tags = merge(
    local.common_tags,
    {
      Name = "${var.project}-${var.environment}-web-server-${count.index + 1}"
      Tier = "web"
    }
  )
}

# Healthy Logs Bucket
resource "aws_s3_bucket" "app_logs" {
  bucket = "${lower(var.project)}-${var.environment}-app-logs-bucket"

  tags = merge(
    local.common_tags,
    {
      Name = "${var.project}-${var.environment}-app-logs"
    }
  )
}

resource "aws_s3_bucket_versioning" "app_logs_versioning" {
  bucket = aws_s3_bucket.app_logs.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "app_logs_lifecycle" {
  count = 0
  bucket = aws_s3_bucket.app_logs.id

  rule {
    id     = "expire-noncurrent-versions"
    status = "Enabled"

    filter {}

    noncurrent_version_expiration {
      noncurrent_days = 30
    }
  }
}

# 1. Orphan EBS Volume (Wasted GP3 storage)
resource "aws_ebs_volume" "orphan_volume" {
  availability_zone = "${var.aws_region}a"
  size              = 10
  type              = "gp3"

  tags = merge(
    local.common_tags,
    {
      Name = "${var.project}-${var.environment}-orphan-ebs"
    }
  )
}

# 2. Orphan Elastic IP (Unassociated EIP)
resource "aws_eip" "orphan_eip" {
  domain = "vpc"

  tags = merge(
    local.common_tags,
    {
      Name = "${var.project}-${var.environment}-orphan-eip"
    }
  )
}

# 3. Non-Compliant Orphan Elastic IP (Missing Owner tag!)
resource "aws_eip" "untagged_eip" {
  domain = "vpc"

  tags = {
    Project     = var.project
    Environment = var.environment
    ManagedBy   = "terraform"
    Name        = "${var.project}-${var.environment}-untagged-eip"
  }
}

# 4. Protected Orphan Volume (Will not be pruned)
resource "aws_ebs_volume" "protected_orphan_volume" {
  availability_zone = "${var.aws_region}a"
  size              = 15
  type              = "gp3"

  tags = merge(
    local.common_tags,
    {
      Name      = "${var.project}-${var.environment}-protected-ebs"
      Protected = "true"
    }
  )
}

# 5. Protected Orphan Elastic IP (Will not be pruned)
resource "aws_eip" "protected_orphan_eip" {
  domain = "vpc"

  tags = merge(
    local.common_tags,
    {
      Name      = "${var.project}-${var.environment}-protected-eip"
      Protected = "true"
    }
  )
}
