resource "google_project_service" "storage" {
  project = var.project_id
  service = "storage.googleapis.com"

  disable_on_destroy = false
}

resource "google_storage_bucket" "landing" {
  name     = "${var.project_id}-olist-landing"
  location = var.location

  uniform_bucket_level_access = true
  force_destroy               = true
  public_access_prevention    = "enforced"

  versioning {
    enabled = false
  }

  lifecycle_rule {
    condition {
      age = 30
    }

    action {
      type = "Delete"
    }
  }

  labels = {
    project = "olist"
    layer   = "landing"
  }

  depends_on = [
    google_project_service.storage
  ]
}