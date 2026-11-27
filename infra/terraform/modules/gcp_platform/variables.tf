variable "gcp_project_id" {
  type = string
}

variable "gcp_region" {
  type = string
}

variable "firestore_database_name" {
  type = string
}

variable "worm_retention_seconds" {
  type = number
}

variable "lock_worm_retention" {
  type = bool
}
