locals {
  required_apis = [
    "run.googleapis.com",
    "artifactregistry.googleapis.com",
    "iam.googleapis.com",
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

module "backend" {
  source = "./modules/cloud_run"

  name            = "ontology-backend"
  location        = var.region
  image           = var.backend_image
  service_account = google_service_account.backend.email

  depends_on = [google_project_service.required]
}
