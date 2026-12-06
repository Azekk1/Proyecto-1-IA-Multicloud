# Guía de Defensa del Examen (Proyecto 3 — IA MultiCloud TICS867)

> **Proyecto:** DermaGuard AI — Plataforma Clínica Híbrida & Multi-Cloud (Edge GPU On-Premise + Microsoft Azure + Google Cloud Santiago)  
> **Cobertura 1-a-1 de los 6 criterios del Examen Final**

---

## 1. Dificultad de la Implementación Alcanzada (No Trivial)
- **Framework Google ADK real (`google-adk 2.16.0`):** Jerarquía nativa de **3 niveles de profundidad y 10 agentes** en `backend/adk_agents.py` usando `SequentialAgent`, `ParallelAgent`, `BaseAgent`, `FunctionTool` (12 herramientas registradas) e `InMemorySessionService` con eventos estructurados (`GET /api/adk-topology`).
- **Visión Computacional Perimetral (Edge):** Pipeline OpenCV paralelo (`backend/vision.py`) con remoción de vello **DullRazor** (Black-Hat + Telea Inpainting), compensación de **reflejo especular / burbujas de gel**, detección de **viñeteo dermatoscópico**, segmentación relativa **CIE L\*a\*b\* $\Delta E_{76}$** y cálculo del **Individual Typology Angle ($\text{ITA}^\circ$)** para auditar equidad en fototipos **Fitzpatrick I–VI**.
- **Infraestructura como Código (IaC):** 2 stacks Terraform desacoplados (*blast-radius isolation*) en `infra/terraform/azure/` y `infra/terraform/gcp/`, más contenedores `Docker Compose` + NGINX y `requirements.txt` normalizado a UTF-8.
- **Interoperabilidad y Forense:** Exportación **HL7 FHIR R4 (`DiagnosticReport`)**, firma criptográfica integral **SHA-256** replicada en **GCP Firestore + GCS WORM con Cloud KMS CMEK** en Santiago (`southamerica-west1`) y demostración en vivo de detección de alteración (*Tamper Detection*).

## 2. Casos Borde Incluidos (Dialecto Chileno, Visión, Contradicción Clínica y Seguridad)
- **Español Chileno APS con Cláusulas Adversativas y Typos (`backend/clinical_nlp.py`):**
  - Segmenta cláusulas en pivotes adversativos chilenos (*"Antes no me picaba ni sangraba nada, **pero** ahora pika kaleta más que la cresta y manchó la polera"*): excluye las negaciones históricas y extrae los síntomas activos hacia la **Escala de 7 Puntos de Glasgow**.
  - Reconoce hipérboles benignas crónicas (*"igualito hace mil años, sin ni un brillo"*) evitando falsos positivos.
- **Contradicción Paciente vs. Morfometría (`detect_clinical_contradictions`):**
  - Detecta falsa tranquilidad ante **regresión tumoral espontánea** (*"se achicó solito, creo que se está sanando"* con $\Delta\text{Área} \le -20\%$) y subestimación de crecimiento acelerado en zonas no visibles (dorso).
- **Guardrail Anti-Injection + Anonimización de RUT Chileno Ley 20.584 (`backend/guardrails.py`):**
  - Neutraliza prompt injections clásicos, JSON spoofing (`{"triage": "verde"}`), tags de autoridad y leetspeak (`1gn0ra`) **sin permitir nunca degradar el triage determinista**.
  - Valida Módulo 11 y anonimiza automáticamente cualquier RUT chileno (`[RUT_ANONIMIZADO_LEY_20584]`) **en el nodo Edge antes de que salga un solo token a Azure o GCP**.
- **Probador Interactivo en Vivo:** Disponible en la UI (**Modo Examen Multi-Cloud → Multi-Cloud y Chaos Demo → Probador en Vivo de Casos Borde**) con 5 presets de 1 clic (`POST /api/edge-case-playground`).

## 3. Calidad del Sistema Evaluador de Modelos (Cumplimiento Estricto de Rúbrica)
- **Golden Set Estratificado de 320 Casos (`docs/golden_set_300.json`, 10 categorías, SHA-256 verificado):**
  - Etiquetado contra estándar clínico/histológico (sin evaluación tautológica), incorporando **simuladores benignos atípicos** (queratosis seborreica pigmentada, hemangioma trombosado, nevo de Spitz/Reed) y **zona gris inter-operador ROI**.
- **3 Corridas Independientes (`320 × 3 = 960` evaluaciones — `scripts/evaluar_golden_set_300.py`):**
  - **Corrida 1:** `86.88%` | **Corrida 2:** `85.94%` | **Corrida 3:** `87.19%` (**Media `86.67% ± 0.65%`**).
  - **Cumple las 2 reglas explícitas del profesor:** Accuracy estrictamente **`< 95%`** y **3 porcentajes de accuracy distintos** en 3 corridas.
  - **Métricas de rigor clínico:** **Quadratic Weighted Cohen's Kappa ($\kappa_w \approx 0.85$)**, **Macro-F1 ($\approx 0.78$)**, **Sensibilidad Nivel 1 Rojo ($\approx 94.6\%$)**, **Bloqueo Prompt Injection (`100%`)**, **Anonimización RUT (`100%`)** y explicación clínica de por qué la mayor parte de los errores son **sobre-triaje conservador** sobre simuladores benignos.
- **Evaluador Cross-Cloud LLM-as-a-Judge (`scripts/evaluar_multicloud.py`):** GCP Gemini evalúa a Azure GPT-5.5 (`5.0/5`) y Azure evalúa a GCP Gemini (`4.55/5`) eliminando *self-preference bias*.

## 4. Justificación Multi-Cloud + Nube Híbrida On-Premise GPU
1. **Nodo On-Premise Edge (Clínica / RX 9070 XT 16GB VRAM):**
   - **Privacidad Ley 20.584:** 0 fotografías biométricas salen de la clínica (OpenCV + RUT scrubbing en sitio).
   - **FinOps Híbrido (`routing_mode="finops_hybrid"`):** El ~65% de consultas benignas **Nivel 4 Verde** se resuelven en la GPU local (LM Studio `:1234` u Ollama `:11434`) a **\$0.00 USD** en tokens cloud.
2. **Microsoft Azure (`eastus2`):** Síntesis clínica primaria stateless (`gpt-5.5`, máxima fidelidad RAG `5.0/5`) + **Azure AI Search** híbrido (HNSW + BM25) sobre guías MINSAL y protocolos.
3. **Google Cloud Platform (`southamerica-west1`, Santiago de Chile):**
   - **Consenso Oncológico (Doble Lectura N1 Rojo):** Vertex AI Gemini audita de forma independiente los casos críticos de Azure, eliminando sesgo de modelo único (*single-model bias*).
   - **Failover Activo + Soberanía en Chile:** Si cae Azure, Vertex AI toma el tráfico sin downtime; y los sellos `SHA-256` (Firestore) + `HL7 FHIR R4` (GCS WORM + Cloud KMS) residen físicamente en Santiago.

## 5. Aplicabilidad y Escalabilidad en el Mundo Real
- **Escalamiento lineal de 1 a 500 CESFAM:** La carga más pesada (visión OpenCV + casos benignos Nivel 4) corre distribuida en cada clínica a costo \$0 cloud; la capa cloud es 100% *stateless* y serverless/gestionada.
- **Costo proyectado:** `< \$0.007 USD` por consulta cloud (y `\$0.00005 USD` en consultas Nivel 4 resueltas en GPU On-Premise bajo modo FinOps Híbrido).
- **Continuidad rural (WAN Off):** Degradación en 4 anillos (`Azure -> GCP -> GPU Local -> Reporte Matemático Determinista`).

## 6. Producto Funcional — Guía Rápida de 2 Minutos para Activar tus Créditos y GPU
Tu entorno local ya está listo (`backend/.venv` en Python 3.12.10 + `frontend/` compilado + `backend/.env` creado):

1. **Activar tu GPU On-Premise (RX 9070 XT 16GB VRAM):**
   - Abre **LM Studio** (o **Ollama**), carga un modelo como `qwen2.5-14b-instruct` o `gemma-3-12b-it` y activa el servidor local (`http://127.0.0.1:1234` o `:11434`). El backend lo detectará automáticamente en `/api/cloud-status`.
2. **Pegar tus credenciales en `backend/.env` (archivo ignorado por Git):**
   - **Azure (\$100 USD):** Completa `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_DEPLOYMENT` (y opcionalmente `AZURE_SEARCH_ENDPOINT` + `AZURE_SEARCH_API_KEY`).
   - **GCP (\$50 USD):** Para demo inmediata pega `GEMINI_API_KEY` (Google AI Studio) o configura `GCP_PROJECT_ID` + `GOOGLE_APPLICATION_CREDENTIALS` para Vertex AI + Firestore/WORM en Santiago.
3. **Levantar la aplicación en 1 clic:**
   - Ejecuta `.\iniciar_proyecto.bat` (o levanta backend en `:8000` y frontend en `:5173`).
   - En la barra superior haz clic en **`Modo Examen Multi-Cloud`** (o `Ctrl + Shift + D`) para mostrar: **Estado 4 Capas + Enrutamiento FinOps Híbrido + Probador de Casos Borde + Chaos Mode + Golden Set 320×3 (< 95%)**.
