resource "google_compute_global_address" "backend" {
  name = var.name
}

resource "google_compute_region_network_endpoint_group" "backend" {
  name                  = var.name
  region                = var.region
  network_endpoint_type = "SERVERLESS"

  cloud_run {
    service = var.cloud_run_service_name
  }
}

resource "google_compute_backend_service" "backend" {
  name                  = var.name
  load_balancing_scheme = "EXTERNAL_MANAGED"
  protocol              = "HTTPS"
  security_policy       = var.security_policy_id

  backend {
    group = google_compute_region_network_endpoint_group.backend.id
  }

  log_config {
    enable      = true
    sample_rate = 1.0
  }
}

resource "google_compute_url_map" "backend" {
  name            = var.name
  default_service = google_compute_backend_service.backend.id
}

resource "google_compute_managed_ssl_certificate" "backend" {
  # ドメイン変更時に新しい証明書を先に作れるよう、名前にハッシュを含める。
  name = "${var.name}-${substr(sha256(var.domain_name), 0, 8)}"

  managed {
    domains = [var.domain_name]
  }

  lifecycle {
    create_before_destroy = true
  }
}

resource "google_compute_ssl_policy" "backend" {
  name            = var.name
  profile         = "MODERN"
  min_tls_version = "TLS_1_2"
}

resource "google_compute_target_https_proxy" "backend" {
  name             = var.name
  url_map          = google_compute_url_map.backend.id
  ssl_certificates = [google_compute_managed_ssl_certificate.backend.id]
  ssl_policy       = google_compute_ssl_policy.backend.id
}

# HTTP(80番)は受け付けない。
resource "google_compute_global_forwarding_rule" "https" {
  name                  = "${var.name}-https"
  load_balancing_scheme = "EXTERNAL_MANAGED"
  ip_address            = google_compute_global_address.backend.id
  port_range            = "443"
  target                = google_compute_target_https_proxy.backend.id
}
