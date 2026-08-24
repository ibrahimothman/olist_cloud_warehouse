resource "google_service_usage_consumer_quota_override" "bigquery_query_daily" {
  provider = google-beta

  project = var.project_id
  service = "bigquery.googleapis.com"

  metric = urlencode(
    "bigquery.googleapis.com/quota/query/usage"
  )

  limit = urlencode("/d/project")

  override_value = tostring(var.bigquery_query_mib_per_day)

  force = true

  depends_on = [
    google_project_service.bigquery
  ]
}