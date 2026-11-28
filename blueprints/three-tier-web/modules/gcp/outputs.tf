output "vpc_name" {
  description = "Google Cloud VPC network name."
  value       = google_compute_network.vpc.name
}

output "cloud_run_uri" {
  description = "Cloud Run v2 service URI."
  value       = google_cloud_run_v2_service.api.uri
}

output "cloud_sql_connection_name" {
  description = "Cloud SQL connection name for Auth Proxy / IAM DB Auth."
  value       = google_sql_database_instance.postgres.connection_name
}

output "frontend_bucket_name" {
  description = "Cloud Storage frontend bucket name."
  value       = google_storage_bucket.frontend.name
}

output "workload_service_account_email" {
  description = "Dedicated Cloud Run Service Account email."
  value       = google_service_account.workload.email
}
