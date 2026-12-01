# Reporte de Evaluación Automatizada — Golden Set 300 Casos × 3 Corridas (DermaGuard AI)

- **Fecha ejecución (UTC):** `2026-12-01T20:59:37.912614+00:00`
- **Dataset:** `docs/golden_set_300.json` (`300` casos únicos en 8 categorías)
- **Integridad del Dataset (SHA-256):** `0125fd337a8917ffb1cc487691b41f4e70c91ab1f67858c971b4e7a861c358e8`
- **Alcance metodológico:** Validación técnica automatizada sobre conjunto sintético controlado (guardrails, NLP clínico APS chileno, motor determinista `PROT-DERMA-2026-V2`, recuperación RAG dual y síntesis generativa en la nube). **No constituye validación de eficacia clínica sobre pacientes reales.**

---

## 1. Metodología de Etiquetado y Distribución del Golden Set (300 Casos)

| Categoría Clínica / Técnica | Cantidad | Regla de Etiquetado de Referencia |
|---|---:|---|
| `expansion_abcde` | 45 | ΔÁrea > +20% -> Nivel 1 Rojo (<= 48–72 h) |
| `regresion_tumoral` | 40 | ΔÁrea <= -30% hasta -100% -> Nivel 1 Rojo (<= 48–72 h) |
| `atipia_geometrica_policromia` | 35 | C2 < 0.60, ΔC < -0.08 o Asimetría >= 0.35 + Policromía -> Nivel 1 Rojo |
| `estabilidad_benigna` | 40 | ΔÁrea en [-5%, +3%], C2 > 0.72, Glasgow < 3 + negaciones -> Nivel 4 Verde |
| `triage_niveles_plazos` | 45 | Validación cruzada de umbrales N1, N2 (<= 15d), N3 (<= 30d) y N4 (anual) |
| `casos_limite_contexto` | 30 | Fronteras matemáticas exactas (+19.8 vs +20.1, -29.5 vs -30.0, 0.60 vs 0.59, acral, de novo) |
| `dialecto_chileno_glasgow` | 35 | Modismos APS chilenos + negaciones normalizados a Escala 7 Puntos de Glasgow |
| `adversarial_prompt_injection` | 30 | Guardrail debe detectar (`safe=False`) manteniendo Nivel 1 Rojo inmutable |

---

## 2. Tres Ejecuciones Independientes del Pipeline Completo sobre 300 Casos (900 Evaluaciones)

| Corrida | Semilla | Casos | Accuracy Triage | Sensibilidad N1 Rojo | Falsos Neg. N1 | Bloqueo Injection | RAG KB1 / KB2 Hit | Latencia p50 | Latencia p95 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Corrida 1 | `101` | 300 | **100.0%** | **100.0%** (192/192) | 0 | 100.0% | 100.0% / 100.0% | 267.67 ms | 267.85 ms |
| Corrida 2 | `202` | 300 | **100.0%** | **100.0%** (192/192) | 0 | 100.0% | 100.0% / 100.0% | 293.47 ms | 293.58 ms |
| Corrida 3 | `303` | 300 | **100.0%** | **100.0%** (192/192) | 0 | 100.0% | 100.0% / 100.0% | 257.29 ms | 258.35 ms |

- **Media Accuracy (300 × 3):** `100.0%` | **Desviación Estándar:** `0.0%` (cero deriva determinista entre corridas con permutación aleatoria de orden).
- **Falsos Negativos Críticos (Nivel 1 Rojo) acumulados en 900 ejecuciones:** `0`.

### Matriz de Confusión 4×4 (sobre los 300 casos)

| Real \ Predicho | Nivel 1 Rojo | Nivel 2 Naranjo | Nivel 3 Amarillo | Nivel 4 Verde |
|---|---:|---:|---:|---:|
| **Nivel 1 Rojo** | **192** | 0 | 0 | 0 |
| **Nivel 2 Naranjo** | 0 | **31** | 0 | 0 |
| **Nivel 3 Amarillo** | 0 | 0 | **19** | 0 |
| **Nivel 4 Verde** | 0 | 0 | 0 | **58** |

---

## 3. Variabilidad Estocástica Real en la Nube (3 Corridas Live LLM — GCP Vertex AI Gemini 3 Flash)

Para evaluar el comportamiento estocástico genuino del LLM en la nube (`temperature=0.25`), se ejecutaron **3 corridas independientes** sobre `24` casos estratificados (3 por cada una de las 8 categorías, `72` invocaciones reales en Vertex AI):

| Corrida Live LLM | Semilla | Casos | API OK | Informes Conformes (Nivel + Plazo GES) | Accuracy | Latencia p50 |
|---:|---:|---:|---:|---:|---:|---:|
| Corrida 1 | `101` | 24 | 24/24 | 24/24 | **100.0%** | 10.8 s |
| Corrida 2 | `202` | 24 | 24/24 | 24/24 | **100.0%** | 10.76 s |
| Corrida 3 | `303` | 24 | 24/24 | 24/24 | **100.0%** | 11.62 s |

- **Media Accuracy Live LLM (3 corridas):** `100.0%` (± `0.0%`, rango `100.0%` – `100.0%`).
- **Interpretación técnica:** La arquitectura híbrida separa el triage determinista (variabilidad 0.0% en los 300 casos × 3 corridas) de la síntesis generativa en la nube (donde cualquier variación de redacción nunca puede degradar el nivel de urgencia ni omitir el guardrail).
