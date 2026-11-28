output "backend_url" {
  description = "backend の URL"
  value       = module.backend.url
}

output "artifact_registry_repository" {
  description = "イメージの push 先"
  value       = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.app.repository_id}"
}
