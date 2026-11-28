locals {
  name_prefix = "tk-${var.environment_name}-${replace(var.availability_tier, "_", "-")}"

  sql_tier_map = {
    CloudSQL_Postgres_f1_micro                      = "db-f1-micro"
    CloudSQL_Postgres_1vCPU_3_75GB                  = "db-custom-1-3840"
    CloudSQL_Postgres_1vCPU_Private_CMEK            = "db-custom-1-3840"
    CloudSQL_Postgres_2vCPU_Private_CMEK            = "db-custom-2-7680"
    CloudSQL_Postgres_2vCPU_RegionalHA              = "db-custom-2-7680"
    CloudSQL_Postgres_2vCPU_RegionalHA_Private_CMEK = "db-custom-2-7680"
  }
  sql_tier = lookup(
    local.sql_tier_map,
    lookup(var.component_skus, "database", ""),
    "db-f1-micro"
  )

  labels = merge(
    {
      managed_by        = "terrakit"
      workload          = var.workload
      environment       = lower(var.environment_name)
      security_posture  = var.security_posture
      availability_tier = var.availability_tier
    },
    var.common_tags
  )
}

# ---------------------------------------------------------------------------
# 1. Networking Layer (VPC & Private Google Access Subnet)
# ---------------------------------------------------------------------------
resource "google_compute_network" "vpc" {
  name                    = "${local.name_prefix}-vpc"
  project                 = var.project_id
  auto_create_subnetworks = false
}

resource "google_compute_subnetwork" "private" {
  name                     = "${local.name_prefix}-private-snet"
  project                  = var.project_id
  region                   = var.region
  network                  = google_compute_network.vpc.id
  ip_cidr_range            = "10.40.0.0/20"
  private_ip_google_access = true
}

resource "google_compute_firewall" "deny_public_db" {
  name      = "${local.name_prefix}-deny-public-postgres"
  project   = var.project_id
  network   = google_compute_network.vpc.name
  direction = "INGRESS"
  priority  = 1000

  deny {
    protocol = "tcp"
    ports    = ["5432"]
  }

  source_ranges = ["0.0.0.0/0"]
}

# ---------------------------------------------------------------------------
# 2. Cloud KMS CMEK, Secret Manager & Workload Identity Federation
# ---------------------------------------------------------------------------
resource "google_service_account" "workload" {
  account_id   = substr("${local.name_prefix}-sa", 0, 28)
  display_name = "Terrakit Cloud Run Workload Identity (${local.name_prefix})"
  project      = var.project_id
}

resource "google_iam_workload_identity_pool" "github_oidc" {
  count                     = var.secretless_oidc ? 1 : 0
  workload_identity_pool_id = "${local.name_prefix}-wif"
  project                   = var.project_id
  display_name              = "Terrakit GitHub OIDC Pool"
}

resource "google_kms_key_ring" "main" {
  count    = var.enable_kms_cmk ? 1 : 0
  name     = "${local.name_prefix}-keyring"
  location = var.region
  project  = var.project_id
}

resource "google_kms_crypto_key" "cmek" {
  count           = var.enable_kms_cmk ? 1 : 0
  name            = "${local.name_prefix}-cmek"
  key_ring        = google_kms_key_ring.main[0].id
  rotation_period = "7776000s"
  labels          = local.labels
}

resource "google_secret_manager_secret" "app_config" {
  secret_id = "${local.name_prefix}-app-config"
  project   = var.project_id
  labels    = local.labels

  replication {
    auto {}
  }
}

# ---------------------------------------------------------------------------
# 3. Managed Cloud SQL for PostgreSQL 16 (IAM DB Auth Enabled)
# ---------------------------------------------------------------------------
resource "google_sql_database_instance" "postgres" {
  name                = "${local.name_prefix}-pg16"
  project             = var.project_id
  region              = var.region
  database_version    = "POSTGRES_16"
  deletion_protection = var.high_availability
  encryption_key_name = var.enable_kms_cmk ? google_kms_crypto_key.cmek[0].id : null

  settings {
    tier              = local.sql_tier
    availability_type = var.high_availability ? "REGIONAL" : "ZONAL"
    disk_type         = "PD_SSD"
    disk_size         = var.high_availability ? 100 : 20
    user_labels       = local.labels

    ip_configuration {
      ipv4_enabled = !var.enable_private_endpoints
      ssl_mode     = var.tls_enforced ? "ENCRYPTED_ONLY" : "ALLOW_UNENCRYPTED_AND_ENCRYPTED"
    }

    backup_configuration {
      enabled                        = true
      point_in_time_recovery_enabled = true

      backup_retention_settings {
        retained_backups = var.backup_retention_days
      }
    }

    database_flags {
      name  = "cloudsql.iam_authentication"
      value = var.secretless_oidc ? "on" : "off"
    }
  }
}

# ---------------------------------------------------------------------------
# 4. Cloud Armor WAF Policy Layer
# ---------------------------------------------------------------------------
resource "google_compute_security_policy" "waf" {
  count   = var.enable_waf ? 1 : 0
  name    = "${local.name_prefix}-armor-waf"
  project = var.project_id

  rule {
    action   = "deny(403)"
    priority = 1000

    match {
      expr {
        expression = "evaluatePreconfiguredWaf('sqli-v33-stable')"
      }
    }

    description = "Block OWASP SQL injection vectors"
  }

  rule {
    action   = "allow"
    priority = 2147483647

    match {
      versioned_expr = "SRC_IPS_V1"
      config {
        src_ip_ranges = ["*"]
      }
    }

    description = "Default allow rule"
  }
}

# ---------------------------------------------------------------------------
# 5. Compute Layer (Cloud Run v2 with Direct VPC Egress)
# ---------------------------------------------------------------------------
resource "google_cloud_run_v2_service" "api" {
  name     = "${local.name_prefix}-api"
  location = var.region
  project  = var.project_id
  ingress  = var.enable_private_endpoints ? "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER" : "INGRESS_TRAFFIC_ALL"
  labels   = local.labels

  template {
    service_account = google_service_account.workload.email
    encryption_key  = var.enable_kms_cmk ? google_kms_crypto_key.cmek[0].id : null

    scaling {
      min_instance_count = var.min_replicas
      max_instance_count = var.max_replicas
    }

    vpc_access {
      egress = "PRIVATE_RANGES_ONLY"
      network_interfaces {
        network    = google_compute_network.vpc.name
        subnetwork = google_compute_subnetwork.private.name
      }
    }

    containers {
      image = var.container_image

      ports {
        container_port = 8080
      }
    }
  }
}

# ---------------------------------------------------------------------------
# 6. Private-Origin GCS Frontend Bucket Layer
# ---------------------------------------------------------------------------
resource "google_storage_bucket" "frontend" {
  name                        = "${var.project_id}-${local.name_prefix}-web"
  location                    = var.high_availability ? "US" : var.region
  project                     = var.project_id
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  labels                      = local.labels

  dynamic "encryption" {
    for_each = var.enable_kms_cmk ? [1] : []
    content {
      default_kms_key_name = google_kms_crypto_key.cmek[0].id
    }
  }
}
