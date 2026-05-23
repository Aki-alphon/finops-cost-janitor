variable "aws_region" {
  type        = string
  description = "The AWS region to deploy resources"
  default     = "us-east-1"
}

variable "environment" {
  type        = string
  description = "The deployment environment"
  default     = "staging"
}

variable "project" {
  type        = string
  description = "The project name"
  default     = "NimbusKart"
}

variable "owner" {
  type        = string
  description = "The owner/team responsible for the resources"
  default     = "FinOps"
}

variable "ssh_ingress_cidr" {
  type        = string
  description = "The IP range allowed to access EC2 instances via SSH (port 22)."
  default     = "10.20.0.0/16"
}
