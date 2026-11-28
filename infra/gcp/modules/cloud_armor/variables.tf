variable "name" {
  description = "セキュリティポリシー名"
  type        = string
}

variable "rate_limit_per_minute" {
  description = "接続元 IP ごとの1分あたりの上限リクエスト数"
  type        = number
  default     = 120
}

variable "waf_preview" {
  description = "true の間、WAF ルールは記録のみで遮断しない"
  type        = bool
  default     = true
}
