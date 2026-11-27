# Infraestructura Multi-Cloud como Código (Terraform) — DermaGuard AI

Siguiendo la mejor práctica de **aislamiento de *blast radius* Multi-Cloud**, cada nube tiene su propio stack y estado independiente (`gcp/` y `azure/`). Así una caída o expiración de credenciales en una nube nunca bloquea el despliegue ni operación de la otra.

## Estructura
```text
infra/terraform/
├── gcp/                 # Stack independiente GCP Santiago (southamerica-west1)
├── azure/               # Stack independiente Azure Zero-Trust (NSG + data RG Foundry)
└── modules/
    ├── gcp_platform/    # Cloud KMS (CMEK), GCS WORM, Firestore Native, Secret Manager, Vertex AI, IAM Least Privilege
    └── azure_foundation/# Data read-only RG Foundry + Network Security Group Zero-Trust
```

## Despliegue Stack GCP Santiago (`southamerica-west1`)

```powershell
cd infra/terraform/gcp
copy terraform.tfvars.example terraform.tfvars
$env:GOOGLE_OAUTH_ACCESS_TOKEN = (gcloud auth print-access-token)
terraform init
terraform apply
terraform output -raw env_snippet
```

## Despliegue Stack Azure Zero-Trust (Opcional)

```powershell
az login
cd infra/terraform/azure
copy terraform.tfvars.example terraform.tfvars
terraform init
terraform plan
```
