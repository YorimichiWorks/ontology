locals {
  frontend_service_name = "ontology-frontend"

  # backend と同じく、作成前に決まる形式の URL を使う。
  frontend_url = "https://${local.frontend_service_name}-${data.google_project.current.number}.${var.region}.run.app"
}

# nginx は GCP の API を呼ばないため、ロールは一切付けない。
resource "google_service_account" "frontend" {
  account_id   = "ontology-frontend"
  display_name = "ontology frontend (Cloud Run)"
}

module "frontend" {
  source = "../modules/cloud_run"

  name            = local.frontend_service_name
  location        = var.region
  image           = var.frontend_image
  service_account = google_service_account.frontend.email

  min_instance_count = var.frontend_service.min_instance_count
  max_instance_count = var.frontend_service.max_instance_count
  concurrency        = var.frontend_service.concurrency
  timeout_seconds    = var.frontend_service.timeout_seconds
  cpu                = var.frontend_service.cpu
  memory             = var.frontend_service.memory

  # 実行時に上書きできるのは CSP の connect-src だけ(VITE_* はビルド時に埋め込まれる)。
  env = {
    API_ORIGIN = local.backend_url
  }

  # 静的ファイルを配信するだけで、秘密情報を持たない。ブラウザから直接取得するため
  # IAM 認証は使えない。Cloud Armor の代わりに、最大インスタンス数で費用と負荷の上限を決める。
  ingress               = "INGRESS_TRAFFIC_ALL"
  allow_unauthenticated = true

  depends_on = [google_project_service.required]
}

# frontend のデプロイ権限。ロールと条件は backend と同じで、対象だけ frontend にする。
resource "google_cloud_run_v2_service_iam_member" "frontend_developer" {
  name     = module.frontend.name
  location = var.region
  role     = "roles/run.developer"
  member   = "serviceAccount:${module.deploy.service_account_email}"
}

resource "google_service_account_iam_member" "frontend_act_as" {
  service_account_id = google_service_account.frontend.name
  role               = "roles/iam.serviceAccountUser"
  member             = "serviceAccount:${module.deploy.service_account_email}"
}
