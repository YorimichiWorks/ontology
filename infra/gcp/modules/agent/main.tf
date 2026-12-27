locals {
  # Webhook が環境変数として読むシークレット
  webhook_secrets = [
    "agent-line-channel-secret",
    "agent-line-access-token",
    "agent-line-allowed-user-ids",
    "agent-line-allowed-group-ids",
  ]
  # Agent Runtime が環境変数として読むシークレット
  runtime_secrets = [
    "agent-mcp-url",
    "agent-gemini-config",
    "agent-prompt-id",
  ]
}

resource "google_service_account" "webhook" {
  account_id   = "ontology-agent"
  display_name = "ontology agent (Cloud Run)"
}

resource "google_service_account" "runtime" {
  account_id   = "ontology-agent-runtime"
  display_name = "ontology agent (Agent Runtime)"
}

# 機密値は state に残さないよう、Terraform の外で登録する(README.md 参照)。
resource "google_secret_manager_secret" "agent" {
  for_each = toset(concat(local.webhook_secrets, local.runtime_secrets))

  secret_id = each.value

  replication {
    auto {}
  }
}

resource "google_secret_manager_secret_iam_member" "webhook" {
  for_each = toset(local.webhook_secrets)

  secret_id = google_secret_manager_secret.agent[each.value].id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.webhook.email}"
}

resource "google_secret_manager_secret_iam_member" "runtime" {
  for_each = toset(local.runtime_secrets)

  secret_id = google_secret_manager_secret.agent[each.value].id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.runtime.email}"
}

# 機密ではない値は Terraform で登録する。
resource "google_secret_manager_secret_version" "mcp_url" {
  secret      = google_secret_manager_secret.agent["agent-mcp-url"].id
  secret_data = var.mcp_url

  # 値を変えるときに、有効な版がない時間を作らない。
  lifecycle {
    create_before_destroy = true
  }
}

resource "google_secret_manager_secret_version" "gemini_config" {
  secret      = google_secret_manager_secret.agent["agent-gemini-config"].id
  secret_data = jsonencode(var.gemini_config)

  lifecycle {
    create_before_destroy = true
  }
}

resource "google_secret_manager_secret_version" "prompt_id" {
  secret      = google_secret_manager_secret.agent["agent-prompt-id"].id
  secret_data = var.prompt_id

  lifecycle {
    create_before_destroy = true
  }
}

# Gemini の推論、プロンプトの取得と、会話のセッションの操作。
# roles/aiplatform.user にはセッションの権限が含まれない。
resource "google_project_iam_member" "runtime" {
  for_each = toset(["roles/aiplatform.user", "roles/aiplatform.sessionUser"])

  project = var.project_id
  role    = each.value
  member  = "serviceAccount:${google_service_account.runtime.email}"
}

# Webhook には Runtime の取得と呼び出しだけを許可する。
resource "google_project_iam_custom_role" "caller" {
  role_id = "ontologyAgentCaller"
  title   = "ontology agent caller"
  permissions = [
    "aiplatform.reasoningEngines.get",
    "aiplatform.reasoningEngines.query",
  ]
}

resource "google_project_iam_member" "caller" {
  project = var.project_id
  role    = google_project_iam_custom_role.caller.id
  member  = "serviceAccount:${google_service_account.webhook.email}"
}

# デプロイ(GitHub Actions)が Runtime を一覧・作成・更新する。
resource "google_project_iam_member" "deploy" {
  project = var.project_id
  role    = "roles/aiplatform.user"
  member  = "serviceAccount:${var.deploy_service_account_email}"
}

resource "google_service_account_iam_member" "act_as" {
  for_each = {
    webhook = google_service_account.webhook.name
    runtime = google_service_account.runtime.name
  }

  service_account_id = each.value
  role               = "roles/iam.serviceAccountUser"
  member             = "serviceAccount:${var.deploy_service_account_email}"
}

# イメージと環境変数は CI(deploy-agent.yml)が設定する。
resource "google_cloud_run_v2_service" "webhook" {
  name     = "ontology-agent"
  location = var.region
  ingress  = "INGRESS_TRAFFIC_ALL"

  template {
    service_account = google_service_account.webhook.email

    # 会話の排他はプロセス内のため、1台に限る。
    scaling {
      min_instance_count = 0
      max_instance_count = 1
    }

    containers {
      image = var.image

      resources {
        limits = {
          cpu    = "1"
          memory = "512Mi"
        }
        # 旧リビジョンへのロールバック時もバックグラウンド処理を維持する。
        cpu_idle          = false
        startup_cpu_boost = true
      }

      ports {
        container_port = 8080
      }
    }
  }

  lifecycle {
    ignore_changes = [
      template[0].containers[0].image,
      template[0].containers[0].env,
      client,
      client_version,
    ]
  }

  depends_on = [google_secret_manager_secret_iam_member.webhook]
}

# LINE は Google の認証を付けないため公開し、署名と許可リストはアプリで検証する。
resource "google_cloud_run_v2_service_iam_member" "public" {
  name     = google_cloud_run_v2_service.webhook.name
  location = google_cloud_run_v2_service.webhook.location
  role     = "roles/run.invoker"
  member   = "allUsers"
}

resource "google_cloud_run_v2_service_iam_member" "developer" {
  name     = google_cloud_run_v2_service.webhook.name
  location = google_cloud_run_v2_service.webhook.location
  role     = "roles/run.developer"
  member   = "serviceAccount:${var.deploy_service_account_email}"
}
