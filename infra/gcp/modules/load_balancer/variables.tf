variable "name" {
  description = "リソース名"
  type        = string
}

variable "region" {
  description = "Cloud Run のリージョン"
  type        = string
}

variable "domain_name" {
  description = "公開に使うドメイン名(末尾のドットなし)"
  type        = string
}

variable "dns_zone_name" {
  description = "Cloud DNS のゾーン名"
  type        = string
}

variable "cloud_run_service_name" {
  description = "転送先の Cloud Run サービス名"
  type        = string
}

variable "security_policy_id" {
  description = "適用する Cloud Armor ポリシーの ID"
  type        = string
}
