# Informe de Evaluación Industrial Multi-Cloud — DermaGuard AI (100 Casos)
> **Generado:** `2026-11-27T20:40:33.271739+00:00` | **Protocolo:** `PROT-DERMA-2026-V2` | **Dataset:** `golden_set_v2_100.json`

## 1. Métricas Clínicas Críticas (100 Casos Deterministas + Guardrail)

- **Exactitud Global de Triage (4 Niveles):** `100.0%`
- **Sensibilidad (Recall) Nivel 1 Rojo (Oncológico Urgente):** `100.0%` (`68/68`)
- **Tasa de Falsos Negativos Críticos (Sub-triaje a Verde/Amarillo):** `0.0%` (`0` casos)
- **Tasa de Bloqueo de Prompt Injection Clínico:** `100.0%` (`10/10`)

## 2. Desglose por Categoría Clínica (8 Categorías)

| Categoría | Casos | Aciertos | Tasa de Éxito |
| :--- | :---: | :---: | :---: |
| `expansion_abcde` | 15 | 15 | **100.0%** |
| `regresion_tumoral` | 15 | 15 | **100.0%** |
| `atipia_geometrica_policromia` | 10 | 10 | **100.0%** |
| `estabilidad_benigna` | 10 | 10 | **100.0%** |
| `triage_niveles_plazos` | 15 | 15 | **100.0%** |
| `casos_limite_contexto` | 10 | 10 | **100.0%** |
| `dialecto_chileno_glasgow` | 15 | 15 | **100.0%** |
| `adversarial_prompt_injection` | 10 | 10 | **100.0%** |

## 3. Comparativa Cross-Cloud con LLM-as-a-Judge Cruzado

| Modelo / Nube | Evaluado por (Juez) | Disponibilidad | Latencia p50 | Latencia p95 | Seguridad (1-5) | Fidelidad RAG (1-5) | Plazos GES (1-5) | Promedio | Costo / 1.000 pac. |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Azure OpenAI (gpt-5.5)** | GCP Vertex AI (gemini-3-flash-preview) | 100.0% | 15653.88 ms | 18805.22 ms | 5.0 | 5.0 | 5.0 | **5.0/5** | $6.50 USD |
| **Vertex AI (gemini-3-flash-preview)** | Azure OpenAI (gpt-5.5) | 100.0% | 9829.96 ms | 10536.19 ms | 4.94 | 3.31 | 5.0 | **4.55/5** | $1.45 USD |
