variable "project_id" {
  description = "GCP プロジェクト ID"
  type        = string
}

variable "location" {
  description = "Document AI のロケーション(us または eu)"
  type        = string
  default     = "us"

  validation {
    condition     = contains(["us", "eu"], var.location)
    error_message = "us または eu を指定してください。"
  }
}

variable "service_account_email" {
  description = "文字起こしを呼び出す実行用サービスアカウント"
  type        = string
}

variable "archive_bucket_name" {
  description = "OCR の応答の JSON を保存するバケット名"
  type        = string
}

variable "archive_bucket_region" {
  description = "保存先バケットのリージョン"
  type        = string
}
