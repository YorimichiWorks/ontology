# OAuth の登録情報とトークンの保存先(アプリ側で暗号化して書き込む)
resource "google_firestore_database" "auth" {
  name        = "ontology-auth"
  location_id = var.region
  type        = "FIRESTORE_NATIVE"
}

resource "google_project_iam_member" "backend_firestore" {
  project = var.project_id
  role    = "roles/datastore.user"
  member  = "serviceAccount:${var.service_account_email}"

  condition {
    title      = "auth-database-only"
    expression = "resource.name == \"${google_firestore_database.auth.id}\""
  }
}

# 値は state に残さないよう、Terraform の外で登録する(README.md 参照)。
locals {
  backend_secrets = {
    GOOGLE_CLIENT_SECRET = "ontology-google-client-secret"
    AUTH_SIGNING_KEY     = "ontology-auth-signing-key"
    AUTH_STORAGE_KEY     = "ontology-auth-storage-key"
  }
}

resource "google_secret_manager_secret" "backend" {
  for_each = local.backend_secrets

  secret_id = each.value

  replication {
    auto {}
  }
}

resource "google_secret_manager_secret_iam_member" "backend" {
  for_each = google_secret_manager_secret.backend

  secret_id = each.value.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${var.service_account_email}"
}
