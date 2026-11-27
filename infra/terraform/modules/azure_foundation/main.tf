# ==============================================================================
# Módulo Azure Foundation — Azure AI Foundry (GPT-5.5 + Embeddings) +
# Azure AI Search (KB1 + KB2) + Blob Storage + NSG Zero-Trust
# ==============================================================================

resource "azurerm_resource_group" "dermaguard" {
  name     = var.azure_resource_group_name
  location = var.azure_location

  tags = {
    project     = "dermaguard-ai"
    compliance  = "ley-20584"
    managed_by  = "terraform"
    environment = "clinical-multicloud"
  }
}

# 1. Azure AI Services / Azure AI Foundry (Stateless Cognitive Inference)
resource "azurerm_cognitive_account" "ai_foundry" {
  name                          = var.ai_foundry_account_name
  location                      = azurerm_resource_group.dermaguard.location
  resource_group_name           = azurerm_resource_group.dermaguard.name
  kind                          = "AIServices"
  sku_name                      = "S0"
  custom_subdomain_name         = var.ai_foundry_account_name
  public_network_access_enabled = true

  tags = {
    project    = "dermaguard-ai"
    managed_by = "terraform"
  }
}

# 2. Deployment Modelo Frontera: GPT-5.5 (vigente hasta 2027-10-26)
resource "azurerm_cognitive_deployment" "gpt_primary" {
  name                 = var.gpt_deployment_name
  cognitive_account_id = azurerm_cognitive_account.ai_foundry.id

  model {
    format  = "OpenAI"
    name    = var.gpt_model_name
    version = var.gpt_model_version
  }

  sku {
    name     = "GlobalStandard"
    capacity = var.gpt_capacity_ktpm
  }
}

# 3. Deployment Embeddings: text-embedding-3-small (vigente hasta 2028-02-09)
resource "azurerm_cognitive_deployment" "embeddings" {
  name                 = "text-embedding-3-small"
  cognitive_account_id = azurerm_cognitive_account.ai_foundry.id

  model {
    format  = "OpenAI"
    name    = "text-embedding-3-small"
    version = "1"
  }

  sku {
    name     = "GlobalStandard"
    capacity = 50
  }

  depends_on = [azurerm_cognitive_deployment.gpt_primary]
}

# 4. Azure AI Search (Free Tier = $0/mes — aloja KB1 Criterios + KB2 Triage)
resource "azurerm_search_service" "clinical_rag" {
  name                = var.search_service_name
  resource_group_name = azurerm_resource_group.dermaguard.name
  location            = var.search_location
  sku                 = "free"

  tags = {
    project    = "dermaguard-ai"
    managed_by = "terraform"
  }
}

# 5. Azure Blob Storage para corpus documental oficial (consenso.pdf, guia.pdf, protocolo triage)
resource "azurerm_storage_account" "clinical_kb" {
  name                            = var.storage_account_name
  resource_group_name             = azurerm_resource_group.dermaguard.name
  location                        = azurerm_resource_group.dermaguard.location
  account_tier                    = "Standard"
  account_replication_type        = "LRS"
  min_tls_version                 = "TLS1_2"
  allow_nested_items_to_be_public = false

  tags = {
    project    = "dermaguard-ai"
    managed_by = "terraform"
  }
}

resource "azurerm_storage_container" "kb_docs" {
  name                  = "clinical-knowledge-bases"
  storage_account_id    = azurerm_storage_account.clinical_kb.id
  container_access_type = "private"
}

# 6. Network Security Group Zero-Trust (Reglas perimetrales clínicas)
resource "azurerm_network_security_group" "clinical_zerotrust" {
  name                = "nsg-dermaguard-zerotrust"
  location            = azurerm_resource_group.dermaguard.location
  resource_group_name = azurerm_resource_group.dermaguard.name

  security_rule {
    name                       = "Allow-Clinic-HTTPS-Inbound"
    priority                   = 100
    direction                  = "Inbound"
    access                     = "Allow"
    protocol                   = "Tcp"
    source_port_range          = "*"
    destination_port_range     = "443"
    source_address_prefix      = var.clinic_allowed_cidr
    destination_address_prefix = "*"
  }

  security_rule {
    name                       = "Deny-All-Internet-Inbound"
    priority                   = 200
    direction                  = "Inbound"
    access                     = "Deny"
    protocol                   = "*"
    source_port_range          = "*"
    destination_port_range     = "*"
    source_address_prefix      = "Internet"
    destination_address_prefix = "*"
  }

  security_rule {
    name                       = "Allow-HTTPS-MultiCloud-Outbound"
    priority                   = 110
    direction                  = "Outbound"
    access                     = "Allow"
    protocol                   = "Tcp"
    source_port_range          = "*"
    destination_port_range     = "443"
    source_address_prefix      = "*"
    destination_address_prefix = "Internet"
  }

  tags = {
    project     = "dermaguard-ai"
    compliance  = "ley-20584"
    managed_by  = "terraform"
    environment = "clinical-multicloud"
  }
}
