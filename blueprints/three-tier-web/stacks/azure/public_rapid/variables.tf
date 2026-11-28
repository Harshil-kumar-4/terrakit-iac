variable "workload" {
  type    = string
  default = "three-tier-web"
}

variable "cloud" {
  type    = string
  default = "azure"
  validation {
    condition     = var.cloud == "azure"
    error_message = "This stack only accepts Azure tfvars (cloud = \"azure\")."
  }
}

variable "region" {
  type    = string
  default = "eastus2"
}

variable "environment_name" {
  type    = string
  default = "dev"
}

variable "security_posture" {
  type    = string
  default = "public_rapid"
  validation {
    condition     = var.security_posture == "public_rapid"
    error_message = "This stack requires security_posture = \"public_rapid\"."
  }
}

variable "availability_tier" {
  type    = string
  default = "balanced"
}

variable "stack_path" {
  type    = string
  default = "blueprints/three-tier-web/stacks/azure/public_rapid"
}

variable "enable_private_endpoints" {
  type    = bool
  default = false
}

variable "enable_waf" {
  type    = bool
  default = false
}

variable "enable_kms_cmk" {
  type    = bool
  default = false
}

variable "secretless_oidc" {
  type    = bool
  default = true
  validation {
    condition     = var.secretless_oidc == true
    error_message = "Terrakit invariant violation: secretless_oidc must remain true."
  }
}

variable "tls_enforced" {
  type    = bool
  default = true
  validation {
    condition     = var.tls_enforced == true
    error_message = "Terrakit invariant violation: tls_enforced must remain true."
  }
}

variable "high_availability" {
  type    = bool
  default = false
}

variable "min_replicas" {
  type    = number
  default = 1
}

variable "max_replicas" {
  type    = number
  default = 6
}

variable "backup_retention_days" {
  type    = number
  default = 14
}

variable "component_skus" {
  type    = map(string)
  default = {}
}

variable "component_services" {
  type    = map(string)
  default = {}
}

variable "component_monthly_costs_usd" {
  type    = map(string)
  default = {}
}

variable "terrakit_metadata" {
  type    = map(string)
  default = {}
}

variable "common_tags" {
  type    = map(string)
  default = {}
}
