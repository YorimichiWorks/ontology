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

variable "domain_name" {
  description = "公開に使うドメイン名(末尾のドットなし)"
  type        = string

  validation {
    condition     = can(regex("^([a-z0-9-]+\\.)+[a-z]{2,}$", var.domain_name))
    error_message = "domain_name は example.com の形式で指定してください。"
  }
}

variable "google_client_id" {
  description = "OAuth クライアント ID(秘密情報ではない)"
  type        = string
}

variable "allowed_emails" {
  description = "利用を許可する Google アカウントのメールアドレス"
  type        = list(string)

  validation {
    condition     = length(var.allowed_emails) >= 1
    error_message = "1件以上指定してください。"
  }
}

variable "neo4j_uri" {
  description = "AuraDB の接続 URI(neo4j+s://...)"
  type        = string
}

variable "neo4j_username" {
  description = "Neo4j のユーザー名"
  type        = string
  default     = "neo4j"
}

variable "neo4j_database" {
  description = "Neo4j のデータベース名"
  type        = string
  default     = "neo4j"
}

variable "rate_limit_per_minute" {
  description = "接続元 IP ごとの1分あたりの上限リクエスト数"
  type        = number
  default     = 20
}

variable "waf_preview" {
  description = "true の間、WAF ルールは記録のみで遮断しない"
  type        = bool
  default     = false
}

variable "github_repository" {
  description = "デプロイを許可する GitHub リポジトリ(owner/name)"
  type        = string
}
