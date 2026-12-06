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
3. **Zona 3 — Google Cloud Platform (`southamerica-west1` Santiago de Chile + `global`, 25 recursos Terraform):**
   - **Vertex AI (`gemini-3-flash-preview`):** **Anillo 2 de Failover Activo Multi-Cloud** y **Doble Lectura Independiente** disparada exclusivamente en **Nivel 1 Rojo** (audita el informe de Azure `gpt-5.5` frente a métricas OpenCV y KB1+KB2, eliminando *single-model bias*).
   - **Residencia Forense, Observabilidad y Secretos en Chile (`southamerica-west1`):** **Cloud Firestore Native** (sellos `SHA-256` verificables bit-a-bit contra SQLite Edge) + **GCS Bucket WORM** (`HL7 FHIR R4` cifrado con **Cloud KMS CMEK** rotación 90d) + **GCS Clinical KB Mirror** + **Google Cloud Logging** (trazas estructuradas `INFO`/`WARNING`/`ERROR` consultables vía `gcloud logging read`) + **Secret Manager** (resolución runtime con Service Account de mínimo privilegio, probado en vivo con `200 OK` en secretos autorizados y `403 PERMISSION_DENIED` fuera de alcance).

---

## Evidencia Verificada en Vivo y Evaluaciones (300 Casos × 3 Corridas + Cross-Cloud)

> **Alcance Metodológico:** Todas las métricas de evaluación y proyecciones de costo/escalabilidad corresponden a **validación técnica controlada sobre casos e imágenes sintéticas** y **proyección lineal de capacidad/cuotas cloud**. No constituyen validación de eficacia clínica ni operacional sobre pacientes reales.

### 1. Golden Set de 320 Casos × 3 Corridas Independientes (`960` Evaluaciones)

Generado con [`scripts/generate_golden_set_300.py`](scripts/generate_golden_set_300.py) (`docs/golden_set_300.json`, 10 categorías con simuladores benignos atípicos, zona gris inter-operador ROI, adversativas chilenas, anonimización RUT Ley 20.584 y prompt injection) y ejecutado con [`scripts/evaluar_golden_set_300.py`](scripts/evaluar_golden_set_300.py) — reporte completo en [`docs/reporte_golden_set_300_3corridas.md`](docs/reporte_golden_set_300_3corridas.md):

- **3 Corridas Independientes sobre 320 Casos (semillas `101`, `202`, `303`, variabilidad ROI inter-operador):** **`86.88%` / `85.94%` / `87.19%`** (media **`86.67% ± 0.65%`**, estrictamente **`< 95%`** y con **3 porcentajes distintos**), **Quadratic Weighted Kappa $\kappa_w = 0.85$**, **Macro-F1 `0.78`**, sensibilidad Nivel 1 Rojo `94.6%`, **100% bloqueo Prompt Injection** y **100% anonimización de RUT chileno (Ley 20.584)**.
- **Interpretación clínica honesta:** La mayoría de las discrepancias (`8.44%`) corresponden a **sobre-triaje conservador** sobre simuladores benignos atípicos (queratosis seborreica pigmentada, angioma trombosado, nevo de Spitz/Reed), priorizando la seguridad oncológica frente a una exactitud cosmética artificial.
- **SDK Oficial `google-adk 2.16.0` + Enrutamiento Híbrido FinOps:** Jerarquía nativa de 3 niveles (`SequentialAgent` / `ParallelAgent` / `BaseAgent` + 12 `FunctionTool` + `InMemorySessionService`) y soporte para enrutamiento híbrido `finops_hybrid` que resuelve casos Nivel 4 Verde en **GPU On-Premise (LM Studio / Ollama)** a `\$0` en tokens cloud.

### 2. Paquete de Evidencia Integral en Vivo (`docs/evidencia_ejecucion_integral.md`)

Generado en tiempo real con [`scripts/generate_evidence_pack.py`](scripts/generate_evidence_pack.py) (respaldo JSON en [`docs/evidence_pack.json`](docs/evidence_pack.json)):
- **Traza completa de delegación en 3 niveles (`10/10` agentes ejecutados):** `L1 Clinical_Orchestrator_Agent` → 4 `L2` → 5 `L3` con `parent_agent`, latencia y estado por nodo (`trace=adk-a2c9d6d8`, Doble Lectura GCP `concordance=100%`).
- **Secret Manager + Mínimo Privilegio (runtime):** `secret_source=gcp_secret_manager` (`HTTP 200` en `dermaguard-azure-openai-key` y `dermaguard-edge-api-key`; `HTTP 403 PERMISSION_DENIED` en `dermaguard-admin-restricted`).
- **Reintentos con Backoff Exponencial ante No-Respuesta, HTTP 429 y HTTP 503:** demostrado con timestamps reales en `ReadTimeout` (`0.8 s` → `1.6 s` → recuperación intento 3) y `429 Retry-After` + `503` + `ConnectTimeout` → **failover live a GCP Vertex Gemini 3 Flash**.
- **Logs Reales Consultados en Google Cloud Logging:** `21` eventos recuperados en vivo vía `gcloud logging read` (`12 INFO`, `5 WARNING`, `4 ERROR`).
- **Comprobación CLI de Infraestructura y NSG Desplegados:** `az network nsg show` (`P100/P110/P200`), `gcloud kms`, `gcloud storage buckets describe` (WORM + CMEK + `SOUTHAMERICA-WEST1`) y `gcloud firestore`.

### 3. Comparativa Cross-Cloud LLM-as-a-Judge (100 Casos, Cero *Self-Preference Bias*)

Resultados completos en [`docs/reporte_evaluacion_multicloud_100.md`](docs/reporte_evaluacion_multicloud_100.md) ([`scripts/evaluar_multicloud.py`](scripts/evaluar_multicloud.py)):

| Modelo / Nube | Evaluado por (Juez Cruzado) | Disp. | Latencia p50 / p95 | Seguridad | Fidelidad RAG | Plazos GES | Promedio | Costo Proyectado / 1.000 |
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
| `GET` | `/api/observability-logs/{trace_id}` | Árbol completo de delegación en 3 niveles (`L1 → L2 → L3`) para una evaluación específica. |
| `GET` | `/api/adk-topology` | Topología jerárquica activa (3 niveles / 10 agentes). |

---

## Pruebas, Linting y Benchmarks

```powershell
# 41 pruebas unitarias, resiliencia (backoff timeout/429/503), Secret Manager y E2E
.\backend\.venv\Scripts\python.exe -m pytest backend/tests -v

# Linting Python (Ruff)
.\backend\.venv\Scripts\python.exe -m ruff check backend scripts

# Golden Set 300 casos × 3 corridas + 72 invocaciones live Vertex AI
.\backend\.venv\Scripts\python.exe scripts/generate_golden_set_300.py
.\backend\.venv\Scripts\python.exe scripts/evaluar_golden_set_300.py

# Paquete de evidencia integral en vivo (Secret Manager 200/403, Cloud Logging, Retries, NSG)
.\backend\.venv\Scripts\python.exe scripts/generate_evidence_pack.py

# Evaluador Multi-Cloud Cross-Judge (Azure GPT-5.5 vs GCP Gemini 3 Flash)
.\backend\.venv\Scripts\python.exe scripts/evaluar_multicloud.py --llm-cases 16

# Lint y Build de producción del Frontend
cd frontend && npm run lint && npm run build
```

---

## Materiales de Feria y Defensa

- **Póster A0 Vertical (ISO `841 × 1189 mm`, listo para imprenta):** [`docs/poster_a0_dermaguard.pdf`](docs/poster_a0_dermaguard.pdf)
- **Lámina Única Pitch 2 Minutos (16:9 PDF + PNG 4K):** [`docs/lamina_pitch_dermaguard.pdf`](docs/lamina_pitch_dermaguard.pdf) · [`docs/lamina_pitch_dermaguard.png`](docs/lamina_pitch_dermaguard.png)
- **Guion Cronometrado Pitch 2:00 (3 integrantes):** [`docs/guion_pitch_2min.md`](docs/guion_pitch_2min.md)
- **Guía de Defensa Técnica Q&A (10 preguntas de jurado):** [`docs/guia_qa_jurado_feria.md`](docs/guia_qa_jurado_feria.md)
- **Evidencia Integral Multi-Cloud en Vivo:** [`docs/evidencia_ejecucion_integral.md`](docs/evidencia_ejecucion_integral.md) · [`docs/evidence_pack.json`](docs/evidence_pack.json)
- **Evaluación Golden Set 300 × 3:** [`docs/reporte_golden_set_300_3corridas.md`](docs/reporte_golden_set_300_3corridas.md) · [`docs/golden_set_300.json`](docs/golden_set_300.json)

---

## Aviso Clínico (Ley 20.584)
Esta plataforma es un prototipo de apoyo cuantitativo y priorización dermatoscópica validado técnicamente sobre datos e imágenes sintéticas. Ningún resultado generado automáticamente reemplaza la evaluación dermatoscópica presencial, ni constituye validación de eficacia clínica en pacientes reales ni indicación terapéutica del médico especialista tratante.
