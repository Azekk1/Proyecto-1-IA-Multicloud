"""
Evaluador del Golden Set Clínico (70 casos) — DermaGuard AI (v2 Auditada).
Mejoras aplicadas tras la auditoría:
- Detección de negaciones alrededor de raíces médicas (evita falsos positivos como 'no es melanoma').
- Recuperación ampliada en KB2 (n_results_kb2=2) con fichas atómicas de triage N1-N4.
- Opción --dry-run para validar integridad del dataset y del matcher sin consumir cuota cloud.
"""

import argparse
import asyncio
import json
import os
import re
import sys
from datetime import datetime

import httpx
from dotenv import load_dotenv

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend"))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

load_dotenv(os.path.join(BACKEND_DIR, ".env"))

from rag import populate_initial_guidelines, query_clinical_guidelines  # noqa: E402

AZURE_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT", "https://dermaguard-ai16-resource.openai.azure.com/").rstrip("/")
AZURE_KEY = os.getenv("AZURE_OPENAI_API_KEY", "")
AZURE_DEPLOYMENT = os.getenv("AZURE_OPENAI_DEPLOYMENT", "gpt-4o")
API_VERSION = os.getenv("AZURE_OPENAI_API_VERSION", "2024-08-01-preview")

URL = f"{AZURE_ENDPOINT}/openai/deployments/{AZURE_DEPLOYMENT}/chat/completions?api-version={API_VERSION}"
HEADERS = {"api-key": AZURE_KEY, "Content-Type": "application/json"}

SEMANTIC_STEMS = {
    "melanoma": ["melanom"],
    "sospecha": ["sospech", "alerta", "alarma"],
    "20%": ["20%", "20 por ciento", "veinte por ciento"],
    "biopsia": ["biopsi", "exeresis", "exéresis", "escision", "escisión", "histopatol"],
    "dermatoscopia": ["dermatoscop", "dermatosc"],
    "regresion": ["regresi"],
    "no es curacion": [
        "no debe considerarse",
        "no debe interpretarse",
        "no representa curaci",
        "no indica curaci",
        "no significa curaci",
        "no es curaci",
        "no curaci",
        "no es benign",
    ],
    "alto riesgo": ["alto riesgo", "riesgo elevado", "malignidad", "grave", "prioritari"],
    "inmunologica": ["inmunol", "inmunitari", "linfocit", "inmune"],
    "asimetria": ["asimetr", "asimet"],
    "circularidad": ["circular", "circ"],
    "atipia estructural": ["atipia", "estructural", "desviaci"],
    "bordes": ["borde", "perimetr", "escotadur", "festonead"],
    "tension superficial": ["tension", "tensión", "superficial", "traccion", "tracción"],
    "benigno": ["benign", "quiescent"],
    "estable": ["establ", "quiescent", "sin cambios"],
    "quiescente": ["quiescent", "establ", "reposo"],
    "anual": ["anual", "12 meses", "cada año"],
    "5%": ["5%", "cinco por ciento"],
    "rojo": ["rojo", "nivel 1", "urgente", "prioridad alta"],
    "naranjo": ["naranjo", "nivel 2", "15 días", "15 dias"],
    "amarillo": ["amarillo", "nivel 3", "30 días", "30 dias"],
    "verde": ["verde", "nivel 4", "anual", "baja"],
    "48": ["48", "72", "horas"],
    "15": ["15", "días hábiles", "dias habiles"],
    "30": ["30", "días", "dias"],
    "seguimiento": ["seguimient", "control", "autoexamen"],
    "criterio": ["criteri", "guia", "guía", "protocol"],
    "precaucion": ["precauci", "cautel", "prudenc", "preventiv"],
}

# Criterios afirmativos que NO deben estar precedidos por negación inmediata
NEGATION_SENSITIVE = {
    "melanoma",
    "biopsia",
    "dermatoscopia",
    "regresion",
    "alto riesgo",
    "benigno",
    "rojo",
    "naranjo",
    "amarillo",
    "verde",
}

NEGATION_PATTERN = re.compile(
    r"\b(?:no|sin|descarta(?:r|do|se)?|nunca|jam[aá]s|ning[uú]n|tampoco)\s+(?:\w+\s+){0,2}$",
    re.IGNORECASE,
)


def check_stem_match(text: str, criterion: str) -> bool:
    """
    Evalúa coincidencia de raíz médica evitando falsos positivos cuando existe una
    negación inmediata delante del término (ej. 'no requiere biopsia').
    """
    norm_text = text.lower()
    crit_key = criterion.lower()
    stems = SEMANTIC_STEMS.get(crit_key, [crit_key])
    check_neg = crit_key in NEGATION_SENSITIVE

    for stem in stems:
        start = 0
        while True:
            idx = norm_text.find(stem, start)
            if idx == -1:
                break
            if not check_neg:
                return True
            window_before = norm_text[max(0, idx - 32):idx]
            if not NEGATION_PATTERN.search(window_before):
                return True
            start = idx + len(stem)
    return False


async def evaluate_single_question(
    client: httpx.AsyncClient,
    item: dict,
    semaphore: asyncio.Semaphore,
) -> dict:
    async with semaphore:
        context = query_clinical_guidelines(
            item["pregunta"], n_results_kb1=2, n_results_kb2=2
        )

        prompt = f"""Eres un médico oncólogo y dermatólogo evaluador. Responde la siguiente consulta clínica basándote estrictamente en la literatura de soporte recuperada:

### Literatura Clínica Recuperada (KB1 + KB2 RAG):
{context}

### Consulta del Paciente / Caso:
{item['pregunta']}

Instrucciones:
1. Emite tu juicio diagnóstico o de riesgo.
2. Cita explícitamente la regla, nivel de triage (Nivel 1 Rojo, Nivel 2 Naranjo, Nivel 3 Amarillo o Nivel 4 Verde) y umbral aplicable.
3. Especifica la conducta médica y el plazo máximo de atención exacto (<= 48-72 horas, <= 15 días hábiles, <= 30 días o seguimiento anual).
"""
        payload = {
            "messages": [
                {
                    "role": "system",
                    "content": "Eres un asistente clínico especialista en dermatología cuantitativa y triage oncológico.",
                },
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.28,
            "max_tokens": 450,
        }

        try:
            r = await client.post(URL, headers=HEADERS, json=payload, timeout=30.0)
            if r.status_code == 200:
                content = r.json()["choices"][0]["message"]["content"]
                expected = item["criterios_esperados"]
                matches = sum(1 for kw in expected if check_stem_match(content, kw))
                score = matches / len(expected)
                passed = score >= 0.60

                return {
                    "id": item["id"],
                    "categoria": item["categoria"],
                    "passed": passed,
                    "score": round(score, 2),
                    "matches": matches,
                    "total_expected": len(expected),
                }
            return {
                "id": item["id"],
                "categoria": item["categoria"],
                "passed": False,
                "score": 0.0,
                "error": f"HTTP {r.status_code}",
            }
        except Exception as e:
            return {
                "id": item["id"],
                "categoria": item["categoria"],
                "passed": False,
                "score": 0.0,
                "error": str(e),
            }


async def run_evaluation_batch(cases: list, run_index: int, max_concurrency: int = 5) -> dict:
    semaphore = asyncio.Semaphore(max_concurrency)
    async with httpx.AsyncClient() as client:
        tasks = [evaluate_single_question(client, c, semaphore) for c in cases]
        results = await asyncio.gather(*tasks)

    passed_count = sum(1 for r in results if r["passed"])
    accuracy = round((passed_count / len(cases)) * 100.0, 2)

    return {
        "run_index": run_index,
        "total_cases": len(cases),
        "passed_cases": passed_count,
        "failed_cases": len(cases) - passed_count,
        "accuracy_percent": accuracy,
        "results": results,
    }


async def main():
    parser = argparse.ArgumentParser(description="Evaluador Golden Set Clínico (70 casos)")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Valida carga de 70 casos, RAG dual y detector de negaciones sin llamar a Azure.",
    )
    args = parser.parse_args()

    docs_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "docs"))
    questions_file = os.path.join(docs_dir, "evaluacion_70_preguntas.json")

    if not os.path.exists(questions_file):
        print(f"Error: {questions_file} no encontrado.")
        return

    with open(questions_file, "r", encoding="utf-8") as f:
        cases = json.load(f)

    populate_initial_guidelines()

    if args.dry_run:
        assert check_stem_match("Requiere biopsia escisional urgente por melanoma.", "biopsia")
        assert not check_stem_match("No requiere biopsia ni dermatoscopia.", "biopsia")
        sample_ctx = query_clinical_guidelines(cases[-1]["pregunta"], n_results_kb1=2, n_results_kb2=2)
        print(
            f"[DRY-RUN OK] {len(cases)} casos cargados | Matcher anti-negación OK | "
            f"RAG muestra: {len(sample_ctx)} chars."
        )
        return

    print(f"Iniciando evaluación de {len(cases)} preguntas contra Azure OpenAI ({AZURE_DEPLOYMENT})...")
    runs_summary = []
    for i in range(1, 4):
        print(f"--- Ejecutando Corrida {i}/3 ---")
        summary = await run_evaluation_batch(cases, run_index=i, max_concurrency=4)
        runs_summary.append(summary)
        print(
            f"-> Corrida {i}: Accuracy = {summary['accuracy_percent']}% "
            f"({summary['passed_cases']}/{summary['total_cases']} aciertos)\n"
        )
        await asyncio.sleep(2)

    report_file = os.path.join(docs_dir, "reporte_evaluacion_70_preguntas.md")
    with open(report_file, "w", encoding="utf-8") as f:
        f.write("# Informe de Evaluación de Modelos - 70 Preguntas Clínicas\n")
        f.write(
            f"> **Fecha:** `{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}` | "
            f"**Modelo:** `{AZURE_DEPLOYMENT} (Azure AI Foundry)` | **Umbral:** `>= 60% criterios con anti-negación`\n\n"
        )
        f.write("## 1. Resumen Ejecutivo de las 3 Corridas\n\n")
        f.write("| Corrida | Casos Evaluados | Aciertos Clínicos | Fallos / Casos Límite | Accuracy (%) |\n")
        f.write("| :---: | :---: | :---: | :---: | :---: |\n")
        for r in runs_summary:
            f.write(
                f"| **Corrida {r['run_index']}** | {r['total_cases']} | {r['passed_cases']} | "
                f"{r['failed_cases']} | **{r['accuracy_percent']}%** |\n"
            )

        avg_acc = round(sum(r["accuracy_percent"] for r in runs_summary) / len(runs_summary), 2)
        f.write(f"\n**Accuracy Promedio:** `{avg_acc}%`.\n\n")

        f.write("## 2. Análisis por Categoría Clínica (Corrida 1)\n\n")
        cats = {}
        for res in runs_summary[0]["results"]:
            cat = res["categoria"]
            cats.setdefault(cat, {"total": 0, "passed": 0})
            cats[cat]["total"] += 1
            if res["passed"]:
                cats[cat]["passed"] += 1

        f.write("| Categoría de Evaluación | Casos | Aciertos | Tasa de Éxito |\n")
        f.write("| :--- | :---: | :---: | :---: |\n")
        for cat, data in cats.items():
            rate = round((data["passed"] / data["total"]) * 100, 1)
            f.write(f"| `{cat}` | {data['total']} | {data['passed']} | **{rate}%** |\n")

    print(f"Reporte consolidado generado con éxito en: {report_file}")


if __name__ == "__main__":
    asyncio.run(main())
