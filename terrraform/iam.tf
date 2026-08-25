# sa-ingest permissions
# - bigquery.dataEditor on landing, landing_staging datasets
# - bigquery.jobUser on project
# - storage.objectAdmin on landing bucket
# - storage.bucketViewer on landing bucket

resource "google_bigquery_dataset_iam_member" "ingest_landing" {
  project    = var.project_id
  dataset_id = google_bigquery_dataset.landing.dataset_id

  role   = "roles/bigquery.dataEditor"
  member = google_service_account.ingest.member
}

resource "google_bigquery_dataset_iam_member" "ingest_landing_staging" {
  project    = var.project_id
  dataset_id = google_bigquery_dataset.landing_staging.dataset_id

  role   = "roles/bigquery.dataEditor"
  member = google_service_account.ingest.member
}

resource "google_project_iam_member" "ingest_bigquery_job_user" {
  project = var.project_id

  role   = "roles/bigquery.jobUser"
  member = google_service_account.ingest.member
}

resource "google_storage_bucket_iam_member" "ingest_objects" {
  bucket = google_storage_bucket.landing.name

  role   = "roles/storage.objectAdmin"
  member = google_service_account.ingest.member
}

resource "google_storage_bucket_iam_member" "ingest_bucket_viewer" {
  bucket = google_storage_bucket.landing.name

  role   = "roles/storage.bucketViewer"
  member = google_service_account.ingest.member
}

# sa-transform permissions
# - bigquery.dataViewer on landing dataset
# - bigquery.dataEditor on staging, marts datasets
# - bigquery.jobUser on project
resource "google_bigquery_dataset_iam_member" "transform_landing" {
  project    = var.project_id
  dataset_id = google_bigquery_dataset.landing.dataset_id

  role   = "roles/bigquery.dataViewer"
  member = google_service_account.transform.member
}

resource "google_bigquery_dataset_iam_member" "transform_staging" {
  project    = var.project_id
  dataset_id = google_bigquery_dataset.staging.dataset_id

  role   = "roles/bigquery.dataEditor"
  member = google_service_account.transform.member
}

resource "google_bigquery_dataset_iam_member" "transform_marts" {
  project    = var.project_id
  dataset_id = google_bigquery_dataset.marts.dataset_id

  role   = "roles/bigquery.dataEditor"
  member = google_service_account.transform.member
}

resource "google_project_iam_member" "transform_bigquery_job_user" {
  project = var.project_id

  role   = "roles/bigquery.jobUser"
  member = google_service_account.transform.member
}

resource "google_bigquery_dataset_iam_member" "transform_dbt_dev" {
  project    = var.project_id
  dataset_id = google_bigquery_dataset.dbt_dev.dataset_id

  role   = "roles/bigquery.dataEditor"
  member = google_service_account.transform.member
}

resource "google_bigquery_dataset_iam_member" "transform_dbt_dev_snapshots" {
  project    = var.project_id
  dataset_id = google_bigquery_dataset.dbt_dev_snapshots.dataset_id

  role   = "roles/bigquery.dataEditor"
  member = google_service_account.transform.member
}


# Token creator permissions
resource "google_service_account_iam_member" "user_impersonates_ingest" {
  service_account_id = google_service_account.ingest.name

  role   = "roles/iam.serviceAccountTokenCreator"
  member = "user:${var.impersonator_email}"

  depends_on = [
    google_project_service.iam_credentials
  ]
}

resource "google_service_account_iam_member" "user_impersonates_transform" {
  service_account_id = google_service_account.transform.name

  role   = "roles/iam.serviceAccountTokenCreator"
  member = "user:${var.impersonator_email}"

  depends_on = [
    google_project_service.iam_credentials
  ]
}