variable "project_id" {
  description = "Target Google Cloud Project ID."
  type        = string
  default     = "terrakit-blueprint-validation"
}

variable "environment_name" {
  description = "Logical environment identifier."
  type        = string
}

variable "region" {
  description = "Target Google Cloud region."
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
  description = "Restrict Cloud SQL to Private IP/PSC and Cloud Run to Internal LB ingress."
  type        = bool
}

variable "enable_waf" {
  description = "Provision Cloud Armor OWASP preconfigured WAF security policy."
  type        = bool
}

variable "enable_kms_cmk" {
  description = "Encrypt Cloud SQL, Cloud Run, and GCS with Cloud KMS CMEK."
  type        = bool
}

variable "secretless_oidc" {
  description = "Enforce Workload Identity Federation and IAM Database Authentication."
  type        = bool
  default     = true
}

variable "tls_enforced" {
  description = "Enforce SSL/TLS across edge and database connections."
  type        = bool
  default     = true
}

variable "high_availability" {
  description = "Enable Regional HA Cloud SQL and multi-instance Cloud Run."
  type        = bool
}

variable "min_replicas" {
  description = "Minimum Cloud Run v2 instances."
  type        = number
}

variable "max_replicas" {
  description = "Maximum Cloud Run v2 autoscaling instances."
  type        = number
}

variable "backup_retention_days" {
  description = "Cloud SQL automated backup retention count."
  type        = number
}

variable "component_skus" {
  description = "Pinned catalog SKU identifiers keyed by Terrakit component category."
  type        = map(string)
}

variable "container_image" {
  description = "Container image URI deployed to Cloud Run v2."
  type        = string
  default     = "us-docker.pkg.dev/cloudrun/container/hello"
}

variable "common_tags" {
  description = "Standard FinOps and governance labels."
  type        = map(string)
  default     = {}
}
