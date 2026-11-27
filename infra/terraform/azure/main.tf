terraform {
  required_version = ">= 1.6.0"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.0"
    }
  }
}

provider "azurerm" {
  features {}
  resource_provider_registrations = "none"
  subscription_id                 = var.azure_subscription_id
  tenant_id                       = var.azure_tenant_id
}

variable "azure_subscription_id" {
  description = "Subscription ID de Azure (ej. Azure for Students)."
  type        = string
}

variable "azure_tenant_id" {
  description = "Tenant ID de Entra ID / Azure AD (requerido con Azure CLI WAM en Windows)."
  type        = string
}

variable "azure_resource_group_name" {
  type    = string
  default = "rg-dermaguard-multicloud"
}

variable "azure_location" {
  type    = string
  default = "eastus2"
}

variable "ai_foundry_account_name" {
  type    = string
  default = "dermaguard-foundry-uai26"
}

variable "gpt_deployment_name" {
  type    = string
  default = "gpt-5.5"
}

variable "gpt_model_name" {
  type    = string
  default = "gpt-5.5"
}

variable "gpt_model_version" {
  type    = string
  default = "2026-04-24"
}

variable "gpt_capacity_ktpm" {
  type    = number
  default = 50
}

variable "search_service_name" {
  type    = string
  default = "dermaguard-search-uai26"
}

variable "search_location" {
  type    = string
  default = "southcentralus"
}

variable "storage_account_name" {
  type    = string
  default = "dermaguardkbuai26"
}

variable "clinic_allowed_cidr" {
  type    = string
  default = "192.168.10.0/24"
}

module "azure_foundation" {
  source = "../modules/azure_foundation"

  azure_resource_group_name = var.azure_resource_group_name
  azure_location            = var.azure_location
  ai_foundry_account_name   = var.ai_foundry_account_name
  gpt_deployment_name       = var.gpt_deployment_name
  gpt_model_name            = var.gpt_model_name
  gpt_model_version         = var.gpt_model_version
  gpt_capacity_ktpm         = var.gpt_capacity_ktpm
  search_service_name       = var.search_service_name
  search_location           = var.search_location
  storage_account_name      = var.storage_account_name
  clinic_allowed_cidr       = var.clinic_allowed_cidr
}

output "ai_foundry_endpoint" {
  value = module.azure_foundation.ai_foundry_endpoint
}

output "ai_foundry_primary_key" {
  value     = module.azure_foundation.ai_foundry_primary_key
  sensitive = true
}

output "gpt_deployment_name" {
  value = module.azure_foundation.gpt_deployment_name
}

output "search_endpoint" {
  value = module.azure_foundation.search_endpoint
}

output "search_primary_key" {
  value     = module.azure_foundation.search_primary_key
  sensitive = true
}

output "storage_account_name" {
  value = module.azure_foundation.storage_account_name
}

output "azure_nsg_id" {
  value = module.azure_foundation.nsg_id
}
