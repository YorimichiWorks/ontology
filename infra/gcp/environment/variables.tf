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

variable "backend_service" {
  description = <<-EOT
    backend の Cloud Run の規模。省略した項目は既定値になる。
    OAuth のレート制限と文字起こしの同時実行数はインスタンスごとに数えるため、
    max_instance_count を2以上にすると、全体の上限は最大で台数倍に緩む。
  EOT
  type = object({
    min_instance_count = optional(number, 0)
    max_instance_count = optional(number, 1)
    concurrency        = optional(number, 10)
    timeout_seconds    = optional(number, 60)
    cpu                = optional(string, "1")
    memory             = optional(string, "512Mi")
  })
  default  = {}
  nullable = false

  validation {
    condition = (
      var.backend_service.min_instance_count >= 0 &&
      var.backend_service.max_instance_count >= 1 &&
      var.backend_service.min_instance_count <= var.backend_service.max_instance_count &&
      floor(var.backend_service.min_instance_count) == var.backend_service.min_instance_count &&
      floor(var.backend_service.max_instance_count) == var.backend_service.max_instance_count
    )
    error_message = "インスタンス数は整数で、0 <= 最小 <= 最大、最大は1以上にしてください。"
  }

  validation {
    condition = (
      var.backend_service.concurrency >= 1 &&
      var.backend_service.concurrency <= 1000 &&
      floor(var.backend_service.concurrency) == var.backend_service.concurrency
    )
    error_message = "concurrency は1〜1000の整数を指定してください。"
  }

  validation {
    condition = (
      var.backend_service.timeout_seconds >= 1 &&
      var.backend_service.timeout_seconds <= 3600 &&
      floor(var.backend_service.timeout_seconds) == var.backend_service.timeout_seconds
    )
    error_message = "timeout_seconds は1〜3600の整数を指定してください。"
  }
}

variable "frontend_service" {
  description = "frontend の Cloud Run の規模。省略した項目は既定値になる"
  type = object({
    min_instance_count = optional(number, 0)
    max_instance_count = optional(number, 1)
    concurrency        = optional(number, 10)
    timeout_seconds    = optional(number, 60)
    cpu                = optional(string, "1")
    memory             = optional(string, "512Mi")
  })
  default  = {}
  nullable = false

  validation {
    condition = (
      var.frontend_service.min_instance_count >= 0 &&
      var.frontend_service.max_instance_count >= 1 &&
      var.frontend_service.min_instance_count <= var.frontend_service.max_instance_count &&
      floor(var.frontend_service.min_instance_count) == var.frontend_service.min_instance_count &&
      floor(var.frontend_service.max_instance_count) == var.frontend_service.max_instance_count
    )
    error_message = "インスタンス数は整数で、0 <= 最小 <= 最大、最大は1以上にしてください。"
  }

  validation {
    condition = (
      var.frontend_service.concurrency >= 1 &&
      var.frontend_service.concurrency <= 1000 &&
      floor(var.frontend_service.concurrency) == var.frontend_service.concurrency
    )
    error_message = "concurrency は1〜1000の整数を指定してください。"
  }

  validation {
    condition = (
      var.frontend_service.timeout_seconds >= 1 &&
      var.frontend_service.timeout_seconds <= 3600 &&
      floor(var.frontend_service.timeout_seconds) == var.frontend_service.timeout_seconds
    )
    error_message = "timeout_seconds は1〜3600の整数を指定してください。"
  }
}

variable "agent_gemini_config" {
  description = "agent の Gemini の設定。thinking_level は Gemini 3 以降のモデルで指定する"
  type = object({
    model          = optional(string, "gemini-2.5-flash")
    location       = optional(string)
    temperature    = optional(number)
    thinking_level = optional(string)
  })
  default  = {}
  nullable = false

  validation {
    condition = (
      var.agent_gemini_config.temperature == null ? true :
      var.agent_gemini_config.temperature >= 0 && var.agent_gemini_config.temperature <= 2
    )
    error_message = "temperature は0〜2で指定してください。"
  }

  validation {
    condition = (
      var.agent_gemini_config.thinking_level == null ? true :
      contains(["minimal", "low", "medium", "high"], var.agent_gemini_config.thinking_level)
    )
    error_message = "thinking_level は minimal、low、medium、high のいずれかです。"
  }

  validation {
    condition = (
      var.agent_gemini_config.location == null ? true :
      can(regex("^[a-z0-9-]+$", var.agent_gemini_config.location))
    )
    error_message = "location は global や us-central1 の形式で指定してください。"
  }
}

variable "agent_prompt_id" {
  description = "agent の指示を管理する Prompt Management のプロンプト ID"
  type        = string

  validation {
    condition     = can(regex("^[0-9]+$", var.agent_prompt_id))
    error_message = "agent_prompt_id は数字の ID を指定してください。"
  }
}
