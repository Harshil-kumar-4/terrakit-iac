output "vpc_id" {
  description = "Provisioned AWS VPC ID."
  value       = aws_vpc.this.id
}

output "ecs_cluster_arn" {
  description = "ECS Fargate cluster ARN."
  value       = aws_ecs_cluster.this.arn
}

output "rds_endpoint" {
  description = "RDS PostgreSQL connection endpoint."
  value       = aws_db_instance.postgres.endpoint
}

output "cloudfront_domain_name" {
  description = "CloudFront edge distribution domain name."
  value       = aws_cloudfront_distribution.frontend.domain_name
}

output "workload_role_arn" {
  description = "IAM Task Role ARN."
  value       = aws_iam_role.workload.arn
}
