# Arquitectura Multi-Cloud Plan C — DermaGuard AI

> **Guía de estudio y defensa técnica (TICS867 IA MultiCloud — UAI)**  
> Diagrama vectorial listo para Póster A0 / Pitch: [`docs/arquitectura_multicloud_plan_c.svg`](./arquitectura_multicloud_plan_c.svg)

---

## 1. Visión General (El "Por Qué" en 30 segundos)

DermaGuard AI separa responsabilidades en **3 zonas físicas y lógicas** para resolver simultáneamente **privacidad biométrica (Ley 20.584)**, **calidad clínica oncológica**, **alta disponibilidad (0% downtime)** y **residencia legal de datos en Chile**:

1. **Zona 1 — Edge Local (Clínica / CESFAM):** Procesa el **100% de las fotografías** con OpenCV (`DullRazor + CIE LAB ΔE76 + ABCDE`), ejecuta el **Guardrail Anti-Prompt Injection**, normaliza el **dialecto chileno APS → Escala de Glasgow** y calcula el **Triage Determinista (`PROT-DERMA-2026-V2`)**. **Ninguna foto del paciente sale jamás a internet.**
2. **Zona 2 — Microsoft Azure (`eastus2` + `southcentralus`, Terraform):** Capa cognitiva **stateless** (Zero Data Retention). Aloja **Azure AI Foundry (`gpt-5.5` + `text-embedding-3-small`)** y **Azure AI Search (Free Tier = \$0/mes)** con las 2 Knowledge Bases oficiales (`kb-criterios-clinicos` con 515 documentos y `kb-protocolos-triage` con 9 registros).
3. **Zona 3 — Google Cloud Platform (`southamerica-west1` Santiago de Chile + `global`, Terraform):** Cumple tres funciones que una sola nube no resuelve bien por sí sola:
   - **Failover Activo Multi-Cloud (Anillo 2):** Si Azure cae, **Vertex AI (`gemini-3-flash-preview`)** responde en 9.8s sin corte de servicio.
   - **Doble Lectura Independiente Cross-Cloud (solo Nivel 1 Rojo):** Cuando hay sospecha oncológica crítica, GCP Gemini audita el informe de Azure GPT-5.5 contra OpenCV y KB1+KB2, eliminando *single-model bias*.
   - **Custodia Forense en Chile (`southamerica-west1`):** **Cloud Firestore** guarda los sellos criptográficos `SHA-256` y **GCS WORM** archiva el reporte estándar **HL7 FHIR R4** cifrado con **Cloud KMS CMEK (rotación 90d)**, además de un espejo documental de las guías MINSAL (`dermaguard-uai-2026-clinical-kb-mirror`).

---

## 2. Diagrama de Arquitectura del Sistema

```mermaid
flowchart TB
    subgraph EDGE["ZONA 1 · Edge Local (Clínica / CESFAM — Ley 20.584: 0 fotos a internet)"]
        direction LR
        UI["Estación React PACS<br/>4 Pestañas + Chaos Mode"]
        GUARD["Guardrail Anti-Injection<br/>+ NLP Dialecto Chileno (Glasgow)"]
        CV["OpenCV Edge Paralelo<br/>DullRazor + CIE LAB + ABCDE"]
        TRI["Motor Triage Determinista<br/>PROT-DERMA-2026-V2 (N1-N4)"]
        EDGE_STORE["ChromaDB Espejo Offline<br/>+ SQLite SHA-256"]
        OFFLINE["Contingencia WAN Off<br/>Anillo 3: LM Studio<br/>Anillo 4: Math Determinista"]

        UI --> GUARD --> CV --> TRI --> EDGE_STORE
        TRI -.-> OFFLINE
    end

    GATE(["Barrera Privacidad: Solo JSON anonimizado + SHA-256 + HL7 FHIR R4 (HTTPS TLS 1.2+)"])

    subgraph AZURE["ZONA 2 · Microsoft Azure (Terraform: 8 recursos — Stateless)"]
        direction TB
        AZ_SEARCH["Azure AI Search Free ($0/mes)<br/>KB1: kb-criterios-clinicos (515 docs)<br/>KB2: kb-protocolos-triage (9 docs)"]
        AZ_LLM["Azure AI Foundry (eastus2)<br/>gpt-5.5 (Anillo 1 · 5.0/5)<br/>text-embedding-3-small (1536-dim)"]
        AZ_BLOB["Azure Blob Storage + NSG Zero-Trust<br/>Corpus PDFs/MD oficiales"]
        AZ_BLOB -.-> AZ_SEARCH
        AZ_SEARCH --> AZ_LLM
    end

    subgraph GCP["ZONA 3 · Google Cloud Santiago (Terraform: 20 recursos — Soberanía y Auditoría)"]
        direction TB
        GCP_LLM["Vertex AI (global)<br/>gemini-3-flash-preview (4.55/5)<br/>Anillo 2 Failover + Auditor N1 Rojo"]
        GCP_FORENSIC["Custodia Forense Santiago (CL)<br/>Cloud Firestore (SHA-256)<br/>GCS WORM (HL7 FHIR R4) + Cloud KMS"]
        GCP_KB["GCS Clinical KB Mirror (Santiago)<br/>+ Secret Manager + IAM Mín. Privilegio"]
    end

    EDGE --> GATE
    GATE -->|"RAG Híbrido + Síntesis Primaria"| AZURE
    GATE -->|"Sello SHA-256 + FHIR + Failover"| GCP
    AZ_LLM -->|"Doble Lectura SOLO Nivel 1 Rojo"| GCP_LLM
    AZ_SEARCH -.->|"Si falla red → fallback"| EDGE_STORE
```

---

## 3. Flujo Paso a Paso de una Consulta Clínica (Nivel 1 Rojo)

```mermaid
sequenceDiagram
    autonumber
    actor Medico as Médico / Estación React
    participant Edge as Edge Local (FastAPI + OpenCV + NLP + Triage)
    participant AzSearch as Azure AI Search (KB1 + KB2)
    participant AzGPT as Azure AI Foundry (GPT-5.5)
    participant GcpGem as GCP Vertex AI (Gemini 3 Flash)
    participant GcpCL as GCP Santiago (Firestore + GCS WORM KMS)

    Medico->>Edge: Sube fotos T0 y T1 + anamnesis chilena ("me pica caleta y sangró")
    Edge->>Edge: Guardrail sanitiza + NLP suma Glasgow + OpenCV DullRazor/CIE LAB (~168 ms)
    Note over Edge: Las fotografías mueren aquí. Solo salen métricas numéricas.
    Edge->>Edge: Triage Determinista fija NIVEL 1 ROJO (<= 48-72h)
    Edge->>AzSearch: Consulta híbrida (BM25 + vector 1536-dim) a KB1 y KB2
    AzSearch-->>Edge: Fragmentos MINSAL + Consenso Melanoma + Ficha N1 Rojo
    Edge->>AzGPT: Envía métricas anonimizadas + evidencia KB1/KB2 (Anillo 1)
    AzGPT-->>Edge: Informe dermatoscópico completo (5.0/5)
    Edge->>GcpGem: Doble Lectura Independiente (solo Nivel 1 Rojo) con OpenCV + KB1/KB2
    GcpGem-->>Edge: JSON auditoría: concordance_score=100%, audit_passed=True
    Edge->>Edge: Guarda SQLite + calcula SHA-256 integral + construye HL7 FHIR R4
    Edge->>GcpCL: Replica SHA-256 en Firestore + FHIR en GCS WORM cifrado con KMS
    GcpCL-->>Edge: Confirmado en southamerica-west1 (Santiago)
    Edge-->>Medico: Muestra informe, triage, doble lectura y sello verificable
```

---

## 4. Resiliencia de 4 Anillos (Chaos Engineering Demo)

```mermaid
flowchart LR
    REQ["Solicitud Clínica<br/>(Métricas + KB1/KB2)"] --> R1["Anillo 1 · Azure Foundry<br/>gpt-5.5 (3 reintentos + backoff)"]
    R1 -->|"Fallo o Chaos=azure"| R2["Anillo 2 · GCP Vertex AI<br/>gemini-3-flash-preview (Failover Activo)"]
    R2 -->|"Fallo o Chaos=azure_gcp"| R3["Anillo 3 · Edge Local<br/>LM Studio (:1234)"]
    R3 -->|"WAN Off / Chaos=all_cloud"| R4["Anillo 4 · Determinista<br/>Reporte Matemático PROT-DERMA-2026-V2"]
```

---

## 5. Jerarquía Multi-Agente (3 Niveles — 10 Agentes)

| Nivel | Agente | Responsabilidad Exacta |
| :---: | :--- | :--- |
| **Nivel 1** | `Clinical_Orchestrator_Agent` | Orquestador raíz: ejecuta Guardrail, NLP Chileno y coordina los 4 dominios de Nivel 2. |
| **Nivel 2** | `Vision_Coordinator` | Procesa Control 1 y Control 2 en paralelo en el nodo Edge local. |
| **Nivel 2** | `Clinical_RAG_Coord` | Construye queries dinámicas sin contaminación semántica (expansión vs. regresión) y fusiona KB1+KB2. |
| **Nivel 2** | `LLM_Inference_Coord` | Supervisa los 4 anillos de inferencia y dispara la Doble Lectura condicional. |
| **Nivel 2** | `Persistence_Coord` | Coordina escritura atómica SQLite + exportación FHIR + replicación forense GCP Santiago. |
| **Nivel 3** | `Guidelines_KB_Agent` | Consulta **KB1** (`kb-criterios-clinicos`: Azure AI Search → ChromaDB Edge). |
| **Nivel 3** | `Triage_Protocol_Agent` | Ejecuta el motor determinista `PROT-DERMA-2026-V2` y consulta **KB2** (`kb-protocolos-triage`). |
| **Nivel 3** | `Prompt_Synthesis_Worker` | Ejecuta Azure `gpt-5.5` (3 retries) → GCP `gemini-3-flash-preview` → LM Studio → Math. |
| **Nivel 3** | `Cross_Cloud_Clinical_Auditor` | Doble lectura independiente en GCP Gemini **exclusivamente en Nivel 1 Rojo**. |
| **Nivel 3** | `Audit_Security_Worker` | Valida Pydantic, calcula `SHA-256`, genera `HL7 FHIR R4` y sincroniza con GCP Santiago. |

---

## 6. Inventario Terraform IaC y Defensa para el Jurado

| Pregunta típica del jurado (AWS / Microsoft / Accenture / Cencosud) | Respuesta directa respaldada en evidencia real |
| :--- | :--- |
| **¿Por qué Multi-Cloud y no solo Azure o solo GCP?** | Porque combinamos **3 ventajas medibles**: (1) **Azure `gpt-5.5`** logró **5.0/5.0** en nuestro benchmark cruzado + RAG híbrido nativo en Azure AI Search; (2) **GCP `gemini-3-flash-preview`** es **37% más rápido** y **4.5× más barato** como failover activo y elimina el *single-model bias* auditando casos Nivel 1 Rojo; (3) **GCP `southamerica-west1` (Santiago)** nos da residencia física de datos en Chile con KMS + WORM. |
| **¿Por qué OpenCV corre en Edge y no en Cloud Run?** | Por **Zero Biometric Leakage (Ley 20.584)**: una foto de piel con tatuajes/lunares es dato sensible; procesarla en Edge tarda solo **168 ms**, cuesta **\$0** en nube y evita transferir imágenes biométricas fuera de la clínica. |
| **¿Por qué separaron Terraform en 2 stacks (`azure/` y `gcp/`)?** | **Blast-radius isolation**: si expira una credencial o política de cuota en Azure, podemos auditar o actualizar la infraestructura de GCP Santiago sin quedar bloqueados por el estado de la otra nube. |
| **¿Qué pasa si se cae internet en una posta rural?** | El sistema degrada con gracia hasta el **Anillo 3/4**: OpenCV, el Triage Determinista (`100% Recall Rojo`), ChromaDB Edge y SQLite siguen operando localmente sin devolver errores al médico. |
