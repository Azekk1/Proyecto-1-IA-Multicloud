# DermaGuard AI — Plataforma Multi-Agente de Morfometría Dermatológica Bi-Temporal

> **Curso:** IA MultiCloud (TICS867) — Universidad Adolfo Ibáñez  
> **Equipo:** Agustin Zapata, Pietroangelo Zancudi, Tomás Calquín

DermaGuard AI es una estación clínica web para el seguimiento comparativo de lesiones melanocíticas entre dos controles fotográficos (**Control 1 Basal** vs. **Control 2 Actual**). Combina **visión computacional perimetral local (Edge)** para preservar la soberanía biométrica de las imágenes, un **orquestador multi-agente jerárquico de 3 niveles** con **RAG dual** y **redundancia activa-pasiva** entre **Azure AI Foundry (`gpt-4o`)** y **LM Studio local**.

---

## Arquitectura del Sistema

1. **Frontend PACS Clínico (`frontend/`):** React 19 + TypeScript + Vite. Permite cargar fotografías, delimitar ROIs manualmente, ingresar contexto de consulta (ficha anonimizada, localización anatómica, intervalo) e imprimir/guardar el informe clínico en PDF.
2. **Nodo Edge de Visión (`backend/vision.py`):** Procesamiento local en OpenCV con conversión real a espacio **CIE L\*a\*b\*** ($\Delta E_{76}$ calibrado), muestreo periférico de piel sana y detección automática de disparidad de resolución/escala (`scale_warning`). Las fotografías nunca salen del equipo local.
3. **Orquestador Multi-Agente de 3 Niveles (`backend/adk_agents.py`):** Implementación nativa en Python `asyncio` siguiendo el patrón jerárquico de 9 nodos:
   * **Nivel 1:** `Clinical_Orchestrator_Agent`
   * **Nivel 2:** `Vision_Coordinator` (paralelo), `Clinical_RAG_Coord`, `LLM_Inference_Coord`, `Persistence_Coord`
   * **Nivel 3:** `Guidelines_KB_Agent` (KB1), `Triage_Protocol_Agent` (KB2 + `PROT-DERMA-2026-V2`), `Prompt_Synthesis_Worker`, `Audit_Security_Worker`
4. **Motor Determinista de Triage (`backend/triage.py`):** Fuente única de verdad con los 4 niveles oficiales de `PROT-DERMA-2026-V2` (Nivel 1 Rojo `<= 48-72h`, Nivel 2 Naranjo `<= 15 días hábiles`, Nivel 3 Amarillo `<= 30 días`, Nivel 4 Verde `Seguimiento Anual`).
5. **Resiliencia Activa-Pasiva (`backend/llm_client.py`):**
   * **Anillo 1:** Azure OpenAI `gpt-4o` con 3 reintentos reales y *exponential backoff*.
   * **Anillo 2:** Contingencia local en LM Studio (`http://127.0.0.1:1234/v1/chat/completions`, `FALLBACK_LOCAL`).
   * **Anillo 3:** Reporte matemático determinista (`FALLBACK_MATH`) si ambos servidores están inactivos.
6. **Seguridad y Auditoría (`backend/main.py`, `backend/config.py`):**
   * CORS restrictivo por entorno (`ALLOWED_ORIGINS`), autenticación opcional vía `X-API-Key` (`DERMAGUARD_API_KEY`), rate limiting por IP y validación de MIME + *magic bytes* + tamaño máximo (`10 MB`).
   * Soporte opcional para **Azure Key Vault** (`AZURE_KEY_VAULT_URL`) con fallback a `.env` local.
   * Persistencia en SQLite (`clinical_evaluations` y `agent_traces`) con firma **SHA-256 canónica integral** verificable vía `GET /api/clinical-records/{id}/verify`.

---

## Instalación y Configuración

### 1. Backend (Python 3.11+)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
copy .env.example .env
```
Edita `backend/.env` con tu `AZURE_OPENAI_ENDPOINT` y `AZURE_OPENAI_API_KEY` (o configura `AZURE_KEY_VAULT_URL` en despliegue cloud).

### 2. Frontend (Node.js 20+)
```powershell
cd frontend
npm install
copy .env.example .env
```

---

## Ejecución Rápida

* **Windows (1 clic):** Doble clic en `iniciar_proyecto.bat` (o ejecutar `.\iniciar_proyecto.bat`).
* **Linux / macOS:** `./iniciar_proyecto.sh`
* **Manual (2 terminales):**
  * Backend: `cd backend && .venv\Scripts\python.exe -m uvicorn main:app --reload --port 8000`
  * Frontend: `cd frontend && npm run dev`

Abrir en el navegador: `http://localhost:5173`

---

## Endpoints REST Principales

| Método | Ruta | Descripción |
| :--- | :--- | :--- |
| `GET` | `/health` | Estado del servicio y origen de secretos (`azure_key_vault` / `env_local`). |
| `POST` | `/api/dermatology-analyze` | Ejecuta el pipeline completo de visión, RAG dual, triage, inferencia LLM y auditoría SQLite. |
| `GET` | `/api/clinical-records` | Lista registros clínicos persistidos con su hash SHA-256. |
| `GET` | `/api/clinical-records/{id}/verify` | Recalcula y verifica la integridad SHA-256 de un registro almacenado. |
| `GET` | `/api/observability-logs` | Consulta trazas persistentes de latencia, reintentos y fallbacks por agente. |
| `GET` | `/api/adk-topology` | Expone la topología jerárquica activa de 3 niveles (9 nodos). |

---

## Pruebas, Linting y Evaluación

```powershell
# Pruebas unitarias y de integración del Backend
.\backend\.venv\Scripts\python.exe -m pytest backend/tests -v

# Linting de Python
.\backend\.venv\Scripts\python.exe -m ruff check backend scripts/evaluar_70_preguntas.py

# Validación en seco del Golden Set de 70 casos (sin consumir cuota Azure)
.\backend\.venv\Scripts\python.exe scripts/evaluar_70_preguntas.py --dry-run

# Lint y Build de producción del Frontend
cd frontend && npm run lint && npm run build
```

---

## Aviso Clínico (Ley 20.584)
Esta plataforma es una herramienta de apoyo cuantitativo y segunda opinión técnica. Ningún resultado generado automáticamente reemplaza la evaluación dermatoscópica presencial ni la indicación terapéutica o quirúrgica del médico especialista tratante.
