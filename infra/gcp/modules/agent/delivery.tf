resource "google_cloud_tasks_queue" "line" {
  name     = "ontology-line"
  location = var.region

  retry_config {
    max_attempts       = 40
    min_backoff        = "1s"
    max_backoff        = "3s"
    max_doublings      = 2
    max_retry_duration = "90s"
  }
}

resource "google_cloud_tasks_queue_iam_member" "enqueue" {
  name     = google_cloud_tasks_queue.line.name
  location = var.region
  role     = "roles/cloudtasks.enqueuer"
  member   = "serviceAccount:${google_service_account.webhook.email}"
}

resource "google_storage_bucket" "line" {
  name                        = "${var.project_id}-ontology-line-delivery"
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"

  soft_delete_policy {
    retention_duration_seconds = 0
  }

  lifecycle_rule {
    condition {
      age = 1
    }
    action {
      type = "Delete"
    }
  }
}

resource "google_storage_bucket_iam_member" "delivery" {
  bucket = google_storage_bucket.line.name
  role   = "roles/storage.objectUser"
  member = "serviceAccount:${google_service_account.webhook.email}"
}
