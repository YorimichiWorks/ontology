output "bucket_name" {
  description = "バックアップを保存するバケット名"
  value       = google_storage_bucket.backup.name
}

output "backup_service_account" {
  description = "バックアップ用サービスアカウント"
  value       = google_service_account.backup.email
}

output "restore_service_account" {
  description = "復元用サービスアカウント"
  value       = google_service_account.restore.email
}
