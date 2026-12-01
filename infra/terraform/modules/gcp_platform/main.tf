# ==============================================================================
# Módulo GCP Platform — Plano Forense en Santiago de Chile (southamerica-west1)
# + Vertex AI (Gemini 2.5 Flash) con IAM Least Privilege
# ==============================================================================

locals {
  required_apis = toset([
    "aiplatform.googleapis.com",
    "firestore.googleapis.com",
    "storage.googleapis.com",
    "cloudkms.googleapis.com",
    "secretmanager.googleapis.com",
    "logging.googleapis.com",
    "iam.googleapis.com",
  ])
}

# 1. Habilitar APIs necesarias en el proyecto GCP
resource "google_project_service" "enabled_apis" {
  for_each           = local.required_apis
  project            = var.gcp_project_id
  service            = each.value
  disable_on_destroy = false
}

# 2. Agente de servicio de Cloud Storage para autorización CMEK en Cloud KMS
data "google_storage_project_service_account" "gcs_account" {
  project    = var.gcp_project_id
  depends_on = [google_project_service.enabled_apis]
}

# 3. Cloud KMS (CMEK) en Santiago de Chile con rotación automática cada 90 días
resource "google_kms_key_ring" "dermaguard_ring" {
  name       = "dermaguard-clinical-keyring"
  location   = var.gcp_region
  project    = var.gcp_project_id
  depends_on = [google_project_service.enabled_apis]
}

resource "google_kms_crypto_key" "forensic_key" {
  name            = "dermaguard-forensic-cmek"
  key_ring        = google_kms_key_ring.dermaguard_ring.id
  purpose         = "ENCRYPT_DECRYPT"
  rotation_period = "7776000s" # 90 días

  lifecycle {
    prevent_destroy = false
  }
}

resource "google_kms_crypto_key_iam_member" "gcs_cmek_binding" {
  crypto_key_id = google_kms_crypto_key.forensic_key.id
  role          = "roles/cloudkms.cryptoKeyEncrypterDecrypter"
  member        = "serviceAccount:${data.google_storage_project_service_account.gcs_account.email_address}"
}

# 4. Cloud Storage Bucket Forense WORM cifrado con Cloud KMS (HL7 FHIR + SHA-256)
resource "google_storage_bucket" "forensic_worm" {
  name                        = "${var.gcp_project_id}-dermaguard-forensic-worm"
  project                     = var.gcp_project_id
  location                    = var.gcp_region
  storage_class               = "STANDARD"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = !var.lock_worm_retention

  versioning {
    enabled = true
  }

  encryption {
    default_kms_key_name = google_kms_crypto_key.forensic_key.id
  }

  retention_policy {
    retention_period = var.worm_retention_seconds
    is_locked        = var.lock_worm_retention
  }

  labels = {
    project     = "dermaguard-ai"
    compliance  = "ley-20584"
    data_class  = "anonymized-forensic-audit"
    environment = "clinical-multicloud"
  }

  depends_on = [google_kms_crypto_key_iam_member.gcs_cmek_binding]
}

# 4B. Cloud Storage Bucket Espejo de Conocimiento Clínico (KB1 + KB2) en Santiago
resource "google_storage_bucket" "clinical_kb_mirror" {
  name                        = "${var.gcp_project_id}-clinical-kb-mirror"
  project                     = var.gcp_project_id
  location                    = var.gcp_region
  storage_class               = "STANDARD"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = true

  versioning {
    enabled = true
  }

  labels = {
    project    = "dermaguard-ai"
    data_class = "public-clinical-guidelines-kb"
  }

  depends_on = [google_project_service.enabled_apis]
}

# 5. Cloud Firestore Native en Santiago (índice consultable de auditoría y trazas)
resource "google_firestore_database" "clinical_audit" {
  project                     = var.gcp_project_id
  name                        = var.firestore_database_name
  location_id                 = var.gcp_region
  type                        = "FIRESTORE_NATIVE"
  concurrency_mode            = "OPTIMISTIC"
  app_engine_integration_mode = "DISABLED"
  delete_protection_state     = "DELETE_PROTECTION_DISABLED"

  depends_on = [google_project_service.enabled_apis]
}

# 6. Secret Manager con replicación estricta en Santiago de Chile
resource "google_secret_manager_secret" "edge_api_key" {
  project   = var.gcp_project_id
  secret_id = "dermaguard-edge-api-key"

  replication {
    user_managed {
      replicas {
        location = var.gcp_region
      }
    }
  }

  labels = {
    project = "dermaguard-ai"
    scope   = "edge-runtime"
  }

  depends_on = [google_project_service.enabled_apis]
}

resource "google_secret_manager_secret" "azure_openai_key" {
  project   = var.gcp_project_id
  secret_id = "dermaguard-azure-openai-key"

  replication {
    user_managed {
      replicas {
        location = var.gcp_region
      }
    }
  }

  labels = {
    project = "dermaguard-ai"
    scope   = "multicloud-inference"
  }

  depends_on = [google_project_service.enabled_apis]
}

# Secreto administrativo fuera del alcance IAM de la SA Edge (demuestra principio de mínimo privilegio)
resource "google_secret_manager_secret" "admin_restricted" {
  project   = var.gcp_project_id
  secret_id = "dermaguard-admin-restricted"

  replication {
    user_managed {
      replicas {
        location = var.gcp_region
      }
    }
  }

  labels = {
    project = "dermaguard-ai"
    scope   = "admin-only-least-privilege-test"
  }

  depends_on = [google_project_service.enabled_apis]
}

# 7. Service Account dedicada con IAM Least Privilege (cero roles Owner/Editor)
resource "google_service_account" "edge_sync" {
  project      = var.gcp_project_id
  account_id   = "dermaguard-edge-sync"
  display_name = "DermaGuard Edge Clinical Sync (Least Privilege)"
  description  = "Identidad mínima para sincronizar hashes SHA-256/FHIR a Santiago y consultar Vertex AI."
  depends_on   = [google_project_service.enabled_apis]
}

# Permiso mínimo en Firestore (lectura/escritura documental)
resource "google_project_iam_member" "sa_firestore_user" {
  project = var.gcp_project_id
  role    = "roles/datastore.user"
  member  = "serviceAccount:${google_service_account.edge_sync.email}"
}

# Permiso mínimo en Vertex AI (solo inferencia Gemini en Nivel 1 Rojo / Failover)
resource "google_project_iam_member" "sa_vertex_user" {
  project = var.gcp_project_id
  role    = "roles/aiplatform.user"
  member  = "serviceAccount:${google_service_account.edge_sync.email}"
}

# Permiso append-only en Bucket Forense (crear + leer para verificar SHA-256, NUNCA borrar)
resource "google_storage_bucket_iam_member" "sa_bucket_creator" {
  bucket = google_storage_bucket.forensic_worm.name
  role   = "roles/storage.objectCreator"
  member = "serviceAccount:${google_service_account.edge_sync.email}"
}

resource "google_storage_bucket_iam_member" "sa_bucket_viewer" {
  bucket = google_storage_bucket.forensic_worm.name
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:${google_service_account.edge_sync.email}"
}

resource "google_storage_bucket_iam_member" "sa_kb_mirror_admin" {
  bucket = google_storage_bucket.clinical_kb_mirror.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.edge_sync.email}"
}

# Permiso mínimo de lectura solo sobre los secretos autorizados de DermaGuard (NUNCA sobre admin_restricted)
resource "google_secret_manager_secret_iam_member" "sa_secret_accessor" {
  project   = var.gcp_project_id
  secret_id = google_secret_manager_secret.edge_api_key.secret_id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.edge_sync.email}"
}

resource "google_secret_manager_secret_iam_member" "sa_azure_secret_accessor" {
  project   = var.gcp_project_id
  secret_id = google_secret_manager_secret.azure_openai_key.secret_id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.edge_sync.email}"
}

# Permiso mínimo append-only en Cloud Logging (puede escribir trazas estructuradas, nunca borrar/leer otros logs)
resource "google_project_iam_member" "sa_logging_writer" {
  project = var.gcp_project_id
  role    = "roles/logging.logWriter"
  member  = "serviceAccount:${google_service_account.edge_sync.email}"
}
