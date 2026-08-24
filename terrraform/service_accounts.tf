resource "google_project_service" "iam" {
  project = var.project_id
  service = "iam.googleapis.com"

  disable_on_destroy = false
}

resource "google_service_account" "ingest" {
  project = var.project_id

  account_id   = "sa-ingest"
  display_name = "Olist Ingestion Service Account"
  description  = "Identity used by dlt ingestion"

  depends_on = [
    google_project_service.iam
  ]
}

resource "google_service_account" "transform" {
  project = var.project_id

  account_id   = "sa-transform"
  display_name = "Olist Transformation Service Account"
  description  = "Identity used by dbt transformations"

  depends_on = [
    google_project_service.iam
  ]
}


resource "google_project_service" "iam_credentials" {
  project = var.project_id
  service = "iamcredentials.googleapis.com"

  disable_on_destroy = false
}