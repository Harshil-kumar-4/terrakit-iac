terraform {
  required_version = ">= 1.6.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.region
}

module "three_tier_web" {
  source = "../../../modules/aws"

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
  description = "Provisioned AWS enterprise_hardened stack endpoints and identity."
  value = {
    vpc_id                 = module.three_tier_web.vpc_id
    ecs_cluster_arn        = module.three_tier_web.ecs_cluster_arn
    rds_endpoint           = module.three_tier_web.rds_endpoint
    cloudfront_domain_name = module.three_tier_web.cloudfront_domain_name
    workload_role_arn      = module.three_tier_web.workload_role_arn
  }
}
