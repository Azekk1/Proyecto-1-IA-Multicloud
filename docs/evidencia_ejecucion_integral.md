# Evidencia Verificada de Ejecución Integral Multi-Cloud — DermaGuard AI

- **Generado en vivo (UTC):** `2026-12-01T21:08:02.396300+00:00`
- **Respaldo JSON completo:** `docs/evidence_pack.json`
- **Nota de alcance:** Todas las pruebas clínicas se ejecutan sobre imágenes dermatoscópicas sintéticas controladas para validación técnica de arquitectura, seguridad, observabilidad y resiliencia. **No constituye validación de eficacia clínica sobre pacientes reales.**

---

## 1. Ejecución Integral Multi-Cloud + Escritura Autenticada + Anti-Manipulación

- **Trace ID en vivo:** `adk-a2c9d6d8` | **Registro SQLite ID:** `4`
- **Triage determinista:** `Nivel 1 (Rojo) — Prioridad Alta / Urgencia (<= 48–72 h)` (Glasgow `7` pts)
- **Proveedor primario:** `azure_gpt4o` | **Latencia total:** `33439.43 ms` | **Costo estimado:** `$0.008 USD`
- **Doble Lectura Cross-Cloud (GCP Gemini 3 Flash):** `performed=True` | `concordance=100%` | `audit_passed=True`
- **Escritura autenticada GCP Firestore (Santiago):** `projects/dermaguard-uai-2026/databases/(default)/documents/clinical_evaluations/adk-a2c9d6d8` (`synced=True`)
- **Archivo HL7 FHIR R4 en GCS WORM KMS (Santiago):** `gs://dermaguard-uai-2026-dermaguard-forensic-worm/fhir/adk-a2c9d6d8.json` (`synced=True`)
- **Verificación SHA-256 inicial vs GCP Santiago:** `valid=True` | `cross_cloud_match=True`
- **Tamper Test (alteración SQLite detectada contra GCP Santiago):** `valid=False` | `cross_cloud_match=False` -> Restaurado: `valid=True`

---

## 2. Traza Completa de Delegación en 3 Niveles (10/10 Agentes Ejecutados)

| Nivel | Agente | Padre (`parent_agent`) | Spans | Latencia Acumulada | Estados Observados |
|---|---|---|---:|---:|---|
| `ADK-L1` | `Clinical_Orchestrator_Agent` | `ROOT` | 4 | 33440.28 ms | `GUARDRAIL_BLOCKED, OK, OK, OK` |
| `ADK-L2` | `Vision_Coordinator` | `Clinical_Orchestrator_Agent` | 1 | 491.18 ms | `OK` |
| `ADK-L2` | `Clinical_RAG_Coord` | `Clinical_Orchestrator_Agent` | 1 | 5076.52 ms | `OK` |
| `ADK-L3` | `Guidelines_KB_Agent` | `Clinical_RAG_Coord` | 1 | 5064.98 ms | `OK` |
| `ADK-L3` | `Triage_Protocol_Agent` | `Clinical_RAG_Coord` | 1 | 5006.15 ms | `OK` |
| `ADK-L2` | `LLM_Inference_Coord` | `Clinical_Orchestrator_Agent` | 1 | 25725.36 ms | `OK` |
| `ADK-L3` | `Prompt_Synthesis_Worker` | `LLM_Inference_Coord` | 1 | 21770.84 ms | `OK` |
| `ADK-L3` | `Cross_Cloud_Clinical_Auditor` | `LLM_Inference_Coord` | 1 | 3899.09 ms | `OK` |
| `ADK-L2` | `Persistence_Coord` | `Clinical_Orchestrator_Agent` | 1 | 2047.56 ms | `OK` |
| `ADK-L3` | `Audit_Security_Worker` | `Persistence_Coord` | 1 | 2037.98 ms | `OK` |

---

## 3. Secret Manager e Identidad de Mínimo Privilegio (Solo Magíster)

- **Resolución runtime de `AZURE_OPENAI_API_KEY`:** `secret_source=gcp_secret_manager` (`resolved=True`)
- **Secreto autorizado (`dermaguard-azure-openai-key`):** HTTP `200` (`projects/22571485938/secrets/dermaguard-azure-openai-key/versions/1` en `southamerica-west1`)
- **Secreto autorizado (`dermaguard-edge-api-key`):** HTTP `200` (`projects/22571485938/secrets/dermaguard-edge-api-key/versions/1` en `southamerica-west1`)
- **Secreto fuera de alcance IAM (`dermaguard-admin-restricted`):** HTTP `403` (`authorized=False` — **PERMISSION_DENIED demostrado**)
- **Roles de proyecto de `dermaguard-edge-sync` (sin Owner/Editor):** `roles/aiplatform.user, roles/datastore.user, roles/logging.logWriter`

---

## 4. Reintentos con Backoff Exponencial ante No-Respuesta, HTTP 429 y HTTP 503 (Criterios 5.2 y 5.3 Magíster)

### Escenario 3A — No-Respuesta (`httpx.ReadTimeout` ×2) → Backoff Exponencial Real → Recuperación Intento 3
- **Trace ID:** `adk-retry-timeout-9215` | **Tiempo total (incluye sleeps reales 0.8s + 1.6s):** `2818.34 ms` | **Intentos:** `3` | **Proveedor final:** `azure_gpt4o`

| Timestamp (UTC) | Acción | Estado | Latencia | Detalle |
|---|---|---|---:|---|
| `2026-12-01T21:06:55.533401+00:00` | `azure_gpt4o_failed (attempt 1/3)` | `TIMEOUT` | 152.22 ms | category=timeout_no_response backoff_sleep_sec=0.8s | No response from Azure AI Foundry after timeout (simulated attempt 1) |
| `2026-12-01T21:06:56.519526+00:00` | `azure_gpt4o_failed (attempt 2/3)` | `TIMEOUT` | 164.07 ms | category=timeout_no_response backoff_sleep_sec=1.6s | No response from Azure AI Foundry after timeout (simulated attempt 2) |
| `2026-12-01T21:06:58.167554+00:00` | `azure_gpt4o (attempt 3/3)` | `RETRY` | 0.11 ms | provider=azure_gpt4o report_chars=87 |

### Escenario 3B — HTTP 429 (`Retry-After: 1`) + HTTP 503 + `ConnectTimeout` → Failover LIVE a GCP Vertex Gemini 3 Flash
- **Trace ID:** `adk-retry-429-failover-9220` | **Tiempo total:** `9863.47 ms` | **Proveedor failover final:** `gcp_gemini` (`3803` caracteres reales generados en GCP)

| Timestamp (UTC) | Acción | Estado | Latencia | Detalle |
|---|---|---|---:|---|
| `2026-12-01T21:07:00.075789+00:00` | `azure_gpt4o_failed (attempt 1/3)` | `RETRY` | 0.19 ms | category=http_429_rate_limit backoff_sleep_sec=1.0s | 429 Too Many Requests (quota burst) |
| `2026-12-01T21:07:01.089141+00:00` | `azure_gpt4o_failed (attempt 2/3)` | `RETRY` | 0.37 ms | category=http_503_server_error backoff_sleep_sec=1.6s | 503 Service Unavailable (backend overload) |
| `2026-12-01T21:07:02.724204+00:00` | `azure_gpt4o_failed (attempt 3/3)` | `TIMEOUT` | 0.46 ms | category=timeout_no_response retries_exhausted=true | ConnectTimeout: no response from Azure endpoint on final retry |
| `2026-12-01T21:07:09.912997+00:00` | `gcp_gemini_active_failover (attempt 1/2)` | `FALLBACK_GCP` | 7163.15 ms | provider=gcp_gemini report_chars=3803 |

---

## 5. Logs Reales Consultados en Google Cloud Logging (Criterios 5.1 y 5.2)

- **Log Stream:** `projects/dermaguard-uai-2026/logs/dermaguard-multicloud-adk`
- **Consulta verificada (`gcloud logging read`):** `21` eventos recuperados en vivo.
- **Distribución de severidades observadas en Cloud Logging:** `{'INFO': 12, 'WARNING': 5, 'ERROR': 4}`

| Timestamp Cloud | Severidad | Trace ID | Agente | Estado | Detalle |
|---|---|---|---|---|---|
| `2026-12-01T21:07:09.912997Z` | **WARNING** | `adk-retry-429-failover-9220` | `Prompt_Synthesis_Worker` | `FALLBACK_GCP` | provider=gcp_gemini report_chars=3803 |
| `2026-12-01T21:07:02.724204Z` | **ERROR** | `adk-retry-429-failover-9220` | `Prompt_Synthesis_Worker` | `TIMEOUT` | category=timeout_no_response retries_exhausted=true | ConnectTimeout: no response from Azure en |
| `2026-12-01T21:07:01.089141Z` | **WARNING** | `adk-retry-429-failover-9220` | `Prompt_Synthesis_Worker` | `RETRY` | category=http_503_server_error backoff_sleep_sec=1.6s | 503 Service Unavailable (backend overlo |
| `2026-12-01T21:07:00.075789Z` | **WARNING** | `adk-retry-429-failover-9220` | `Prompt_Synthesis_Worker` | `RETRY` | category=http_429_rate_limit backoff_sleep_sec=1.0s | 429 Too Many Requests (quota burst) |
| `2026-12-01T21:06:58.167554Z` | **WARNING** | `adk-retry-timeout-9215` | `Prompt_Synthesis_Worker` | `RETRY` | provider=azure_gpt4o report_chars=87 |
| `2026-12-01T21:06:56.519526Z` | **ERROR** | `adk-retry-timeout-9215` | `Prompt_Synthesis_Worker` | `TIMEOUT` | category=timeout_no_response backoff_sleep_sec=1.6s | No response from Azure AI Foundry after t |
| `2026-12-01T21:06:55.533401Z` | **ERROR** | `adk-retry-timeout-9215` | `Prompt_Synthesis_Worker` | `TIMEOUT` | category=timeout_no_response backoff_sleep_sec=0.8s | No response from Azure AI Foundry after t |
| `2026-12-01T21:06:53.006566Z` | **ERROR** | `adk-a2c9d6d8` | `Audit_Security_Worker` | `TAMPER_ALERT` | record_id=4 tampered_detected=True cross_cloud_match_when_tampered=False restored_valid=True |
| `2026-12-01T21:06:45.364856Z` | **INFO** | `adk-a2c9d6d8` | `Clinical_Orchestrator_Agent` | `OK` | db_record_id=4 provider=azure_gpt4o glasgow=7 gcp_sync=synced |
| `2026-12-01T21:06:45.355050Z` | **INFO** | `adk-a2c9d6d8` | `Persistence_Coord` | `OK` | ID=4 gcp=synced |
| `2026-12-01T21:06:45.344882Z` | **INFO** | `adk-a2c9d6d8` | `Audit_Security_Worker` | `OK` | record_id=4 sha256=5a56404c93bf... gcp_sync=synced (southamerica-west1) |
| `2026-12-01T21:06:43.297852Z` | **INFO** | `adk-a2c9d6d8` | `LLM_Inference_Coord` | `OK` | provider=azure_gpt4o attempts=1 double_read=True |
| `2026-12-01T21:06:43.269164Z` | **INFO** | `adk-a2c9d6d8` | `Cross_Cloud_Clinical_Auditor` | `OK` | performed=True concordance=100% passed=True |
| `2026-12-01T21:06:39.344822Z` | **INFO** | `adk-a2c9d6d8` | `Prompt_Synthesis_Worker` | `OK` | provider=azure_gpt4o report_chars=6988 |
| `2026-12-01T21:06:17.559817Z` | **INFO** | `adk-a2c9d6d8` | `Clinical_RAG_Coord` | `OK` | KB1 + KB2 fusionados | triage=NIVEL 1 (ROJO) |
| `2026-12-01T21:06:17.548206Z` | **INFO** | `adk-a2c9d6d8` | `Guidelines_KB_Agent` | `OK` | chars=1072 |
| `2026-12-01T21:06:17.489307Z` | **INFO** | `adk-a2c9d6d8` | `Triage_Protocol_Agent` | `OK` | triage=NIVEL 1 (ROJO) plazo=<= 48 a 72 horas |
| `2026-12-01T21:06:12.455765Z` | **INFO** | `adk-a2c9d6d8` | `Vision_Coordinator` | `OK` | delta_area=16.8% delta_circ=0.004 asym2=0.017 hair_c1=3.98% |

---

## 6. Comprobación CLI de Infraestructura y NSG Desplegados (Criterio 6.4 Magíster)

- **Azure Resource Group:** `rg-dermaguard-multicloud` (`4` recursos reales desplegados)
- **Azure NSG desplegado:** `nsg-dermaguard-zerotrust` (`location=eastus2`, `provisioningState=Succeeded`)

| Regla NSG | Prioridad | Dirección | Acción | Protocolo | Origen | Puerto Destino |
|---|---:|---|---|---|---|---|
| `Allow-HTTPS-MultiCloud-Outbound` | 110 | Outbound | **Allow** | Tcp | `*` | `443` |
| `Allow-Clinic-HTTPS-Inbound` | 100 | Inbound | **Allow** | Tcp | `192.168.10.0/24` | `443` |
| `Deny-All-Internet-Inbound` | 200 | Inbound | **Deny** | * | `Internet` | `*` |

- **GCP Firestore Native (Santiago):** `projects/dermaguard-uai-2026/databases/(default)` | `locationId=southamerica-west1` | `type=FIRESTORE_NATIVE`
- **GCP GCS Forense WORM:** `dermaguard-uai-2026-dermaguard-forensic-worm` | `location=SOUTHAMERICA-WEST1` | `public_access_prevention=enforced` | `uniform_bucket_level_access=True`
- **GCP Cloud KMS CMEK:** `projects/dermaguard-uai-2026/locations/southamerica-west1/keyRings/dermaguard-clinical-keyring/cryptoKeys/dermaguard-forensic-cmek`
