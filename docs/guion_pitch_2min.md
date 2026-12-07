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

## Bloque 2 · Arquitectura Híbrida Multi-Cloud con Propósito (`0:35 – 1:15` · ~100 palabras) — *Integrante 2*

> «¿Por qué combinamos GPU local y dos nubes? Porque cada capa resuelve un problema concreto:
>
> Primero, **en la clínica**, visión local limpia vello y brillo en todos los fototipos, anonimiza el **RUT** automáticamente, entiende modismos chilenos para la escala de Glasgow y resuelve controles benignos en **GPU local a costo cero en nube**, incluso offline en postas rurales.
>
> Segundo, solo métricas anónimas viajan a **Microsoft Azure**, donde **GPT-5.5** consulta guías MINSAL en **Azure AI Search** sin guardar fichas.
>
> Y tercero, orquestado con **Google ADK**, en **Google Cloud Santiago** **Gemini 3 Flash** hace segunda lectura en casos críticos, releva a Azure si cae y guarda sellos **SHA-256** en Chile.»

---

## Bloque 3 · Evidencia Real, Costo e Invitación al Stand (`1:15 – 1:55` · ~95 palabras) — *Integrante 3*

> «Esto no es una maqueta en papel: desplegamos **33 recursos reales con Terraform** en Azure y Google Cloud, con **Cloud Logging** consultable, **Secret Manager** con mínimo privilegio y reintentos automáticos ante caídas.
>
> En nuestra evaluación técnica controlada de **320 casos repetidos 3 veces** —960 corridas con simuladores benignos y ruido real de medición— obtuvimos **86,7% de exactitud promedio** (`κ = 0,85`), **94,6% de sensibilidad en alertas críticas** y **100% de protección en RUT y Prompt Injection**, proyectando menos de **7 pesos chilenos** por consulta cloud.
>
> Pasa por nuestro stand: probamos FinOps en GPU local, Chaos Mode y Tamper Test en vivo. Muchas gracias.»

---

## Checklist rápido 5 minutos antes de subir al escenario

- [ ] Verificar con cronómetro que los 3 bloques juntos cierren entre **1:50 y 1:56** (jamás pasar de 2:00).
- [ ] En el stand, tener lista la app abierta en **Vista Clínica limpia** (`http://127.0.0.1:5173/`) y recordar el atajo **`Ctrl + Shift + D`** para activar el **Modo Técnico** frente a jueces de ingeniería (Chaos Mode, Waterfall de latencias y Tamper Test en 1 clic).
- [ ] Tener abierto en una pestaña de respaldo el reporte [evidencia_ejecucion_integral.md](evidencia_ejecucion_integral.md) por si algún juez de Magíster pregunta por Cloud Logging, Secret Manager o NSG.
