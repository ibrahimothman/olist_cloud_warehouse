output "landing_bucket" {
  value = google_storage_bucket.landing.name
}

output "landing_dataset" {
  value = google_bigquery_dataset.landing.dataset_id
}

output "ingest_service_account" {
  value = google_service_account.ingest.email
}

output "transform_service_account" {
  value = google_service_account.transform.email
}