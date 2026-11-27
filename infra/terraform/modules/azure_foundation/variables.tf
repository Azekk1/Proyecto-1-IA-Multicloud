variable "azure_resource_group_name" {
  type = string
}

variable "azure_location" {
  type = string
}

variable "ai_foundry_account_name" {
  type = string
}

variable "gpt_deployment_name" {
  type = string
}

variable "gpt_model_name" {
  type = string
}

variable "gpt_model_version" {
  type = string
}

variable "gpt_capacity_ktpm" {
  type = number
}

variable "search_service_name" {
  type = string
}

variable "search_location" {
  type = string
}

variable "storage_account_name" {
  type = string
}

variable "clinic_allowed_cidr" {
  type = string
}
