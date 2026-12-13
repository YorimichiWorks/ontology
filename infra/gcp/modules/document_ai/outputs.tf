output "location" {
  description = "プロセッサのロケーション"
  value       = google_document_ai_processor.ocr.location
}

output "processor_id" {
  description = "プロセッサ ID(リソース名の末尾)"
  value       = element(split("/", google_document_ai_processor.ocr.name), -1)

  # 権限の付与後に Cloud Run が参照するようにする。
  depends_on = [google_project_iam_member.backend_document_ai]
}

output "archive_bucket_name" {
  description = "OCR の応答の JSON の保存先"
  value       = google_storage_bucket.archive.name

  depends_on = [google_storage_bucket_iam_member.backend_archive]
}
