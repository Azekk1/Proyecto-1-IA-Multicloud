# Guion Cronometrado Pitch de 2 Minutos — DermaGuard AI

- **Duración objetivo:** **1:55 exactos** (margen de seguridad de 5 segundos para nunca pasarse de 2:00).
- **Lámina única proyectada:** `docs/lamina_pitch_dermaguard.pdf` (o insertar `docs/lamina_pitch_dermaguard.png` 4K en PowerPoint/Google Slides).
- **Ritmo:** ~145 palabras por minuto (~280 palabras totales entre los 3 integrantes).
- **Regla de oro del jurado:** Hablar siempre de **apoyo cuantitativo y validación técnica sobre casos sintéticos controlados** (nunca afirmar validación de eficacia clínica en pacientes reales).

---

## Bloque 1 · El Problema y la Promesa (`0:00 – 0:35` · ~85 palabras) — *Integrante 1*

> «En Chile, detectar un melanoma cutáneo a tiempo cambia por completo el pronóstico del paciente, pero en la atención primaria faltan dermatólogos y comparar lesiones entre dos controles a simple vista es difícil y subjetivo.
>
> El problema es que no podemos simplemente subir fotografías biométricas de pacientes a una IA pública en Estados Unidos: eso choca con la **Ley 20.584** y depende de un único proveedor.
>
> Por eso creamos **DermaGuard AI**: una estación clínica híbrida que analiza cambios en lesiones cutáneas entre dos controles **sin que una sola fotografía salga de la clínica**.»

---

## Bloque 2 · Arquitectura Multi-Cloud con Propósito (`0:35 – 1:15` · ~100 palabras) — *Integrante 2*

> «¿Por qué usamos dos nubes y borde local? Porque cada capa resuelve un problema concreto:
>
> Primero, **en el computador de la clínica**, visión local limpia vello, mide cambios ABCDE en menos de 200 milisegundos, entiende modismos chilenos para la escala de Glasgow y asigna un triage determinista inmutable. Incluso opera offline en postas rurales.
>
> Segundo, solo métricas anónimas viajan a **Microsoft Azure**, donde **GPT-5.5** consulta guías MINSAL en **Azure AI Search** sin guardar fichas clínicas.
>
> Y tercero, en **Google Cloud Santiago**, **Gemini 3 Flash** hace una segunda lectura independiente solo en casos críticos Nivel 1 Rojo, actúa como respaldo automático si Azure cae y guarda sellos criptográficos **SHA-256** cifrados en territorio chileno.»

---

## Bloque 3 · Evidencia Real, Costo e Invitación al Stand (`1:15 – 1:55` · ~95 palabras) — *Integrante 3*

> «Esto no es una maqueta en papel: desplegamos **33 recursos reales con Terraform** en Azure y Google Cloud, con **Cloud Logging** consultable, **Secret Manager** con mínimo privilegio y reintentos automáticos ante timeouts y caídas.
>
> En nuestra validación técnica controlada de **300 casos repetidos 3 veces** —900 evaluaciones sintéticas— logramos **100% de detección de alertas críticas** y **100% de bloqueo de Prompt Injection**, con un costo de cómputo proyectado menor a **7 pesos chilenos por evaluación**.
>
> Los invitamos a pasar por nuestro stand: en vivo desconectamos Azure con *Chaos Mode* y alteramos un registro local para que vean saltar la alerta forense contra Santiago. Muchas gracias.»

---

## Checklist rápido 5 minutos antes de subir al escenario

- [ ] Verificar con cronómetro que los 3 bloques juntos cierren entre **1:50 y 1:56** (jamás pasar de 2:00).
- [ ] En el stand, tener lista la app abierta en **Vista Clínica limpia** (`http://127.0.0.1:5173/`) y recordar el atajo **`Ctrl + Shift + D`** para activar el **Modo Técnico** frente a jueces de ingeniería (Chaos Mode, Waterfall de latencias y Tamper Test en 1 clic).
- [ ] Tener abierto en una pestaña de respaldo el reporte [evidencia_ejecucion_integral.md](evidencia_ejecucion_integral.md) por si algún juez de Magíster pregunta por Cloud Logging, Secret Manager o NSG.
