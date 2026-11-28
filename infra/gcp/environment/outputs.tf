output "backend_url" {
  description = "backend の URL(ロードバランサ経由)"
  value       = "https://${var.domain_name}"
}

output "load_balancer_ip" {
  description = "ロードバランサの固定 IP"
  value       = module.load_balancer.ip_address
}

output "dns_name_servers" {
  description = "ドメインに設定するネームサーバー"
  value       = module.load_balancer.dns_name_servers
}

output "artifact_registry_repository" {
  description = "イメージの push 先"
  value       = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.app.repository_id}"
}

output "deploy_service_account" {
  description = "GitHub の Variables に設定する値"
  value       = module.deploy.service_account_email
}

output "workload_identity_provider" {
  description = "GitHub の Variables に設定する値"
  value       = module.deploy.workload_identity_provider
}
