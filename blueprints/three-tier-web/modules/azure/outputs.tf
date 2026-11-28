output "resource_group_name" {
  description = "Provisioned Azure Resource Group name."
  value       = azurerm_resource_group.this.name
}

output "container_app_fqdn" {
  description = "Internal or external FQDN of the Container Apps API."
  value       = azurerm_container_app.api.latest_revision_fqdn
}

output "postgres_fqdn" {
  description = "PostgreSQL Flexible Server FQDN."
  value       = azurerm_postgresql_flexible_server.this.fqdn
}

output "static_web_app_host" {
  description = "Default hostname of the Static Web App frontend."
  value       = azurerm_static_web_app.frontend.default_host_name
}

output "workload_identity_client_id" {
  description = "Client ID of the User-Assigned Managed Identity."
  value       = azurerm_user_assigned_identity.workload.client_id
}
