# Neo4j のバックアップ先と、GitHub Actions が使う ID
resource "google_storage_bucket" "backup" {
  name     = var.bucket_name
  location = var.region

  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"

  # 保持日数を過ぎたものを削除する。削除後の7日間は論理削除から戻せる。
  lifecycle_rule {
    condition {
      age = var.retention_days
    }
    action {
      type = "Delete"
    }
  }

  soft_delete_policy {
    retention_duration_seconds = 7 * 24 * 60 * 60
  }
}

# 定期バックアップ用。追加だけでき、既存のバックアップは読むことも消すこともできない。
resource "google_service_account" "backup" {
  account_id   = "ontology-backup"
  display_name = "ontology Neo4j backup (GitHub Actions)"
}

# 復元用。上書き前の退避のため、読み取りに加えて追加もできる。
resource "google_service_account" "restore" {
  account_id   = "ontology-restore"
  display_name = "ontology Neo4j restore (GitHub Actions)"
}

locals {
  bucket_roles = {
    backup_create  = { account = google_service_account.backup.email, role = "roles/storage.objectCreator" }
    restore_create = { account = google_service_account.restore.email, role = "roles/storage.objectCreator" }
    restore_view   = { account = google_service_account.restore.email, role = "roles/storage.objectViewer" }
  }
}

resource "google_storage_bucket_iam_member" "backup" {
  for_each = local.bucket_roles

  bucket = google_storage_bucket.backup.name
  role   = each.value.role
  member = "serviceAccount:${each.value.account}"
}

resource "google_secret_manager_secret_iam_member" "neo4j_password" {
  for_each = {
    backup  = google_service_account.backup.email
    restore = google_service_account.restore.email
  }

  secret_id = var.neo4j_password_secret_id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${each.value}"
}

# プロバイダの条件により、main ブランチで実行したワークフローに限られる。
resource "google_service_account_iam_member" "backup_github" {
  service_account_id = google_service_account.backup.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/${var.workload_identity_pool_name}/attribute.repository/${var.github_repository}"
}

# 復元は、承認を設定した Environment のジョブだけに許可する。
resource "google_service_account_iam_member" "restore_github" {
  service_account_id = google_service_account.restore.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/${var.workload_identity_pool_name}/attribute.environment/${var.restore_environment}"
}
