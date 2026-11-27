# Resultados Experimentales - DermaGuard AI

## Caso 1

### 1. Métricas Cuantitativas (OpenCV)
- **Área Inicial:** 203450.0 px
- **Área Final:** 75992.5 px
- **Δ Variación de Área:** -62.65%
- **Circularidad Inicial:** 0.1295
- **Circularidad Final:** 0.4165
- **Δ Circularidad:** 0.287

### 2. Tiempos de Ejecución y Latencia
- **Procesamiento de Imagen (OpenCV):** 0.0758 s
- **Recuperación Vectorial (ChromaDB):** 0.1413 s
- **Inferencia LLM (Gemma 4B E4B):** 30.7 s

### 3. Literatura Clínica Recuperada (RAG)
> Criterio de Asimetría y Geometría Perimetral: Una disminución marcada en el índice de circularidad (delta < -0.08 o circularidad absoluta < 0.60) refleja pérdida de tensión superficial, bordes festoneados, escotaduras o crecimiento radial asimétrico, criterio de atipia estructural.

### 4. Reporte Clínico Generado
> **Nota de Auditoría Técnica:** En este experimento temprano con el modelo local ligero **Gemma 4B**, el modelo confundió el valor de $\Delta\text{Circularidad}$ (`0.287`) con la circularidad absoluta actual (`0.4165`). Este hallazgo fundamentó la migración hacia un motor determinista de triage (`backend/triage.py`) y el uso del modelo frontera **Azure GPT-4o** con instrucciones explícitas de separación entre valores absolutos y deltas.

Este análisis se presenta bajo la modalidad de apoyo diagnóstico cuantitativo, basándose estrictamente en los parámetros métricos proporcionados y las guías clínicas recuperadas.

***

### 🔬 Análisis Cuantitativo Dermatológico: Evolución Inter-Control

#### I. Resumen de la Evolución Morfológica y Dimensional Detectada

*   **Dimensión (Área):** Se detecta una disminución significativa del área total en el control fotográfico 2 respecto al control 1, con una variación negativa acumulativa del **$-62.65\%$**.
    *   *(Cálculo Implícito: El área se ha reducido de $203,450 \text{ px}$ a $75,992.5 \text{ px}$.)*
*   **Morfología (Circularidad):** La circularidad actual es de **$0.287$**. Este valor indica una desviación geométrica considerable respecto a la forma idealmente redonda, sugiriendo un patrón altamente irregular o fragmentado en el límite perimetral del lesional.

#### II. Comparación con Guías Clínicas y Parámetros de Riesgo

*   **Evaluación Dimensional:** La pérdida de área superior al $60\%$ es un cambio dramático que debe ser interpretado clínicamente, ya que puede reflejar regresión, necrosis o una alteración estructural profunda del proceso lesional.
*   **Evaluación Geométrica (Circularidad):**
    *   La literatura establece un umbral crítico para la atipia estructural en casos de pérdida de tensión superficial: circularidad absoluta $< 0.60$.
    *   El valor obtenido ($0.287$) es **significativamente inferior** a este umbral de riesgo, cumpliendo con el criterio de sospecha de bordes festoneados o crecimiento radial asimétrico (atipia estructural).

#### III. Conclusión Técnica Preliminar y Recomendación de Conducta Médica

*   **Conclusión Técnica:** La evolución presenta dos marcadores cuantitativos altamente sugestivos de proceso patológico activo o atípico:
    1.  Una **disminución dimensional masiva** ($-62.65\%$).
    2.  Un **índice de circularidad extremadamente bajo** ($0.287$), lo que confirma la sospecha de bordes irregulares y pérdida de tensión superficial, clasificándolo como un hallazgo de atipia estructural significativa.
*   **Recomendación de Conducta Médica:** Dada la combinación de una alteración geométrica marcada (atipia) junto con una reducción dimensional sustancial, se recomienda **no limitar el manejo a la observación**. Se requiere una evaluación complementaria inmediata para determinar la naturaleza del cambio:

    *   **Prioridad Alta:** Realización de **Dermatoscopia avanzada** y/o **Biopsia excisional o punch** del área lesional.
    *   *(Justificación: La atipia geométrica combinada con el cambio dimensional exige descartar procesos neoplásicos, inflamatorios profundos o cambios vasculares complejos que requieran análisis histopatológico.)*

---

