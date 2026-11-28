terraform {
  required_version = ">= 1.6.0"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.0"
    }
  }
}

provider "google" {
  project = "terrakit-blueprint-validation"
  region  = var.region
}

module "three_tier_web" {
  source = "../../../modules/gcp"

  environment_name         = var.environment_name
  region                   = var.region
  workload                 = var.workload
  security_posture         = var.security_posture
  availability_tier        = var.availability_tier
  enable_private_endpoints = var.enable_private_endpoints
  enable_waf               = var.enable_waf
  enable_kms_cmk           = var.enable_kms_cmk
  secretless_oidc          = var.secretless_oidc
  tls_enforced             = var.tls_enforced
  high_availability        = var.high_availability
  min_replicas             = var.min_replicas
  max_replicas             = var.max_replicas
  backup_retention_days    = var.backup_retention_days
  component_skus           = var.component_skus
  common_tags              = var.common_tags
}

output "stack_outputs" {
  description = "Provisioned GCP enterprise_hardened stack endpoints and identity."
  value = {
    vpc_name                       = module.three_tier_web.vpc_name
    cloud_run_uri                  = module.three_tier_web.cloud_run_uri
    cloud_sql_connection_name      = module.three_tier_web.cloud_sql_connection_name
    frontend_bucket_name           = module.three_tier_web.frontend_bucket_name
    workload_service_account_email = module.three_tier_web.workload_service_account_email
  }
}
