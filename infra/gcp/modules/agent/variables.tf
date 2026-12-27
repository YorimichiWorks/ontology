variable "project_id" {
  description = "GCP プロジェクト ID"
  type        = string
}

variable "region" {
  description = "リージョン"
  type        = string
}

variable "image" {
  description = "Webhook の初期イメージ。以降のデプロイは CI が行う"
  type        = string
  default     = "us-docker.pkg.dev/cloudrun/container/hello"
}

variable "deploy_service_account_email" {
  description = "デプロイ用サービスアカウントのメールアドレス"
  type        = string
}

variable "mcp_url" {
  description = "Agent Runtime が接続する backend の MCP の URL"
  type        = string
}

variable "gemini_config" {
  description = "Gemini の設定。agent の GeminiConfig と同じ形式"
  type = object({
    model          = string
    location       = optional(string)
    temperature    = optional(number)
    thinking_level = optional(string)
  })
}

variable "prompt_id" {
  description = "agent の指示を管理する Prompt Management のプロンプト ID"
  type        = string
}
