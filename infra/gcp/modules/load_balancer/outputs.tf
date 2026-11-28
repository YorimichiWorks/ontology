output "ip_address" {
  description = "固定 IP"
  value       = google_compute_global_address.backend.address
}

output "dns_name_servers" {
  description = "ドメインに設定するネームサーバー"
  value       = google_dns_managed_zone.main.name_servers
}
