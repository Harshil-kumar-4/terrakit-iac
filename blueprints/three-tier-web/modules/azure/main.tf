locals {
  name_prefix = "tk-${var.environment_name}-${var.availability_tier}"
  sanitized   = substr(replace(lower(local.name_prefix), "/[^a-z0-9]/", ""), 0, 18)

  # Map catalog database SKU tokens cleanly to Azure PostgreSQL Flexible Server SKU names
  postgres_sku_map = {
    B_Standard_B1ms                    = "B_Standard_B1ms"
    B_Standard_B2s                     = "B_Standard_B2s"
    GP_Standard_D2s_v5_Private         = "GP_Standard_D2s_v5"
    GP_Standard_D2ds_v5_Private        = "GP_Standard_D2ds_v5"
    GP_Standard_D2ds_v5_ZoneHA         = "GP_Standard_D2ds_v5"
    GP_Standard_D2ds_v5_ZoneHA_Private = "GP_Standard_D2ds_v5"
  }
  postgres_sku = lookup(local.postgres_sku_map, lookup(var.component_skus, "database", ""), "B_Standard_B1ms")

  tags = merge(
    {
      managed_by        = "terrakit"
      workload          = var.workload
      environment       = var.environment_name
      security_posture  = var.security_posture
      availability_tier = var.availability_tier
    },
    var.common_tags
  )
}

data "azurerm_client_config" "current" {}

resource "azurerm_resource_group" "this" {
  name     = "${local.name_prefix}-rg"
  location = var.region
  tags     = local.tags
}

# ---------------------------------------------------------------------------
# 1. Networking Layer
# ---------------------------------------------------------------------------
resource "azurerm_virtual_network" "this" {
  name                = "${local.name_prefix}-vnet"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  address_space       = ["10.20.0.0/16"]
  tags                = local.tags
}

resource "azurerm_subnet" "app" {
  name                 = "snet-container-apps"
  resource_group_name  = azurerm_resource_group.this.name
  virtual_network_name = azurerm_virtual_network.this.name
  address_prefixes     = ["10.20.0.0/23"]

  delegation {
    name = "container-app-environments"
    service_delegation {
      name    = "Microsoft.App/environments"
      actions = ["Microsoft.Network/virtualNetworks/subnets/join/action"]
    }
  }
}

resource "azurerm_subnet" "data" {
  name                              = "snet-private-data"
  resource_group_name               = azurerm_resource_group.this.name
  virtual_network_name              = azurerm_virtual_network.this.name
  address_prefixes                  = ["10.20.2.0/24"]
  private_endpoint_network_policies = "Enabled"
}

resource "azurerm_network_security_group" "app" {
  name                = "${local.name_prefix}-app-nsg"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name

  security_rule {
    name                       = "AllowHTTPSInbound"
    priority                   = 100
    direction                  = "Inbound"
    access                     = "Allow"
    protocol                   = "Tcp"
    source_port_range          = "*"
    destination_port_range     = "443"
    source_address_prefix      = var.enable_private_endpoints ? "AzureFrontDoor.Backend" : "Internet"
    destination_address_prefix = "*"
  }

  tags = local.tags
}

resource "azurerm_private_dns_zone" "postgres" {
  count               = var.enable_private_endpoints ? 1 : 0
  name                = "${local.sanitized}.private.postgres.database.azure.com"
  resource_group_name = azurerm_resource_group.this.name
  tags                = local.tags
}

# ---------------------------------------------------------------------------
# 2. Secrets, KMS & Secretless OIDC Layer
# ---------------------------------------------------------------------------
resource "azurerm_user_assigned_identity" "workload" {
  name                = "${local.name_prefix}-uami"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  tags                = local.tags
}

resource "azurerm_federated_identity_credential" "github_oidc" {
  count               = var.secretless_oidc ? 1 : 0
  name                = "${local.name_prefix}-github-oidc"
  resource_group_name = azurerm_resource_group.this.name
  parent_id           = azurerm_user_assigned_identity.workload.id
  audience            = ["api://AzureADTokenExchange"]
  issuer              = "https://token.actions.githubusercontent.com"
  subject             = var.github_oidc_subject
}

resource "azurerm_key_vault" "this" {
  name                          = "${local.sanitized}kv"
  location                      = azurerm_resource_group.this.location
  resource_group_name           = azurerm_resource_group.this.name
  tenant_id                     = data.azurerm_client_config.current.tenant_id
  sku_name                      = var.enable_kms_cmk ? "premium" : "standard"
  rbac_authorization_enabled    = true
  purge_protection_enabled      = true
  soft_delete_retention_days    = 30
  public_network_access_enabled = !var.enable_private_endpoints
  tags                          = local.tags
}

# ---------------------------------------------------------------------------
# 3. Managed PostgreSQL Layer (Entra Auth Only — Zero Static Passwords)
# ---------------------------------------------------------------------------
resource "azurerm_postgresql_flexible_server" "this" {
  name                          = "${local.sanitized}-pgflex"
  resource_group_name           = azurerm_resource_group.this.name
  location                      = azurerm_resource_group.this.location
  version                       = "16"
  sku_name                      = local.postgres_sku
  storage_mb                    = var.high_availability ? 131072 : 32768
  backup_retention_days         = var.backup_retention_days
  geo_redundant_backup_enabled  = var.high_availability
  public_network_access_enabled = !var.enable_private_endpoints

  authentication {
    active_directory_auth_enabled = true
    password_auth_enabled         = false
    tenant_id                     = data.azurerm_client_config.current.tenant_id
  }

  dynamic "high_availability" {
    for_each = var.high_availability ? [1] : []
    content {
      mode = "ZoneRedundant"
    }
  }

  tags = local.tags
}

# ---------------------------------------------------------------------------
# 4. Observability & WAF Layer
# ---------------------------------------------------------------------------
resource "azurerm_log_analytics_workspace" "this" {
  name                = "${local.name_prefix}-law"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  sku                 = "PerGB2018"
  retention_in_days   = var.high_availability ? 90 : 30
  tags                = local.tags
}

resource "azurerm_cdn_frontdoor_firewall_policy" "waf" {
  count               = var.enable_waf ? 1 : 0
  name                = "${local.sanitized}waf"
  resource_group_name = azurerm_resource_group.this.name
  sku_name            = "Premium_AzureFrontDoor"
  enabled             = true
  mode                = "Prevention"

  managed_rule {
    type    = "Microsoft_DefaultRuleSet"
    version = "2.1"
    action  = "Block"
  }

  tags = local.tags
}

# ---------------------------------------------------------------------------
# 5. Compute Layer (Azure Container Apps)
# ---------------------------------------------------------------------------
resource "azurerm_container_app_environment" "this" {
  name                           = "${local.name_prefix}-cae"
  location                       = azurerm_resource_group.this.location
  resource_group_name            = azurerm_resource_group.this.name
  log_analytics_workspace_id     = azurerm_log_analytics_workspace.this.id
  infrastructure_subnet_id       = azurerm_subnet.app.id
  internal_load_balancer_enabled = var.enable_private_endpoints
  zone_redundancy_enabled        = var.high_availability
  tags                           = local.tags
}

resource "azurerm_container_app" "api" {
  name                         = "${local.name_prefix}-api"
  container_app_environment_id = azurerm_container_app_environment.this.id
  resource_group_name          = azurerm_resource_group.this.name
  revision_mode                = "Single"

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.workload.id]
  }

  ingress {
    external_enabled           = !var.enable_private_endpoints
    allow_insecure_connections = !var.tls_enforced
    target_port                = 8080

    traffic_weight {
      percentage      = 100
      latest_revision = true
    }
  }

  template {
    min_replicas = var.min_replicas
    max_replicas = var.max_replicas

    container {
      name   = "api"
      image  = var.container_image
      cpu    = var.high_availability ? 1.0 : 0.5
      memory = var.high_availability ? "2Gi" : "1Gi"
    }
  }

  tags = local.tags
}

# ---------------------------------------------------------------------------
# 6. Frontend & Global Edge Layer
# ---------------------------------------------------------------------------
resource "azurerm_static_web_app" "frontend" {
  name                = "${local.name_prefix}-swa"
  resource_group_name = azurerm_resource_group.this.name
  location            = azurerm_resource_group.this.location
  sku_tier            = lookup(var.component_skus, "frontend", "SWA_Free") == "SWA_Free" ? "Free" : "Standard"
  sku_size            = lookup(var.component_skus, "frontend", "SWA_Free") == "SWA_Free" ? "Free" : "Standard"
  tags                = local.tags
}

resource "azurerm_cdn_frontdoor_profile" "edge" {
  count               = (var.enable_waf || var.high_availability) ? 1 : 0
  name                = "${local.name_prefix}-afd"
  resource_group_name = azurerm_resource_group.this.name
  sku_name            = var.enable_private_endpoints ? "Premium_AzureFrontDoor" : "Standard_AzureFrontDoor"
  tags                = local.tags
}
