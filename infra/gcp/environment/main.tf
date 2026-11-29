locals {
  required_apis = [
    "run.googleapis.com",
    "artifactregistry.googleapis.com",
    "iam.googleapis.com",
    "compute.googleapis.com",
    "dns.googleapis.com",
    "firestore.googleapis.com",
    "secretmanager.googleapis.com",
    "iamcredentials.googleapis.com",
    "sts.googleapis.com",
  ]
}

resource "google_project_service" "required" {
  for_each = toset(local.required_apis)

  service            = each.value
  disable_on_destroy = false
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

module "auth" {
  source = "../modules/auth"

  project_id            = var.project_id
  region                = var.region
  service_account_email = google_service_account.backend.email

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

module "backend" {
  source = "../modules/cloud_run"

  name            = "ontology-backend"
  location        = var.region
  image           = var.backend_image
  service_account = google_service_account.backend.email

  env = {
    APP_ENV             = "prod"
    HOST                = "0.0.0.0"
    GOOGLE_CLIENT_ID    = var.google_client_id
    AUTH_BASE_URL       = "https://${var.domain_name}"
    AUTH_ALLOWED_EMAILS = jsonencode(var.allowed_emails)
    FIRESTORE_DATABASE  = module.auth.firestore_database_name
    NEO4J_URI           = var.neo4j_uri
    NEO4J_USERNAME      = var.neo4j_username
    NEO4J_DATABASE      = var.neo4j_database
  }

  secret_env = merge(module.auth.secret_env, {
    NEO4J_PASSWORD = google_secret_manager_secret.neo4j_password.secret_id
  })

  # ALB は ID トークンを付けないため IAM 認証は使わない。
  # 直接アクセスは ingress で塞ぎ、利用者の認証はアプリの OAuth で行う。
  allow_unauthenticated = true

  # 権限の付与後に Cloud Run が参照するようにする。
  depends_on = [
    google_project_service.required,
    google_secret_manager_secret_iam_member.neo4j_password,
  ]
}

module "cloud_armor" {
  source = "../modules/cloud_armor"

  name                  = "ontology-backend"
  rate_limit_per_minute = var.rate_limit_per_minute
  waf_preview           = var.waf_preview

  depends_on = [google_project_service.required]
}

module "load_balancer" {
  source = "../modules/load_balancer"

  name                   = "ontology-backend"
  region                 = var.region
  domain_name            = var.domain_name
  dns_zone_name          = "yorimichiworks-com"
  cloud_run_service_name = module.backend.name
  security_policy_id     = module.cloud_armor.id

  depends_on = [google_project_service.required]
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
