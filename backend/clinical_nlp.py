"""
Analizador Clínico de Anamnesis en Español Chileno (APS/CESFAM) → Escala de Glasgow — DermaGuard AI.
Normaliza modismos chilenos y lenguaje coloquial de pacientes a criterios médicos formales
con detección de negaciones para evitar falsos positivos (ej. 'no me pica', 'sin sangrado').
"""

import re
import unicodedata
from typing import Dict, List, Literal, Tuple

from pydantic import BaseModel, Field


class ClinicalSymptomFinding(BaseModel):
    criterion_key: str
    matched_phrase: str
    medical_term: str
    glasgow_category: Literal["major", "minor", "risk_factor"]
    glasgow_points: int


class AnamnesisAnalysis(BaseModel):
    raw_notes_present: bool = False
    findings: List[ClinicalSymptomFinding] = Field(default_factory=list)
    glasgow_anamnesis_points: int = 0
    chilean_expressions_normalized: List[str] = Field(default_factory=list)
    high_risk_context_flags: List[str] = Field(default_factory=list)
    prior_excision_reported: bool = False


NEGATION_BEFORE = re.compile(
    r"\b(?:no|sin|ni|niega|descarta|ningun[oa]?|nunca|jamas|tampoco)\s+(?:me\s+|le\s+|se\s+|ha\s+|he\s+)?(?:\w+\s+){0,2}$",
    re.IGNORECASE,
)


def _strip_accents(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch)).lower()


# Reglas clínicas y modismos chilenos (normalizados sin tildes)
# Cada entrada: (criterion_key, medical_term, category, points, regex)
ANAMNESIS_RULES: List[Tuple[str, str, Literal["major", "minor", "risk_factor"], int, re.Pattern[str]]] = [
    (
        "bleeding_oozing_crust",
        "Sangrado, exudación o formación de costra (Glasgow Menor)",
        "minor",
        1,
        re.compile(
            r"\b(?:me\s+)?(?:sangr[oa]|sangro|sangrando|sangrado|bota\s+(?:aguita|agua|liquido|sangre|pus)|"
            r"supura(?:ndo)?|exuda(?:cion|do)?|ulcera(?:do|cion)?|costr(?:a|oso|ita)|"
            r"se\s+(?:me\s+)?(?:rompe|partio|abrio)|herida\s+que\s+no\s+(?:sana|cicatriza))\b",
            re.IGNORECASE,
        ),
    ),
    (
        "sensory_pruritus_pain",
        "Prurito, ardor o alteración sensorial lesional (Glasgow Menor)",
        "minor",
        1,
        re.compile(
            r"\b(?:(?:me\s+|le\s+)?pica(?:\s+(?:caleta|harto|arto|mucho|ene|bastante|demasiado))?|"
            r"picazon|picor|comezon|prurito|(?:me\s+|le\s+)?arde|ardor|"
            r"(?:me\s+|le\s+)?duele|dolor(?:oso)?|(?:me\s+|le\s+)?(?:pincha|tira|molesta)|"
            r"sensible\s+al\s+roce)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "inflammation_erythema",
        "Inflamación o eritema perilesional (Glasgow Menor)",
        "minor",
        1,
        re.compile(
            r"\b(?:inflama(?:do|da|cion)|hincha(?:do|da|zon)|enrojec(?:ido|ida|imiento)|"
            r"(?:rojo|colorado)\s+alrededor|eritema|edema|caliente\s+al\s+tacto)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "diameter_ge_7mm",
        "Diámetro clínico referido >= 7 mm (Glasgow Menor)",
        "minor",
        1,
        re.compile(
            r"\b(?:mide\s+(?:[7-9]|[1-9]\d)\s*mm|mas\s+de\s+(?:6|7)\s*mm|"
            r"(?:tamano\s+de|como)\s+(?:una\s+)?(?:moneda|arveja|poroto|lenteja\s+grande|borrador)|"
            r"crecio\s+(?:caleta|harto|arto|mucho))\b",
            re.IGNORECASE,
        ),
    ),
    (
        "reported_color_change",
        "Alteración cromática o policromía referida por el paciente (Glasgow Mayor)",
        "major",
        2,
        re.compile(
            r"\b(?:se\s+(?:me\s+|le\s+)?puso\s+(?:negro|oscuro|morado|azulado|raro|manchado|de\s+dos\s+colores)|"
            r"cambio\s+de\s+color|varios\s+colores|mancha[s]?\s+negra[s]?|oscurecio|"
            r"aclaro\s+(?:al\s+medio|en\s+el\s+centro))\b",
            re.IGNORECASE,
        ),
    ),
    (
        "family_history_melanoma",
        "Antecedente familiar o personal de melanoma/cáncer cutáneo",
        "risk_factor",
        0,
        re.compile(
            r"\b(?:(?:mi\s+)?(?:viejo|vieja|papa|mama|padre|madre|hermano|hermana|abuelo|abuela|familia)|"
            r"antecedente[s]?\s+(?:familiar(?:es)?|personal(?:es)?))\b.{0,40}\b(?:melanoma|cancer)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "pregnancy_context",
        "Estado de embarazo (correlacionar evolución fisiológica vs. atipia)",
        "risk_factor",
        0,
        re.compile(r"\b(?:embaraz(?:o|ada)|gestaci(?:on)|esperando\s+guagua)\b", re.IGNORECASE),
    ),
    (
        "prior_excision",
        "Antecedente referido de extirpación/crioterapia previa en la zona",
        "risk_factor",
        0,
        re.compile(
            r"\b(?:me\s+lo\s+(?:saque|queme|sacaron|quemaron|extirparon|operaron)|"
            r"cirugia\s+previa|exeresis\s+previa|crioterapia\s+previa)\b",
            re.IGNORECASE,
        ),
    ),
]


def analyze_chilean_anamnesis(
    patient_notes: str = "",
    anatomical_site: str = "",
) -> AnamnesisAnalysis:
    """
    Extrae síntomas clínicos desde texto libre (incluyendo dialecto chileno de APS/CESFAM),
    ignora términos negados ('no me pica', 'sin sangrado') y calcula puntaje de Glasgow.
    """
    raw = (patient_notes or "").strip()
    high_risk_flags: List[str] = []

    norm_site = _strip_accents(anatomical_site or "")
    if "acral" in norm_site or "palmar" in norm_site or "plantar" in norm_site or "ungueal" in norm_site:
        high_risk_flags.append(
            "Localización anatómica acral/palmoplantar (mayor prevalencia de melanoma lentiginoso acral en Chile)"
        )
    elif "cabeza" in norm_site or "cuello" in norm_site:
        high_risk_flags.append(
            "Localización fotoexpuesta crónica en cabeza y cuello (descartar subtipo lentigo maligno)"
        )

    if not raw:
        return AnamnesisAnalysis(
            raw_notes_present=False,
            findings=[],
            glasgow_anamnesis_points=0,
            chilean_expressions_normalized=[],
            high_risk_context_flags=high_risk_flags,
            prior_excision_reported=False,
        )

    norm_text = _strip_accents(raw)
    findings: List[ClinicalSymptomFinding] = []
    seen_keys: Dict[str, bool] = {}
    normalized_labels: List[str] = []
    prior_excision = False

    for key, med_term, category, points, pattern in ANAMNESIS_RULES:
        if key in seen_keys:
            continue
        for match in pattern.finditer(norm_text):
            before = norm_text[max(0, match.start() - 36):match.start()]
            if NEGATION_BEFORE.search(before):
                continue
            phrase = raw[match.start():match.end()].strip() or match.group(0)
            seen_keys[key] = True
            findings.append(
                ClinicalSymptomFinding(
                    criterion_key=key,
                    matched_phrase=phrase,
                    medical_term=med_term,
                    glasgow_category=category,
                    glasgow_points=points,
                )
            )
            if points > 0:
                normalized_labels.append(f"«{phrase}» → {med_term} (+{points} pt)")
            else:
                normalized_labels.append(f"«{phrase}» → {med_term}")
                high_risk_flags.append(med_term)
            if key == "prior_excision":
                prior_excision = True
            break

    total_pts = sum(f.glasgow_points for f in findings)
    return AnamnesisAnalysis(
        raw_notes_present=True,
        findings=findings,
        glasgow_anamnesis_points=total_pts,
        chilean_expressions_normalized=normalized_labels,
        high_risk_context_flags=high_risk_flags,
        prior_excision_reported=prior_excision,
    )
