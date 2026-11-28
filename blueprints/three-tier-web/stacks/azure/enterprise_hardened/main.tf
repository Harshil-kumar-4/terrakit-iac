terraform {
  required_version = ">= 1.6.0"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.0"
    }
  }
}

provider "azurerm" {
  features {}
  resource_provider_registrations = "none"
}

module "three_tier_web" {
  source = "../../../modules/azure"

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
  description = "Provisioned Azure enterprise_hardened stack endpoints and identity."
  value = {
    resource_group              = module.three_tier_web.resource_group_name
    container_app_fqdn          = module.three_tier_web.container_app_fqdn
    postgres_fqdn               = module.three_tier_web.postgres_fqdn
    static_web_app_host         = module.three_tier_web.static_web_app_host
    workload_identity_client_id = module.three_tier_web.workload_identity_client_id
  }
}
