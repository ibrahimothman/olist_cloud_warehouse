resource "google_project_service" "billing_budget" {
  project = var.project_id
  service = "billingbudgets.googleapis.com"

  disable_on_destroy = false
}

data "google_project" "current" {
  project_id = var.project_id
}

resource "google_billing_budget" "olist" {
  billing_account = var.billing_account_id
  display_name    = "olist-learning-budget"

  budget_filter {
    projects = [
      "projects/${data.google_project.current.number}"
    ]
  }

  amount {
    specified_amount {
      currency_code = "USD"
      units         = "1"
    }
  }

  threshold_rules {
    threshold_percent = 0.5
  }

  threshold_rules {
    threshold_percent = 0.9
  }

  threshold_rules {
    threshold_percent = 1.0
  }

  depends_on = [
    google_project_service.billing_budget
  ]
}