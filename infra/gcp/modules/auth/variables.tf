variable "project_id" {
  description = "GCP プロジェクト ID"
  type        = string
}

variable "region" {
  description = "Firestore のロケーション"
  type        = string
}

variable "service_account_email" {
  description = "権限を与える実行用サービスアカウント"
  type        = string
}
