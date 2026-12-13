# 画像の文字起こし用の OCR プロセッサ。Document AI は画像や結果を保存しない。
# プロセッサのバージョンは固定しない(既定のバージョンを使う)。
resource "google_document_ai_processor" "ocr" {
  location     = var.location
  display_name = "ontology-ocr"
  type         = "OCR_PROCESSOR"
}

# processDocument を呼ぶ権限だけを与える。プロセッサの管理はできない。
resource "google_project_iam_member" "backend_document_ai" {
  project = var.project_id
  role    = "roles/documentai.apiUser"
  member  = "serviceAccount:${var.service_account_email}"
}

# OCR の応答の JSON(本文を含む)と整形した本文の保存先。非公開で、自動削除はしない。
resource "google_storage_bucket" "archive" {
  name     = var.archive_bucket_name
  location = var.archive_bucket_region

  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
}

# 追加だけでき、保存済みの結果は読むことも上書きすることもできない。
resource "google_storage_bucket_iam_member" "backend_archive" {
  bucket = google_storage_bucket.archive.name
  role   = "roles/storage.objectCreator"
  member = "serviceAccount:${var.service_account_email}"
}
