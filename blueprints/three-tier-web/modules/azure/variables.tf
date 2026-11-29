variable "environment_name" {
  description = "Logical environment identifier (e.g. dev, staging, prod, main)."
  type        = string
}

variable "region" {
  description = "Azure region for regional resources."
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
  description = "Isolate data/control planes on private VNet endpoints and disable public access."
  type        = bool
}

variable "enable_waf" {
  description = "Attach managed OWASP WAF policy at Azure Front Door edge."
  type        = bool
}

variable "enable_kms_cmk" {
  description = "Use Key Vault Premium HSM-backed Customer-Managed Keys."
  type        = bool
}

variable "secretless_oidc" {
  description = "Enforce Managed Identity and GitHub OIDC federation (zero static secrets)."
  type        = bool
  default     = true
}

variable "tls_enforced" {
  description = "Enforce TLS 1.2+ across ingress and database connections."
  type        = bool
  default     = true
}

variable "high_availability" {
  description = "Enable Zone-Redundant HA across compute and PostgreSQL Flexible Server."
  type        = bool
}

variable "min_replicas" {
  description = "Minimum warm Container App replicas."
  type        = number
}

variable "max_replicas" {
  description = "Maximum Container App autoscaling replicas."
  type        = number
}

variable "backup_retention_days" {
  description = "PostgreSQL automated backup retention window in days."
  type        = number
}

variable "component_skus" {
  description = "Pinned catalog SKU identifiers keyed by Terrakit component category."
  type        = map(string)
}

variable "container_image" {
  description = "Container image URI deployed to Azure Container Apps."
  type        = string
  default     = "mcr.microsoft.com/k8se/quickstart:latest"
}

variable "github_oidc_subject" {
  description = "GitHub Actions OIDC subject claim authorized for secretless deployments."
  type        = string
  default     = "repo:Harshil-kumar-4/terrakit-iac:ref:refs/heads/main"
}

variable "common_tags" {
  description = "Standard FinOps and governance tags."
  type        = map(string)
  default     = {}
}
