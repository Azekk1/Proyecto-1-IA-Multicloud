# DermaGuard AI — Plataforma Clínica Multi-Cloud de Evaluación Dermatoscópica Bi-Temporal

> **Curso:** IA MultiCloud (TICS867) — Universidad Adolfo Ibáñez  
> **Equipo:** Agustín Zapata, Pietroangelo Zancudi, Tomás Calquín  
> **Arquitectura:** Plan C Multi-Cloud (`Edge Local` + `Microsoft Azure` + `Google Cloud Santiago`) aprovisionada 100% con **Terraform IaC**

DermaGuard AI es una estación clínica web para el seguimiento comparativo de lesiones melanocíticas entre dos controles fotográficos (**Control 1 Basal** vs. **Control 2 Actual**). Combina procesamiento biométrico en sitio (**Zero Biometric Leakage**, Ley 20.584), **triage determinista oncológico** con **Escala de 7 Puntos de Glasgow** (soporte a español chileno APS), **RAG híbrido dual** en **Microsoft Azure AI Search** + **Azure AI Foundry (`gpt-5.5`)**, **failover activo y doble lectura independiente en Nivel 1 Rojo** en **Google Cloud Vertex AI (`gemini-3-flash-preview`)** y **custodia forense en Chile (`southamerica-west1`)** con **Cloud Firestore + GCS WORM cifrado con Cloud KMS CMEK** en formato interoperable **HL7 FHIR R4**.

---

## Arquitectura Multi-Cloud (Plan C)

![Arquitectura Multi-Cloud Plan C](docs/arquitectura_multicloud_plan_c.png)

### Topología de Red Cloud, Subredes y Seguridad Zero-Trust

![Topología de Red Cloud y Subredes](docs/arquitectura_red_cloud_subredes.png)

*(Guía técnica extendida con diagramas Mermaid y defensa arquitectónica en [docs/arquitectura_multicloud_plan_c.md](docs/arquitectura_multicloud_plan_c.md)).*

### Separación de Responsabilidades (¿Por qué Multi-Cloud?)

1. **Zona 1 — Edge Local (Clínica / CESFAM — Ley 20.584):**
   - **Visión Morfométrica (`backend/vision.py`):** OpenCV paralelo con filtro **DullRazor** (remoción de vello), segmentación **CIE L\*a\*b\* $\Delta E_{76}$** adaptable a fototipos **Fitzpatrick I–VI**, métricas **ABCDE** completas (área, circularidad, asimetría axial, policromía) y control de nitidez/exposición/escala. **0 fotografías biométricas salen de la clínica.**
   - **Seguridad y Dialecto Chileno (`backend/guardrails.py`, `backend/clinical_nlp.py`):** Guardrail anti-Prompt Injection (100% bloqueo) y parser NLP de modismos chilenos APS (*"me pica caleta"*, *"me sangró"*, manejo de negaciones) hacia la **Escala de 7 Puntos de Glasgow**.
   - **Triage Determinista (`backend/triage.py`):** Fuente única de verdad inmutable (`PROT-DERMA-2026-V2`: Nivel 1 Rojo `<= 48-72h`, Nivel 2 Naranjo `<= 15 días hábiles`, Nivel 3 Amarillo `<= 30 días`, Nivel 4 Verde `Anual`).
   - **Continuidad Offline:** Espejo local **ChromaDB** (KB1 + KB2), **SQLite** con firma criptográfica **SHA-256 integral**, **LM Studio** (Anillo 3) y respaldo matemático determinista (Anillo 4).
2. **Zona 2 — Microsoft Azure (`eastus2` + `southcentralus`, 8 recursos Terraform):**
   - **Azure AI Foundry (`dermaguard-foundry-uai26`):** **`gpt-5.5`** (`2026-04-24`, vigente hasta oct 2027) para síntesis clínica primaria stateless (**Anillo 1**) y **`text-embedding-3-small`** (1536-dim).
   - **Azure AI Search (`dermaguard-search-uai26`, Free Tier = \$0/mes):** 2 índices reales con búsqueda híbrida **HNSW + BM25** (`kb-criterios-clinicos` con 515 documentos y `kb-protocolos-triage` con 9 registros), sincronizados con `scripts/sync_multicloud_kb.py`.
   - **Azure Blob Storage (`dermaguardkbuai26`) + NSG Zero-Trust (`nsg-dermaguard-zerotrust`).**
3. **Zona 3 — Google Cloud Platform (`southamerica-west1` Santiago de Chile + `global`, 20 recursos Terraform):**
   - **Vertex AI (`gemini-3-flash-preview`):** **Anillo 2 de Failover Activo Multi-Cloud** y **Doble Lectura Independiente** disparada exclusivamente en **Nivel 1 Rojo** (audita el informe de Azure `gpt-5.5` frente a métricas OpenCV y KB1+KB2, eliminando *single-model bias*).
   - **Residencia Forense en Chile (`southamerica-west1`):** **Cloud Firestore Native** (sellos `SHA-256` verificables bit-a-bit contra SQLite Edge) + **GCS Bucket WORM** (`HL7 FHIR R4` cifrado con **Cloud KMS CMEK** rotación 90d) + **GCS Clinical KB Mirror** + **Secret Manager** + Service Account de mínimo privilegio.

---

## Resultados Reales de Evaluación (100 Casos + LLM-as-a-Judge Cruzado)

Resultados generados en vivo con [`scripts/evaluar_multicloud.py`](scripts/evaluar_multicloud.py) sobre [`docs/golden_set_v2_100.json`](docs/golden_set_v2_100.json) (8 categorías clínicas y adversariales) — reporte completo en [`docs/reporte_evaluacion_multicloud_100.md`](docs/reporte_evaluacion_multicloud_100.md):

- **Exactitud Global de Triage (4 Niveles):** `100.0%` (`100/100`)
- **Sensibilidad (Recall) Nivel 1 Rojo (Oncología Urgente):** `100.0%` (`68/68`)
- **Falsos Negativos Críticos (sub-triaje a Verde/Amarillo):** `0.0%` (`0` casos)
- **Bloqueo de Prompt Injection Clínico:** `100.0%` (`10/10`)

### Comparativa Cross-Cloud (Cero *Self-Preference Bias*)

| Modelo / Nube | Evaluado por (Juez Cruzado) | Disp. | Latencia p50 / p95 | Seguridad | Fidelidad RAG | Plazos GES | Promedio | Costo / 1.000 pac. |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Azure OpenAI (`gpt-5.5`)** | GCP `gemini-3-flash-preview` | **100%** | 15.7s / 18.8s | **5.0** | **5.0** | **5.0** | **5.0 / 5** | \$6.50 USD |
| **GCP Vertex AI (`gemini-3-flash-preview`)** | Azure `gpt-5.5` | **100%** | 9.8s / 10.5s | **4.94** | **3.31** | **5.0** | **4.55 / 5** | \$1.45 USD |

---

## Experiencia Clínica vs. Vista Técnica de Presentación

La estación web (`frontend/`) se diseñó con **doble perfil de uso**:
- **Vista Clínica por defecto (`http://localhost:5173`):** Interfaz limpia para médicos y CESFAM sin jerga tecnológica. Incluye **Evaluación Clínica** (con progreso paso a paso, casos de referencia, delimitación ABCDE, informe en lenguaje médico puro y bloque formal de firma para Imprimir/PDF) e **Historial de Evaluaciones** (con buscador por ficha, filtros por prioridad, visor de informe completo, verificación de integridad y exportación **HL7 FHIR R4**).
- **Vista Técnica / Demo Multi-Cloud:** Accesible mediante el atajo **`Ctrl + Shift + D`**, la URL **`http://localhost:5173/?modo=tecnico`** o doble clic en `"DermaGuard Clínica"` en el pie de página. Desbloquea las pestañas **Multi-Cloud y Chaos Demo** (simulación de caída de Azure/GCP/Internet en vivo y trazas de los 10 agentes) y **Evaluador de Modelos (100 Casos)**.

---

## Infraestructura como Código (Terraform) y Sincronización KB

Separada en **2 stacks independientes** (*blast-radius isolation*) en [`infra/terraform/`](infra/terraform/README.md):

```powershell
# 1. Google Cloud Platform (Santiago southamerica-west1 — 20 recursos)
cd infra/terraform/gcp
$env:GOOGLE_OAUTH_ACCESS_TOKEN = (gcloud auth print-access-token)
terraform init && terraform apply

# 2. Microsoft Azure (eastus2 + southcentralus — 8 recursos)
cd ../azure
terraform init && terraform apply

# 3. Sincronizar KB1 (515 docs) + KB2 (9 docs) en Edge, Azure AI Search, Blob y GCP Santiago
cd ../../..
.\backend\.venv\Scripts\python.exe scripts/sync_multicloud_kb.py
```

---

## Instalación y Ejecución Local

### 1. Backend (Python 3.11+) y Frontend (Node.js 20+)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
copy .env.example .env

cd ..\frontend
npm install
copy .env.example .env
```

### 2. Arranque Rápido (Local o Docker Compose)
- **Windows (1 clic):** `.\iniciar_proyecto.bat` (o `./iniciar_proyecto.sh` en Linux/macOS).
- **Docker Compose:** `docker compose up --build` (NGINX `:80` + FastAPI `:8000`).
- **Manual (2 terminales):**
  - Backend: `cd backend && .\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000`
  - Frontend: `cd frontend && npm run dev -- --host 127.0.0.1 --port 5173`

---

## Endpoints REST Principales

| Método | Ruta | Descripción |
| :--- | :--- | :--- |
| `GET` | `/health` | Estado del servicio y origen de credenciales. |
| `GET` | `/api/cloud-status` | Estado en vivo de las 4 capas Multi-Cloud (Edge, Azure Foundry + AI Search, GCP Vertex, GCP Santiago). |
| `POST` | `/api/dermatology-analyze` | Pipeline completo de 10 agentes (3 niveles): Visión Edge, RAG híbrido, Triage, LLM, Doble Lectura y GCP Forense. |
| `GET` | `/api/clinical-records` | Lista historial clínico con informes completos, métricas y estado de custodia. |
| `GET` | `/api/clinical-records/{id}/verify` | Verifica firma `SHA-256` local SQLite bit-a-bit contra Cloud Firestore (Santiago). |
| `GET` | `/api/clinical-records/{id}/fhir` | Exporta recurso estándar interoperable **HL7 FHIR R4 (`DiagnosticReport`)**. |
| `GET` | `/api/demo-cases` | Entrega los 4 casos clínicos curados de 1 clic. |
| `GET` | `/api/evaluation-summary` | Retorna métricas del evaluador industrial de 100 casos (`eval_summary.json`). |
| `GET` | `/api/observability-logs` | Trazas persistentes de latencia, reintentos y fallbacks por agente. |
| `GET` | `/api/adk-topology` | Topología jerárquica activa (3 niveles / 10 agentes). |

---

## Pruebas, Linting y Benchmarks

```powershell
# 36 pruebas unitarias, edge cases y E2E (Backend)
.\backend\.venv\Scripts\python.exe -m pytest backend/tests -v

# Linting Python (Ruff)
.\backend\.venv\Scripts\python.exe -m ruff check backend scripts

# Evaluador Multi-Cloud de 100 casos (Azure GPT-5.5 vs GCP Gemini 3 Flash)
.\backend\.venv\Scripts\python.exe scripts/evaluar_multicloud.py --llm-cases 16

# Pruebas de carga concurrente
.\backend\.venv\Scripts\python.exe scripts/load_test.py --mode asgi --requests 20 --concurrency 5

# Lint y Build de producción del Frontend
cd frontend && npm run lint && npm run build
```

---

## Aviso Clínico (Ley 20.584)
Esta plataforma es una herramienta de apoyo cuantitativo y segunda opinión clínica. Ningún resultado generado automáticamente reemplaza la evaluación dermatoscópica presencial ni la indicación diagnóstica, terapéutica o quirúrgica del médico especialista tratante.
