locals {
  service_name = "ontology-backend"

  # Cloud Run が割り当てる URL のうち、作成前に決まる形式を使う。
  backend_url = "https://${local.service_name}-${data.google_project.current.number}.${var.region}.run.app"

  required_apis = [
    "run.googleapis.com",
    "artifactregistry.googleapis.com",
    "iam.googleapis.com",
    "cloudresourcemanager.googleapis.com",
    "firestore.googleapis.com",
    "secretmanager.googleapis.com",
    "iamcredentials.googleapis.com",
    "sts.googleapis.com",
    "storage.googleapis.com",
    "cloudtasks.googleapis.com",
    "documentai.googleapis.com",
    # agent の Agent Runtime と Gemini。
    "aiplatform.googleapis.com",
    # frontend の Google Drive への保存(ブラウザから呼ぶ)。
    "drive.googleapis.com",
    "picker.googleapis.com",
  ]
}

resource "google_project_service" "required" {
  for_each = toset(local.required_apis)

  service            = each.value
  disable_on_destroy = false
}

# URL の組み立てにプロジェクト番号を使う。
data "google_project" "current" {
  project_id = var.project_id

  depends_on = [google_project_service.required]
}

resource "google_artifact_registry_repository" "app" {
  repository_id = "ontology"
  location      = var.region
  format        = "DOCKER"

  depends_on = [google_project_service.required]
}

resource "google_service_account" "backend" {
  account_id   = "ontology-backend"
  display_name = "ontology backend (Cloud Run)"
}

resource "google_project_iam_custom_role" "markdown_conversion" {
  project     = var.project_id
  role_id     = "ontologyMarkdownConversion"
  title       = "Ontology Markdown conversion"
  permissions = ["aiplatform.endpoints.predict"]

  depends_on = [google_project_service.required]
}

resource "google_project_iam_member" "markdown_conversion" {
  project = var.project_id
  role    = google_project_iam_custom_role.markdown_conversion.name
  member  = "serviceAccount:${google_service_account.backend.email}"
}

module "auth" {
  source = "../modules/auth"

  project_id            = var.project_id
  region                = var.region
  service_account_email = google_service_account.backend.email

  depends_on = [google_project_service.required]
}

module "document_ai" {
  source = "../modules/document_ai"

  project_id            = var.project_id
  location              = var.document_ai_location
  service_account_email = google_service_account.backend.email
  archive_bucket_name   = "${var.project_id}-document-ai"
  archive_bucket_region = var.region

  depends_on = [google_project_service.required]
}

# 値は state に残さないよう、Terraform の外で登録する(README.md 参照)。
resource "google_secret_manager_secret" "neo4j_password" {
  secret_id = "ontology-neo4j-password"

  replication {
    auto {}
  }

  depends_on = [google_project_service.required]
}

resource "google_secret_manager_secret_iam_member" "neo4j_password" {
  secret_id = google_secret_manager_secret.neo4j_password.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.backend.email}"
}

# 移行時に既存の LINE シークレットを破棄しない。backend には渡さない。
# 値は state に残さないよう、Terraform の外で登録する(README.md 参照)。
locals {
  line_secrets = {
    LINE_CHANNEL_SECRET       = "ontology-line-channel-secret"
    LINE_CHANNEL_ACCESS_TOKEN = "ontology-line-channel-access-token"
  }
}

resource "google_secret_manager_secret" "line" {
  for_each = local.line_secrets

  secret_id = each.value

  replication {
    auto {}
  }

  depends_on = [google_project_service.required]
}

module "backend" {
  source = "../modules/cloud_run"

  name            = local.service_name
  location        = var.region
  image           = var.backend_image
  service_account = google_service_account.backend.email

  min_instance_count = var.backend_service.min_instance_count
  max_instance_count = var.backend_service.max_instance_count
  concurrency        = var.backend_service.concurrency
  timeout_seconds    = var.backend_service.timeout_seconds
  cpu                = var.backend_service.cpu
  memory             = var.backend_service.memory

  env = {
    APP_ENV             = "prod"
    HOST                = "0.0.0.0"
    GOOGLE_CLIENT_ID    = var.google_client_id
    AUTH_BASE_URL       = local.backend_url
    FASTAPI_PUBLIC_URL  = local.backend_url
    AUTH_ALLOWED_EMAILS = jsonencode(var.allowed_emails)
    # agent は、サービスアカウントの ID トークンで MCP を読み取り専用で呼ぶ。
    AUTH_SERVICE_ACCOUNT_EMAILS = jsonencode([module.agent.runtime_service_account_email])
    FIRESTORE_DATABASE          = module.auth.firestore_database_name
    NEO4J_URI                   = var.neo4j_uri
    NEO4J_USERNAME              = var.neo4j_username
    NEO4J_DATABASE              = var.neo4j_database
    GRAPH_SEARCH_HOPS           = tostring(var.graph_search_hops)

    # 画像の文字起こし。frontend の ID トークンの aud は、frontend に埋め込む
    # クライアント ID(VITE_GOOGLE_CLIENT_ID)と同じ値にする。
    DOCUMENT_AI_PROJECT_ID     = var.project_id
    DOCUMENT_AI_LOCATION       = module.document_ai.location
    DOCUMENT_AI_PROCESSOR_ID   = module.document_ai.processor_id
    DOCUMENT_AI_ARCHIVE_BUCKET = module.document_ai.archive_bucket_name
    FRONTEND_ORIGIN            = local.frontend_url
    ID_TOKEN_AUDIENCE          = var.google_client_id
  }

  secret_env = merge(
    module.auth.secret_env,
    { NEO4J_PASSWORD = google_secret_manager_secret.neo4j_password.secret_id },
  )

  # MCP クライアントは ID トークンを付けないため IAM 認証は使わない。
  # インターネットに公開し、利用者の認証とレート制限はアプリで行う。
  ingress               = "INGRESS_TRAFFIC_ALL"
  allow_unauthenticated = true

  # 権限の付与後に Cloud Run が参照するようにする。
  depends_on = [
    google_project_service.required,
    google_secret_manager_secret_iam_member.neo4j_password,
  ]
}

# ドメインが参照している DNS ゾーンは GCP に残し、管理対象から外すだけにする。
removed {
  from = module.load_balancer.google_dns_managed_zone.main

  lifecycle {
    destroy = false
  }
}

module "deploy" {
  source = "../modules/deploy"

  region                       = var.region
  github_repository            = var.github_repository
  artifact_repository_id       = google_artifact_registry_repository.app.repository_id
  cloud_run_service_name       = module.backend.name
  runtime_service_account_name = google_service_account.backend.name

  depends_on = [google_project_service.required]
}

module "agent" {
  source = "../modules/agent"

  project_id                   = var.project_id
  region                       = var.region
  deploy_service_account_email = module.deploy.service_account_email
  mcp_url                      = "${local.backend_url}/mcp"
  gemini_config                = var.agent_gemini_config
  prompt_id                    = var.agent_prompt_id

  depends_on = [google_project_service.required]
}

module "backup" {
  source = "../modules/backup"

  bucket_name                 = "${var.project_id}-neo4j-backup"
  region                      = var.region
  retention_days              = var.backup_retention_days
  github_repository           = var.github_repository
  workload_identity_pool_name = module.deploy.workload_identity_pool_name
  restore_environment         = "neo4j-restore"
  neo4j_password_secret_id    = google_secret_manager_secret.neo4j_password.id

  depends_on = [google_project_service.required]
}
