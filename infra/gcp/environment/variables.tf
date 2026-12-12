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

variable "graph_search_hops" {
  description = "search_graph が起点ノードからたどるホップ数"
  type        = number
  default     = 1

  validation {
    condition     = contains([1, 2, 3], var.graph_search_hops)
    error_message = "1〜3の整数を指定してください。"
  }
}

variable "document_ai_location" {
  description = "Document AI のロケーション(データの所在)"
  type        = string
  default     = "us"
}

variable "github_repository" {
  description = "デプロイを許可する GitHub リポジトリ(owner/name)"
  type        = string
}

variable "backup_retention_days" {
  description = "Neo4j のバックアップを保持する日数"
  type        = number
  default     = 30

  validation {
    condition     = var.backup_retention_days >= 1 && floor(var.backup_retention_days) == var.backup_retention_days
    error_message = "1以上の整数を指定してください。"
  }
}

variable "frontend_image" {
  description = "frontend の初期イメージ。以降のデプロイは CI が行う"
  type        = string
  default     = "us-docker.pkg.dev/cloudrun/container/hello"
}
