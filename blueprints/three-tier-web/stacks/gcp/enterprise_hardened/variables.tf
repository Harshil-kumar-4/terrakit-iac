variable "workload" {
  type    = string
  default = "three-tier-web"
}

variable "cloud" {
  type    = string
  default = "gcp"
  validation {
    condition     = var.cloud == "gcp"
    error_message = "This stack only accepts GCP tfvars (cloud = \"gcp\")."
  }
}

variable "region" {
  type    = string
  default = "us-central1"
}

variable "environment_name" {
  type    = string
  default = "prod"
}

variable "security_posture" {
  type    = string
  default = "enterprise_hardened"
  validation {
    condition     = var.security_posture == "enterprise_hardened"
    error_message = "Fail-closed posture gate: enterprise_hardened stack rejects downgraded posture."
  }
}

variable "availability_tier" {
  type    = string
  default = "prod_ha"
}

variable "stack_path" {
  type    = string
  default = "blueprints/three-tier-web/stacks/gcp/enterprise_hardened"
}

variable "enable_private_endpoints" {
  type    = bool
  default = true
  validation {
    condition     = var.enable_private_endpoints == true
    error_message = "Fail-closed posture gate: Private Service Connect / Private IP cannot be disabled in enterprise_hardened."
  }
}

variable "enable_waf" {
  type    = bool
  default = true
  validation {
    condition     = var.enable_waf == true
    error_message = "Fail-closed posture gate: Cloud Armor WAF cannot be disabled in enterprise_hardened."
  }
}

variable "enable_kms_cmk" {
  type    = bool
  default = true
  validation {
    condition     = var.enable_kms_cmk == true
    error_message = "Fail-closed posture gate: Cloud KMS CMEK cannot be disabled in enterprise_hardened."
  }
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
  default = true
}

variable "min_replicas" {
  type    = number
  default = 3
}

variable "max_replicas" {
  type    = number
  default = 16
}

variable "backup_retention_days" {
  type    = number
  default = 35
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
