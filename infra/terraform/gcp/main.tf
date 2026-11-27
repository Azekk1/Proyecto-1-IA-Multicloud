terraform {
  required_version = ">= 1.6.0"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.0"
    }
  }
}

provider "google" {
  project = var.gcp_project_id
  region  = var.gcp_region
}

variable "gcp_project_id" {
  description = "ID del proyecto GCP para DermaGuard AI."
  type        = string
}

variable "gcp_region" {
  description = "Región física en Chile (southamerica-west1 = Santiago)."
  type        = string
  default     = "southamerica-west1"
}

variable "firestore_database_name" {
  type    = string
  default = "(default)"
}

variable "worm_retention_seconds" {
  type    = number
  default = 86400
}

variable "lock_worm_retention" {
  type    = bool
  default = false
}

module "gcp_platform" {
  source = "../modules/gcp_platform"

  gcp_project_id          = var.gcp_project_id
  gcp_region              = var.gcp_region
  firestore_database_name = var.firestore_database_name
  worm_retention_seconds  = var.worm_retention_seconds
  lock_worm_retention     = var.lock_worm_retention
}

output "gcp_region" {
  value = module.gcp_platform.gcp_region
}

output "gcp_forensic_bucket_name" {
  value = module.gcp_platform.forensic_bucket_name
}

output "gcp_clinical_kb_bucket_name" {
  value = module.gcp_platform.clinical_kb_bucket_name
}

output "gcp_kms_crypto_key_id" {
  value = module.gcp_platform.kms_crypto_key_id
}

output "gcp_firestore_database" {
  value = module.gcp_platform.firestore_database_name
}

output "gcp_service_account_email" {
  value = module.gcp_platform.service_account_email
}

output "env_snippet" {
  value = <<-EOT
    GCP_PROJECT_ID=${var.gcp_project_id}
    GCP_LOCATION=${var.gcp_region}
    GCP_VERTEX_LOCATION=global
    GCP_GEMINI_MODEL=gemini-3-flash-preview
    GCP_FIRESTORE_DATABASE=${module.gcp_platform.firestore_database_name}
    GCP_FORENSIC_BUCKET=${module.gcp_platform.forensic_bucket_name}
    GCP_CLINICAL_KB_BUCKET=${module.gcp_platform.clinical_kb_bucket_name}
    ENABLE_CROSS_CLOUD_AUDIT=true
    ENABLE_CROSS_CLOUD_DOUBLE_READ=true
  EOT
}
