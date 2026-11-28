variable "region" {
  description = "リージョン"
  type        = string
}

variable "github_repository" {
  description = "デプロイを許可するリポジトリ(owner/name)"
  type        = string
}

variable "artifact_repository_id" {
  description = "push 先の Artifact Registry リポジトリ ID"
  type        = string
}

variable "cloud_run_service_name" {
  description = "更新する Cloud Run サービス名"
  type        = string
}

variable "runtime_service_account_name" {
  description = "実行用サービスアカウントのリソース名"
  type        = string
}
