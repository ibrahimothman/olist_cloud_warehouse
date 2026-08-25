resource "google_project_service" "bigquery" {
  project = var.project_id
  service = "bigquery.googleapis.com"

  disable_on_destroy = false
}

resource "google_bigquery_dataset" "landing" {
  project    = var.project_id
  dataset_id = "landing"
  location   = var.location

  delete_contents_on_destroy = true

  labels = {
    project = "olist"
    layer   = "landing"
  }

  depends_on = [
    google_project_service.bigquery
  ]
}

resource "google_bigquery_dataset" "landing_staging" {
  project    = var.project_id
  dataset_id = "landing_staging"
  location   = var.location

  delete_contents_on_destroy = true

  labels = {
    project = "olist"
    layer   = "landing_staging"
  }

  depends_on = [
    google_project_service.bigquery
  ]
}

resource "google_bigquery_dataset" "staging" {
  project    = var.project_id
  dataset_id = "staging"
  location   = var.location

  delete_contents_on_destroy = true

  labels = {
    project = "olist"
    layer   = "staging"
  }

  depends_on = [
    google_project_service.bigquery
  ]
}

resource "google_bigquery_dataset" "marts" {
  project    = var.project_id
  dataset_id = "marts"
  location   = var.location

  delete_contents_on_destroy = true

  labels = {
    project = "olist"
    layer   = "marts"
  }

  depends_on = [
    google_project_service.bigquery
  ]
}


resource "google_bigquery_dataset" "dbt_dev" {
  project    = var.project_id
  dataset_id = "dbt_dev"
  location   = var.location

  delete_contents_on_destroy = true

  labels = {
    project = "olist"
    layer   = "dbt_dev"
  }

  depends_on = [
    google_project_service.bigquery
  ]
}

resource "google_bigquery_dataset" "dbt_dev_snapshots" {
  project    = var.project_id
  dataset_id = "dbt_dev_snapshots"
  location   = var.location

  delete_contents_on_destroy = true

  labels = {
    project = "olist"
    layer   = "dbt_dev_snapshots"
  }

  depends_on = [
    google_project_service.bigquery
  ]
}

# bigquery storage API
resource "google_project_service" "bigquery_storage" {
  project = var.project_id
  service = "bigquerystorage.googleapis.com"

  disable_on_destroy = false
}