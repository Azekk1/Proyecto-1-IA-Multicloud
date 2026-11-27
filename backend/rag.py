"""
Motor RAG Híbrido Dual (KB1 Criterios Clínicos + KB2 Protocolos de Triage) — DermaGuard AI.
- Primario Cloud (Plan C): Microsoft Azure AI Search (Vector HNSW 1536-dim con text-embedding-3-small + BM25 Híbrido)
  * Índice KB1: `kb-criterios-clinicos` (6 reglas cuantitativas + consenso.pdf + guia.pdf)
  * Índice KB2: `kb-protocolos-triage` (protocolo_triage_urgencia_dermatologia.md + fichas N1-N4)
- Espejo Edge Local (Resiliencia Offline / Posta Rural): ChromaDB persistente sincronizado con el mismo corpus v2.0.
- Si Azure AI Search no está configurado o falla la red, conmuta automáticamente al espejo local ChromaDB.
"""

import logging
import os
from typing import Any, Dict, List, Optional, Tuple

import chromadb
import httpx
from pypdf import PdfReader

from config import get_settings, resolve_azure_api_key

logger = logging.getLogger("DermaGuard.RAG")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DOCS_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "docs"))
CHROMA_PATH = os.path.join(BASE_DIR, "chroma_db")

KB_SCHEMA_VERSION = "2.0"

chroma_client = chromadb.PersistentClient(path=CHROMA_PATH)


def _get_embedding_function():
    """
    Si RAG_EMBEDDING_PROVIDER=azure y existen credenciales válidas, intenta usar
    text-embedding-3-small en Azure OpenAI; de lo contrario usa el embedder local de ChromaDB.
    """
    settings = get_settings()
    if settings.rag_embedding_provider.lower() == "azure":
        api_key, _ = resolve_azure_api_key(settings)
        if settings.azure_openai_endpoint and api_key:
            try:
                from chromadb.utils.embedding_functions import OpenAIEmbeddingFunction

                return OpenAIEmbeddingFunction(
                    api_key=api_key,
                    api_base=settings.azure_openai_endpoint.rstrip("/"),
                    api_type="azure",
                    api_version=settings.azure_openai_api_version,
                    model_name=settings.azure_openai_embedding_deployment,
                )
            except Exception as exc:
                logger.warning("Fallback a embeddings locales ChromaDB: %s", exc)
    return None


_EMBED_FN = _get_embedding_function()


def _get_or_create_kb(name: str):
    kwargs: Dict[str, Any] = {"name": name, "metadata": {"hnsw:space": "cosine"}}
    if _EMBED_FN is not None:
        kwargs["embedding_function"] = _EMBED_FN
    return chroma_client.get_or_create_collection(**kwargs)


# Knowledge Base 1 (Espejo Edge Local): Criterios Clínicos (Consenso Melanoma + Guía MINSAL + 6 Reglas Base)
kb1_collection = _get_or_create_kb("dermatology_guidelines")

# Knowledge Base 2 (Espejo Edge Local): Protocolos de Triage y Derivación GES (protocolo_triage_urgencia_dermatologia.md)
kb2_collection = _get_or_create_kb("triage_protocols_kb")


def extract_all_kb_documents() -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Construye el corpus canónico exacto (v2.0) para KB1 y KB2.
    Compartido tanto por ChromaDB Edge como por scripts/sync_multicloud_kb.py (Azure AI Search + GCP Mirror)
    garantizando cero deriva documental entre Edge, Microsoft Azure y Google Cloud.
    """
    kb1_records: List[Dict[str, Any]] = [
        {
            "id": "guide_evolution_melanoma",
            "content": (
                "Criterio ABCDE - Evolución Rápida y Expansión: Un incremento dimensional del área "
                "superior al 20% en un intervalo semestral es un signo cardinal de sospecha "
                "de transformación maligna (Melanoma de extensión superficial o nodular). "
                "Exige derivación prioritaria a dermatoscopia digital y eventual escisión con margen."
            ),
            "source": "KB1: Protocolo ABCDE",
            "category": "malignancy_expansion",
            "risk_level": "high",
            "schema_version": KB_SCHEMA_VERSION,
        },
        {
            "id": "guide_regression_phenomenon",
            "content": (
                "Fenómeno de Regresión Lesional: Una reducción abrupta o sustancial del área lesional "
                "(variación negativa superior al -20% o -30%) no siempre indica curación benigna espontánea; "
                "en lesiones pigmentadas atípicas puede representar regresión inmunológica tumoral espontánea, "
                "marcador de alto riesgo en melanoma. Requiere dermatoscopia minuciosa en busca de velo "
                "azul-blanquecino o áreas cicatrizales."
            ),
            "source": "KB1: Criterio de Regresión",
            "category": "malignancy_regression",
            "risk_level": "high",
            "schema_version": KB_SCHEMA_VERSION,
        },
        {
            "id": "guide_asymmetry_border",
            "content": (
                "Criterio de Asimetría y Geometría Perimetral: Una disminución marcada en el índice de "
                "circularidad (delta < -0.08 o circularidad absoluta < 0.60) refleja pérdida de tensión superficial, "
                "bordes festoneados, escotaduras o crecimiento radial asimétrico, criterio de atipia estructural."
            ),
            "source": "KB1: Criterio Morfométrico",
            "category": "morphology_asymmetry",
            "risk_level": "moderate_high",
            "schema_version": KB_SCHEMA_VERSION,
        },
        {
            "id": "guide_benign_stability",
            "content": (
                "Estabilidad de Nevos Melanocíticos Benignos: Variaciones de área simétricas y controladas "
                "dentro del rango de +/- 5% con persistencia de un índice de circularidad elevado (> 0.70) "
                "indican comportamiento biológico quiescente y benigno. Se prescribe seguimiento anual fotográfico."
            ),
            "source": "KB1: Consenso Nevos Benignos",
            "category": "benign_stability",
            "risk_level": "low",
            "schema_version": KB_SCHEMA_VERSION,
        },
        {
            "id": "guide_glasgow_checklist",
            "content": (
                "Lista de Verificación de 7 Puntos de Glasgow: Criterios Mayores (2 puntos c/u): Cambio de tamaño/área, "
                "forma irregular, alteración de color. Criterios Menores (1 punto c/u): Diámetro >= 7mm, inflamación, "
                "exudación/sangrado, alteración sensorial. Una puntuación >= 3 puntos justifica derivación urgente."
            ),
            "source": "KB1: Escala Glasgow",
            "category": "triage_score",
            "risk_level": "clinical_decision",
            "schema_version": KB_SCHEMA_VERSION,
        },
        {
            "id": "guide_dysplastic_nevus",
            "content": (
                "Nevo Displásico / Atípico: Lesiones que presentan asimetría moderada persistente o bordes "
                "levemente difusos pero con área volumétrica estable a lo largo del tiempo. Requieren correlación "
                "con síndrome de nevo displásico y mapeo corporal total cada 6 a 12 meses."
            ),
            "source": "KB1: Guía Nevo Displásico",
            "category": "atypical_monitoring",
            "risk_level": "moderate",
            "schema_version": KB_SCHEMA_VERSION,
        },
    ]

    clinical_pdfs = ["consenso.pdf", "guia.pdf"]
    if os.path.exists(DOCS_DIR):
        chunk_size = 500
        overlap = 100
        for pdf_name in clinical_pdfs:
            pdf_path = os.path.join(DOCS_DIR, pdf_name)
            if not os.path.exists(pdf_path):
                continue
            try:
                reader = PdfReader(pdf_path)
                full_text = ""
                for p_num, page in enumerate(reader.pages):
                    t = page.extract_text()
                    if t:
                        full_text += f" [Pág {p_num + 1}] " + " ".join(t.split())

                start = 0
                idx = 0
                while start < len(full_text):
                    end = min(start + chunk_size, len(full_text))
                    chunk_str = full_text[start:end].strip()
                    if len(chunk_str) > 80:
                        kb1_records.append(
                            {
                                "id": f"{pdf_name}_chunk_{idx}",
                                "content": chunk_str,
                                "source": f"KB1: {pdf_name}",
                                "category": "clinical_pdf",
                                "risk_level": "reference",
                                "chunk_index": idx,
                                "schema_version": KB_SCHEMA_VERSION,
                            }
                        )
                        idx += 1
                    start += chunk_size - overlap
            except Exception as exc:
                logger.warning("No se pudo procesar el PDF %s: %s", pdf_name, exc)

    kb2_records: List[Dict[str, Any]] = []
    triage_md_path = os.path.join(DOCS_DIR, "protocolo_triage_urgencia_dermatologia.md")
    if os.path.exists(triage_md_path):
        try:
            with open(triage_md_path, "r", encoding="utf-8") as f:
                md_text = f.read()

            sections = [s.strip() for s in md_text.split("## ") if len(s.strip()) > 40]
            for idx, sec in enumerate(sections):
                kb2_records.append(
                    {
                        "id": f"kb2_triage_sec_{idx}",
                        "content": "## " + sec,
                        "source": "KB2: protocolo_triage_urgencia_dermatologia.md",
                        "category": "triage_protocol_section",
                        "risk_level": "protocol",
                        "section": idx,
                        "schema_version": KB_SCHEMA_VERSION,
                    }
                )
        except Exception as exc:
            logger.warning("No se pudo procesar KB 2 (%s): %s", triage_md_path, exc)

    triage_level_cards = [
        (
            "kb2_card_nivel1_rojo",
            "Triage Nivel 1 (Rojo) — Urgencia Oncológica / Sospecha Alta de Melanoma: "
            "Aplica ante expansión de área > +20%, regresión tumoral espontánea <= -30%, "
            "caída de circularidad delta < -0.08, circularidad absoluta < 0.60 o Glasgow >= 3. "
            "Conducta: Derivación urgente a biopsia escisional con margen de 2 a 5 mm y dermatoscopia confirmatoria. "
            "Plazo máximo de atención especializada: <= 48 a 72 horas.",
            "high",
        ),
        (
            "kb2_card_nivel2_naranjo",
            "Triage Nivel 2 (Naranjo) — Atipia Estructural Moderada / Nevo Displásico: "
            "Aplica ante variación moderada de área entre +5% y +19.9% (o reducción moderada entre -5% y -30%), "
            "asimetría en 1 eje sin ulceración o bordes levemente irregulares con circularidad entre 0.60 y 0.72. "
            "Conducta: Mapeo corporal total con dermatoscopia digital y evaluación por dermatólogo oncólogo. "
            "Plazo máximo de atención especializada: <= 15 días hábiles.",
            "moderate_high",
        ),
        (
            "kb2_card_nivel3_amarillo",
            "Triage Nivel 3 (Amarillo) — Lesión Límite / Seguimiento Vigilado: "
            "Aplica ante variaciones limítrofes de área entre +3% y +5% con circularidad estable > 0.72 "
            "o pacientes con síndrome de nevo displásico / antecedentes familiares de melanoma. "
            "Conducta: Control fotográfico dermatoscópico comparativo seriado. "
            "Plazo máximo de atención especializada: <= 30 días.",
            "moderate",
        ),
        (
            "kb2_card_nivel4_verde",
            "Triage Nivel 4 (Verde) — Estabilidad Benigna / Lesión Quiescente: "
            "Aplica ante variaciones de área controladas entre -5% y +5% con circularidad elevada > 0.75 "
            "y sin alteraciones de pigmento. Conducta: Alta telemédica transitoria con autoexamen mensual y "
            "control fotográfico anual. Plazo: Seguimiento Anual (12 meses).",
            "low",
        ),
    ]
    for card_id, card_text, risk in triage_level_cards:
        kb2_records.append(
            {
                "id": card_id,
                "content": card_text,
                "source": "KB2: PROT-DERMA-2026-V2 (Ficha Triage)",
                "category": "triage_level_card",
                "risk_level": risk,
                "schema_version": KB_SCHEMA_VERSION,
            }
        )

    return kb1_records, kb2_records


def _kb1_needs_pdf_reindex() -> bool:
    """
    Detecta si KB1 carece de PDFs indexados o contiene chunks heredados de scripts
    legacy (sin schema_version='2.0' o sin prefijo 'KB1:').
    """
    try:
        sample = kb1_collection.get(ids=["consenso.pdf_chunk_0", "guia.pdf_chunk_0"])
        metas = sample.get("metadatas") or []
        if len(metas) < 2:
            return True
        for meta in metas:
            if not meta or meta.get("schema_version") != KB_SCHEMA_VERSION:
                return True
            if not str(meta.get("source", "")).startswith("KB1:"):
                return True
        return False
    except Exception:
        return True


def populate_initial_guidelines(force_reindex: bool = False) -> None:
    """
    Sincroniza las 2 Knowledge Bases locales (espejo Edge ChromaDB) con control de versión v2.0.
    """
    global kb1_collection, kb2_collection

    needs_pdf_reindex = force_reindex or _kb1_needs_pdf_reindex()
    kb1_docs, kb2_docs = extract_all_kb_documents()

    if needs_pdf_reindex and kb1_collection.count() > 0:
        chroma_client.delete_collection("dermatology_guidelines")
        kb1_collection = _get_or_create_kb("dermatology_guidelines")

    if needs_pdf_reindex or kb1_collection.count() < len(kb1_docs):
        kb1_collection.upsert(
            ids=[d["id"] for d in kb1_docs],
            documents=[d["content"] for d in kb1_docs],
            metadatas=[
                {
                    "source": d["source"],
                    "category": d["category"],
                    "risk_level": d["risk_level"],
                    "schema_version": d["schema_version"],
                }
                for d in kb1_docs
            ],
        )

    if kb2_docs:
        kb2_collection.upsert(
            ids=[d["id"] for d in kb2_docs],
            documents=[d["content"] for d in kb2_docs],
            metadatas=[
                {
                    "source": d["source"],
                    "category": d["category"],
                    "risk_level": d["risk_level"],
                    "schema_version": d["schema_version"],
                }
                for d in kb2_docs
            ],
        )

    logger.info(
        "Knowledge Bases Edge sincronizadas (v%s) -> KB1: %d chunks | KB2: %d registros.",
        KB_SCHEMA_VERSION,
        kb1_collection.count(),
        kb2_collection.count(),
    )


def warmup_rag_models() -> None:
    """Ejecuta una consulta mínima en arranque para pre-cargar el modelo ONNX y evitar latencia fría."""
    try:
        if kb1_collection.count() > 0:
            kb1_collection.query(query_texts=["melanoma ABCDE"], n_results=1)
        if kb2_collection.count() > 0:
            kb2_collection.query(query_texts=["triage nivel 1 rojo"], n_results=1)
    except Exception as exc:
        logger.warning("Warm-up RAG omitido: %s", exc)


def _get_azure_query_embedding(query_text: str) -> Optional[List[float]]:
    """Genera vector de 1536 dimensiones vía Azure AI Foundry (text-embedding-3-small)."""
    settings = get_settings()
    api_key, _ = resolve_azure_api_key(settings)
    if not settings.azure_openai_endpoint or not api_key:
        return None

    url = (
        f"{settings.azure_openai_endpoint.rstrip('/')}/openai/deployments/"
        f"{settings.azure_openai_embedding_deployment}/embeddings"
        f"?api-version={settings.azure_openai_api_version}"
    )
    try:
        with httpx.Client(timeout=8.0) as client:
            res = client.post(
                url,
                headers={"api-key": api_key, "Content-Type": "application/json"},
                json={"input": query_text[:2000]},
            )
            res.raise_for_status()
            data = res.json()
            vec = data["data"][0]["embedding"]
            if isinstance(vec, list) and len(vec) > 0:
                return [float(x) for x in vec]
    except Exception as exc:
        logger.debug("Embedding Azure omitido para búsqueda híbrida (usando BM25): %s", exc)
    return None


def _query_azure_ai_search(
    index_name: str,
    query_text: str,
    n_results: int,
    default_source: str,
) -> Optional[str]:
    """
    Consulta primaria Cloud contra Microsoft Azure AI Search (búsqueda híbrida BM25 + Vector HNSW).
    Devuelve None ante falta de configuración o error de red para habilitar fallback instantáneo a Edge ChromaDB.
    """
    settings = get_settings()
    if not settings.azure_search_endpoint or not settings.azure_search_api_key:
        return None

    search_url = (
        f"{settings.azure_search_endpoint.rstrip('/')}/indexes/{index_name}"
        f"/docs/search?api-version={settings.azure_search_api_version}"
    )
    body: Dict[str, Any] = {
        "search": query_text[:800],
        "top": n_results,
        "select": "id,source,content,category",
    }

    vec = _get_azure_query_embedding(query_text)
    if vec is not None:
        body["vectorQueries"] = [
            {
                "kind": "vector",
                "vector": vec,
                "fields": "content_vector",
                "k": n_results,
            }
        ]

    try:
        with httpx.Client(timeout=8.0) as client:
            res = client.post(
                search_url,
                headers={
                    "api-key": settings.azure_search_api_key.strip(),
                    "Content-Type": "application/json",
                },
                json=body,
            )
            res.raise_for_status()
            hits = res.json().get("value") or []
            if not hits:
                return None
            items = []
            for hit in hits:
                src = str(hit.get("source") or default_source)
                doc = str(hit.get("content") or "").strip()
                if doc:
                    items.append(f"[{src} | Azure AI Search]: {doc}")
            return "\n\n".join(items) if items else None
    except Exception as exc:
        logger.warning(
            "Azure AI Search (%s) no disponible (%s). Conmutando a espejo Edge ChromaDB.",
            index_name,
            exc,
        )
        return None


def query_kb1_criterios_clinicos(query_text: str, n_results: int = 2) -> str:
    """Agente Nivel 3 (Guidelines_KB_Agent): Consulta KB 1 (Azure AI Search primario -> ChromaDB Edge)."""
    settings = get_settings()
    cloud_hit = _query_azure_ai_search(
        settings.azure_search_kb1_index,
        query_text,
        n_results,
        "KB1: Criterios Clínicos",
    )
    if cloud_hit:
        return cloud_hit

    if kb1_collection.count() == 0:
        return "[KB1: Guía Clínica]: Toda lesión con alteración morfométrica debe ser evaluada por un dermatólogo."

    results = kb1_collection.query(
        query_texts=[query_text],
        n_results=min(n_results, kb1_collection.count()),
    )
    docs_list = results.get("documents")
    metas_list = results.get("metadatas")
    if docs_list and docs_list[0] and metas_list and metas_list[0]:
        items = []
        for doc, meta in zip(docs_list[0], metas_list[0]):
            src = meta.get("source", "KB1: Criterios Clínicos") if meta else "KB1: Criterios Clínicos"
            items.append(f"[{src}]: {doc}")
        return "\n\n".join(items)
    return "No se recuperaron fragmentos en KB 1."


def query_kb2_protocolos_triage(query_text: str, n_results: int = 2) -> str:
    """Agente Nivel 3 (Triage_Protocol_Agent): Consulta KB 2 (Azure AI Search primario -> ChromaDB Edge)."""
    settings = get_settings()
    cloud_hit = _query_azure_ai_search(
        settings.azure_search_kb2_index,
        query_text,
        n_results,
        "KB2: Protocolos Triage",
    )
    if cloud_hit:
        return cloud_hit

    if kb2_collection.count() == 0:
        return "[KB2: Triage]: Prioridad Nivel 1 (Rojo <= 48-72h) en expansión >20% o regresión <= -30%."

    results = kb2_collection.query(
        query_texts=[query_text],
        n_results=min(n_results, kb2_collection.count()),
    )
    docs_list = results.get("documents")
    metas_list = results.get("metadatas")
    if docs_list and docs_list[0] and metas_list and metas_list[0]:
        items = []
        for doc, meta in zip(docs_list[0], metas_list[0]):
            src = meta.get("source", "KB2: Protocolos Triage") if meta else "KB2: Protocolos Triage"
            items.append(f"[{src}]: {doc}")
        return "\n\n".join(items)
    return "No se recuperaron protocolos en KB 2."


def query_clinical_guidelines(
    query_text: str,
    n_results_kb1: int = 2,
    n_results_kb2: int = 2,
    n_results: Optional[int] = None,
) -> str:
    """Fusión de evidencia desde KB 1 y KB 2."""
    k1 = n_results if n_results is not None else n_results_kb1
    ctx_kb1 = query_kb1_criterios_clinicos(query_text, n_results=k1)
    ctx_kb2 = query_kb2_protocolos_triage(query_text, n_results=n_results_kb2)
    return f"{ctx_kb1}\n\n{ctx_kb2}"


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    populate_initial_guidelines(force_reindex=True)
