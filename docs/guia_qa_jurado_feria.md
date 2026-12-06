# Hoja de Defensa Q&A (1 Página) — Feria Examen IA MultiCloud (TICS867)

> **Proyecto:** DermaGuard AI (Plan C Multi-Cloud) | **Equipo:** Agustín Zapata, Pietroangelo Zancudi, Tomás Calquín  
> **Jurado:** Ingenieros externos de AWS, Microsoft, Accenture y Cencosud | **Fecha:** Viernes 11 Dic 2026

---

## Coreografía de 90 Segundos en el Stand (Demo Imparable)
1. **0:00–0:25 · Vista Clínica (`http://localhost:5173`):** *"Así lo ve un dermatólogo en un CESFAM: cero jerga cloud. Cargamos un caso real, corre el stepper de 4 pasos y emite un informe MINSAL listo para imprimir con firma médica y exportación HL7 FHIR."*
2. **0:25–0:55 · Presionar `Ctrl + Shift + D` (Modo Técnico):** *"Ahora mostramos la ingeniería: 10 agentes en 3 niveles, 28 recursos Terraform, waterfall en vivo (`OpenCV Edge ~170ms` → `Azure AI Search KB1+KB2` → `Azure GPT-5.5` → `GCP Gemini Doble Lectura = 100%` → `GCP Santiago WORM KMS`)."*
3. **0:55–1:30 · Dos Golpes de Gracia en Vivo:**
   - **Chaos Mode:** Seleccionar `Caída Azure → GCP` → failover automático sin downtime a **GCP Vertex AI Gemini 3 Flash**.
   - **Tamper Detection:** En Pestaña 2, pulsar **`Simular Alteración`** → **`Verificar SHA-256`** muestra **ALERTA FORENSE ROJA** contra **GCP Firestore Santiago** → **`Restaurar`** devuelve integridad verde.

---

## Las 10 Preguntas Difíciles del Jurado y Respuestas Directas

| # | Pregunta del Juez | Respuesta Corta y Respaldada en Datos Reales |
| :---: | :--- | :--- |
| **1** | **¿Por qué Multi-Cloud y no solo Azure o solo GCP?** *(Obligatoria)* | **Tres razones medibles:** (1) En nuestro evaluador de 100 casos, **Azure `gpt-5.5`** logró **5.0/5.0** en seguridad y fidelidad RAG + Azure AI Search nativo; (2) **GCP `gemini-3-flash-preview`** es **37% más rápido** (`9.8s` vs `15.7s`) y **4.5× más barato** para failover activo y **elimina el *single-model bias*** auditando casos Nivel 1 Rojo; (3) **GCP `southamerica-west1` (Santiago)** aporta residencia física en Chile con **Cloud KMS CMEK + GCS WORM**. |
| **2** | **¿Por qué no incluyeron AWS?** *(Si pregunta juez de AWS)* | Decisión deliberada de arquitectura y latencia: priorizamos **GCP `southamerica-west1` (Santiago)** por región física dentro de Chile (AWS aún no tiene región completa en Santiago para toda la suite Bedrock/WORM con misma latencia local) y **Microsoft Azure** por su ecosistema clínico **AI Foundry (`gpt-5.5`) + AI Search Free Tier**. Además, nuestra capa LLM es agnóstica tras una interfaz limpia (`llm_client.py`): sumar **AWS Bedrock (Claude)** como Anillo 2B tomaría menos de 40 líneas. |
| **3** | **¿Cuánto cuesta operar esto para 1.000 y 100.000 pacientes/mes?** | **\$0 en visión** (corre 100% en Edge local) y **\$0 en búsqueda piloto** (Azure AI Search Free Tier). Costo variable por **1.000 pacientes**: **\$6.50 USD** en Azure `gpt-5.5` + **\$0.35 USD** en Doble Lectura GCP (solo ~20–25% son Nivel 1 Rojo) + **< \$0.05 USD** en Firestore/WORM ≈ **\$6.90 USD / 1.000 consultas** (*< 7 pesos chilenos por paciente*). Para **100.000 pacientes/mes**: ~\$690 USD en tokens + 1 nodo AI Search Basic (\$75 USD) ≈ **\$765 USD/mes** total. |
| **4** | **¿Cómo escalan de 1 clínica a una red de 500 CESFAM?** | **Escalamiento horizontal natural:** la visión OpenCV corre en cada nodo Edge/CESFAM (carga distribuida a costo \$0 en nube). En la nube todo es **stateless y gestionado** (`GlobalStandard` 1.000 KTPM en Azure, Vertex AI autoscaling, Firestore serverless y GCS). Actualizar una guía MINSAL en Azure AI Search actualiza los 500 CESFAM simultáneamente. Empaquetado en **Docker Compose** y desplegable con **Terraform**. |
| **5** | **¿Cómo cumplen exactamente con la Ley 20.584 (Chile)?** | Aplicamos **Zero Biometric Leakage + minimización de datos**: (1) Ninguna fotografía dermatoscópica sale del recinto clínico (OpenCV local); (2) los registros usan códigos pseudonimizados (sin RUT ni nombre del paciente); (3) Azure es 100% **stateless** (no almacena fichas); (4) la custodia forense inmutable (`HL7 FHIR R4` + `SHA-256`) reside físicamente en **Santiago de Chile (`southamerica-west1`)** cifrada con llave **Cloud KMS CMEK** (rotación 90 días). |
| **6** | **¿Qué pasa si se cae internet en una posta rural o cae una nube?** | **Resiliencia de 4 anillos probada en Chaos Mode:** Anillo 1 Azure `gpt-5.5` (3 reintentos) → Anillo 2 **GCP Vertex AI Gemini 3 Flash** (failover activo) → Anillo 3 **LM Studio local** en la clínica → Anillo 4 **Reporte Matemático Determinista**. Además el RAG cae automáticamente de Azure AI Search al **espejo local ChromaDB**. El médico **nunca recibe un error 500**. |
| **7** | **¿Cómo evitan alucinaciones, prompt injection y sesgo en piel oscura?** | (1) **Triage 100% determinista (`triage.py`)**: el LLM nunca decide la urgencia — logra **100% Recall Nivel 1 Rojo (68/68)** y **0% falsos negativos críticos**; (2) **Guardrail determinista** previo al LLM (**100% bloqueo**, 10/10 ataques); (3) **Equidad Fitzpatrick I–VI**: segmentación relativa en **CIE L\*a\*b\* $\Delta E_{76}$** respecto al anillo de piel sana del propio paciente + **DullRazor** para vello. |
| **8** | **¿Cómo validan que su evaluación de modelos no tiene sesgo?** | Combinamos dos capas: (1) **Golden Set de 320 casos × 3 corridas independientes** con simuladores benignos atípicos y ruido inter-operador ROI (`86.88% / 85.94% / 87.19%`, media `86.67% < 95%`, Kappa ponderado `κ_w = 0.85`, explicando sobre-triaje conservador en lugar de un 100% artificial); y (2) **LLM-as-a-Judge cruzado (cero *self-preference bias*)**: GCP Gemini evalúa a Azure GPT-5.5 (`5.0/5`) y Azure evalúa a GCP Gemini (`4.55/5`). |
| **9** | **¿Por qué 2 stacks Terraform separados y cómo protegen secretos/red?** | **Blast-radius isolation:** `infra/terraform/azure/` (8 recursos) e `infra/terraform/gcp/` (20 recursos) tienen estados independientes para que una caída o renovación de token en una nube jamás bloquee la otra. Secretos excluidos de Git (0 fugas verificadas), **Service Account de mínimo privilegio** en GCP, **NSG Zero-Trust** en Azure y soporte **Azure Key Vault / GCP Secret Manager**. |
| **10** | **¿Qué faltaría para pasar a producción hospitalaria real?** | **3 pasos acotados sobre nuestra misma base:** (1) Conectar los servicios PaaS vía **Private Endpoints + Cloud VPN / ExpressRoute** sobre la topología VNet/VPC (`10.10.0.0/16` y `10.20.0.0/16`); (2) Integrar SSO institucional (OIDC/SAML) y bus **HL7 FHIR** directo al HIS del hospital (el recurso `DiagnosticReport` ya se exporta hoy); (3) Validación clínica retrospectiva con dermatólogos y certificación SaMD ante el ISP/MINSAL. |

---

## Cifras Clave para Recordar de Memoria
- **Golden Set Examen (320 casos × 3 corridas):** `86.88%` / `85.94%` / `87.19%` (media `86.67% < 95%`, 3 corridas distintas) · **Kappa $\kappa_w = 0.85$** · **100%** Bloqueo Prompt Injection · **100%** Anonimización RUT Ley 20.584.
- **Azure `gpt-5.5`:** `5.0 / 5.0` (juez GCP) · `15.7s` p50 · `$6.50 / 1.000 pac.`
- **GCP `gemini-3-flash-preview`:** `4.55 / 5.0` (juez Azure) · `9.8s` p50 · `$1.45 / 1.000 pac.`
- **FinOps Híbrido On-Premise GPU:** Casos Nivel 4 Verde (~65% APS) resueltos en GPU local (`LM Studio / Ollama`) a **\$0.00 en tokens cloud**.
- **Infraestructura viva:** **Google ADK `2.16.0`** (10 agentes en 3 niveles, 12 `FunctionTool`) · **28 recursos Terraform** (`8` Azure + `20` GCP Santiago) · **515 chunks KB1 + 9 protocolos KB2** sincronizados · **48/48 tests automatizados**.
