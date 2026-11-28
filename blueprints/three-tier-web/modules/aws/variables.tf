variable "environment_name" {
  description = "Logical environment identifier."
  type        = string
}

variable "region" {
  description = "Target AWS region."
  type        = string
}

variable "workload" {
  description = "Terrakit workload archetype."
  type        = string
  default     = "three-tier-web"
}

variable "security_posture" {
  description = "Security posture contract (public_rapid or enterprise_hardened)."
  type        = string
}

variable "availability_tier" {
  description = "Availability tier (dev_lean, balanced, prod_ha)."
  type        = string
}

variable "enable_private_endpoints" {
  description = "Provision VPC Interface Endpoints (PrivateLink) and keep workloads private."
  type        = bool
}

variable "enable_waf" {
  description = "Provision AWS WAFv2 managed OWASP WebACL."
  type        = bool
}

variable "enable_kms_cmk" {
  description = "Encrypt RDS, Secrets Manager, S3, and CloudWatch with Customer-Managed KMS keys."
  type        = bool
}

variable "secretless_oidc" {
  description = "Enforce GitHub OIDC federation, IAM Task Roles, and IAM DB Authentication."
  type        = bool
  default     = true
}

variable "tls_enforced" {
  description = "Enforce HTTPS-only ingress and SSL-required database connections."
  type        = bool
  default     = true
}

variable "high_availability" {
  description = "Enable Multi-AZ RDS and multi-subnet task redundancy."
  type        = bool
}

variable "min_replicas" {
  description = "Minimum running container tasks."
  type        = number
}

variable "max_replicas" {
  description = "Maximum autoscaling container tasks."
  type        = number
}

variable "backup_retention_days" {
  description = "RDS automated backup retention period in days."
  type        = number
}

variable "component_skus" {
  description = "Pinned catalog SKU identifiers keyed by Terrakit component category."
  type        = map(string)
}

variable "container_image" {
  description = "Container image URI deployed to ECS Fargate."
  type        = string
  default     = "public.ecr.aws/nginx/nginx:stable-alpine"
}

variable "common_tags" {
  description = "Standard FinOps and governance tags."
  type        = map(string)
  default     = {}
}
