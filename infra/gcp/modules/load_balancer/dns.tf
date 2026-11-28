resource "google_dns_managed_zone" "main" {
  name        = var.dns_zone_name
  dns_name    = "${var.domain_name}."
  description = "ontology の公開ドメイン"

  dnssec_config {
    state = "on"
  }
}

resource "google_dns_record_set" "backend" {
  managed_zone = google_dns_managed_zone.main.name
  name         = google_dns_managed_zone.main.dns_name
  type         = "A"
  ttl          = 300
  rrdatas      = [google_compute_global_address.backend.address]
}
