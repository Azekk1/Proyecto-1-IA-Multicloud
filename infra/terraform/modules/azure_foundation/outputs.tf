output "resource_group_name" {
  value = azurerm_resource_group.dermaguard.name
}

output "ai_foundry_endpoint" {
  value = "https://${azurerm_cognitive_account.ai_foundry.custom_subdomain_name}.openai.azure.com/"
}

output "ai_foundry_primary_key" {
  value     = azurerm_cognitive_account.ai_foundry.primary_access_key
  sensitive = true
}

output "gpt_deployment_name" {
  value = azurerm_cognitive_deployment.gpt_primary.name
}

output "embedding_deployment_name" {
  value = azurerm_cognitive_deployment.embeddings.name
}

output "search_endpoint" {
  value = "https://${azurerm_search_service.clinical_rag.name}.search.windows.net"
}

output "search_primary_key" {
  value     = azurerm_search_service.clinical_rag.primary_key
  sensitive = true
}

output "storage_account_name" {
  value = azurerm_storage_account.clinical_kb.name
}

output "storage_primary_connection_string" {
  value     = azurerm_storage_account.clinical_kb.primary_connection_string
  sensitive = true
}

output "nsg_id" {
  value = azurerm_network_security_group.clinical_zerotrust.id
}
