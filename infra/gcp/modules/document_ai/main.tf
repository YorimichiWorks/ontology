# 画像の文字起こし用の OCR プロセッサ。画像や結果は Google 側に保存されない。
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
