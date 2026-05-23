variable "vpc_cidr" {
  type        = string
  description = "The CIDR block for the VPC"
  default     = "10.20.0.0/16"
}

variable "subnet_cidrs" {
  type        = list(string)
  description = "The CIDR blocks for the subnets"
  default     = ["10.20.1.0/24", "10.20.2.0/24"]
}

variable "availability_zones" {
  type        = list(string)
  description = "The availability zones to deploy subnets into"
  default     = ["us-east-1a", "us-east-1b"]
}

variable "tags" {
  type        = map(string)
  description = "Common resource tags"
  default     = {}
}
