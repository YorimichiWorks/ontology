variable "bucket_name" {
  description = "バックアップを保存するバケット名(全 GCP で一意)"
  type        = string
}

variable "region" {
  description = "リージョン"
  type        = string
}

variable "retention_days" {
  description = "バックアップを保持する日数"
  type        = number
}

variable "github_repository" {
  description = "バックアップと復元を許可するリポジトリ(owner/name)"
  type        = string
}

variable "workload_identity_pool_name" {
  description = "GitHub Actions 用の Workload Identity プールのリソース名"
  type        = string
}

variable "restore_environment" {
  description = "復元を許可する GitHub Environment 名"
  type        = string
}

variable "neo4j_password_secret_id" {
  description = "Neo4j のパスワードのシークレット ID"
  type        = string
}
