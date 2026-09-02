variable "project_id" {
  description = "GCP project ID"
  type        = string
}

variable "location" {
  description = "Default GCP location for warehouse resources"
  type        = string
  default     = "us-central1"
}

variable "billing_account_id" {
  description = "GCP billing account used by the Olist project"
  type        = string
}

variable "bigquery_query_mib_per_day" {
  description = "Maximum BigQuery on-demand query processing per day in MiB"
  type        = number
  default     = 20480
}

variable "impersonator_email" {
  description = "Google user allowed to impersonate workload service accounts"
  type        = string
}