variable "project_id" {
  description = "GCP プロジェクト ID"
  type        = string
}

variable "region" {
  description = "リソースを作成するリージョン"
  type        = string
  default     = "asia-northeast1"
}

variable "backend_image" {
  description = "backend の初期イメージ。以降のデプロイは CI が行う"
  type        = string
  default     = "us-docker.pkg.dev/cloudrun/container/hello"
}
