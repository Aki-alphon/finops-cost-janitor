output "vpc_id" {
  description = "The ID of the VPC"
  value       = module.network.vpc_id
}

output "subnet_ids" {
  description = "The IDs of the public subnets"
  value       = module.network.subnet_ids
}

output "bucket_name" {
  description = "The name of the app logs S3 bucket"
  value       = aws_s3_bucket.app_logs.id
}

output "orphan_ebs_volume_id" {
  description = "The ID of the unattached orphan EBS volume"
  value       = aws_ebs_volume.orphan_volume.id
}

output "orphan_eip_allocation_id" {
  description = "The Allocation ID of the unassociated orphan EIP"
  value       = aws_eip.orphan_eip.id
}

output "untagged_eip_allocation_id" {
  description = "The Allocation ID of the untagged EIP"
  value       = aws_eip.untagged_eip.id
}

output "protected_ebs_volume_id" {
  description = "The ID of the protected unattached EBS volume"
  value       = aws_ebs_volume.protected_orphan_volume.id
}

output "protected_eip_allocation_id" {
  description = "The Allocation ID of the protected unassociated EIP"
  value       = aws_eip.protected_orphan_eip.id
}
