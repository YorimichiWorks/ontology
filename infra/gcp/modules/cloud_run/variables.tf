variable "name" {
  description = "Cloud Run サービス名"
  type        = string
}

variable "location" {
  description = "リージョン"
  type        = string
}

variable "image" {
  description = "コンテナイメージ"
  type        = string
}

variable "service_account" {
  description = "実行に使うサービスアカウントのメールアドレス"
  type        = string
}

variable "container_port" {
  description = "コンテナが待ち受けるポート"
  type        = number
  default     = 8080
}

variable "env" {
  description = "環境変数(機密値は Secret Manager を使う)"
  type        = map(string)
  default     = {}
}

variable "allow_unauthenticated" {
  description = "未認証アクセスを許可するか"
  type        = bool
  default     = false
}

variable "ingress" {
  description = "受け付ける通信の経路。既定は内部とロードバランサ経由のみ"
  type        = string
  default     = "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER"
}

variable "secret_env" {
  description = "環境変数名と Secret Manager のシークレット ID の対応"
  type        = map(string)
  default     = {}
}

variable "max_instance_count" {
  description = "最大インスタンス数。費用と負荷の上限になる"
  type        = number
  default     = 1

  validation {
    condition     = var.max_instance_count >= 1 && floor(var.max_instance_count) == var.max_instance_count
    error_message = "1以上の整数を指定してください。"
  }
}
