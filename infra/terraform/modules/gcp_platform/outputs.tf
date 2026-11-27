output "gcp_region" {
  value = var.gcp_region
}

output "forensic_bucket_name" {
  value = google_storage_bucket.forensic_worm.name
}

output "clinical_kb_bucket_name" {
  value = google_storage_bucket.clinical_kb_mirror.name
}

output "kms_crypto_key_id" {
  value = google_kms_crypto_key.forensic_key.id
}

output "firestore_database_name" {
  value = google_firestore_database.clinical_audit.name
}

output "service_account_email" {
  value = google_service_account.edge_sync.email
}
