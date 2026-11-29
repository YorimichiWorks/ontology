resource "google_compute_security_policy" "backend" {
  name = var.name

  # WAF ルール。waf_preview が true の場合は遮断せず記録のみにする。
  dynamic "rule" {
    for_each = {
      1000 = "sqli-v33-stable"
      1001 = "xss-v33-stable"
      1002 = "lfi-v33-stable"
      1003 = "rce-v33-stable"
      1004 = "scannerdetection-v33-stable"
    }
    content {
      priority = tonumber(rule.key)
      action   = "deny(403)"
      preview  = var.waf_preview

      match {
        expr {
          expression = "evaluatePreconfiguredWaf('${rule.value}', {'sensitivity': 1})"
        }
      }
    }
  }

  # 接続元 IP ごとのレート制限。利用者の認証はアプリの OAuth で行う。
  rule {
    priority = 2000
    action   = "throttle"

    match {
      versioned_expr = "SRC_IPS_V1"
      config {
        src_ip_ranges = ["*"]
      }
    }

    rate_limit_options {
      conform_action = "allow"
      exceed_action  = "deny(429)"
      enforce_on_key = "IP"

      rate_limit_threshold {
        count        = var.rate_limit_per_minute
        interval_sec = 60
      }
    }
  }

  # 必須の既定ルール。
  rule {
    priority = 2147483647
    action   = "allow"

    match {
      versioned_expr = "SRC_IPS_V1"
      config {
        src_ip_ranges = ["*"]
      }
    }
  }
}
