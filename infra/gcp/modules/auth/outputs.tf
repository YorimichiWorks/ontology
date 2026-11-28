output "firestore_database_name" {
  description = "OAuth の保存先データベース名"
  value       = google_firestore_database.auth.name
}

output "secret_env" {
  description = "環境変数名とシークレット ID の対応"
  value = {
    for env_name, secret in google_secret_manager_secret.backend :
    env_name => secret.secret_id
  }

  # 権限の付与後に Cloud Run が参照するようにする。
  depends_on = [
    google_project_iam_member.backend_firestore,
    google_secret_manager_secret_iam_member.backend,
  ]
}
