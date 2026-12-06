"""
Analizador Clínico de Anamnesis en Español Chileno (APS/CESFAM) → Escala de Glasgow — DermaGuard AI.
Normaliza modismos chilenos y lenguaje coloquial de pacientes a criterios médicos formales
con detección de negaciones para evitar falsos positivos (ej. 'no me pica', 'sin sangrado').
"""

import re
import unicodedata
from typing import Any, Dict, List, Literal, Optional, Tuple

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
    negated_symptoms_excluded: List[str] = Field(default_factory=list)
    benign_stability_notes: List[str] = Field(default_factory=list)
    contradiction_alerts: List[str] = Field(default_factory=list)
    high_risk_context_flags: List[str] = Field(default_factory=list)
    prior_excision_reported: bool = False


NEGATION_BEFORE = re.compile(
    r"\b(?:no|sin|ni|niega|descarta|ningun[oa]?|nunca|jamas|tampoco|cero)\s+"
    r"(?:me\s+|le\s+|se\s+|ha\s+|he\s+|un\s+|una\s+|nada\s+de\s+)?(?:\w+\s+){0,3}$",
    re.IGNORECASE,
)

# Segmentador de cláusulas adversativas y pivotes temporales del español chileno
CLAUSE_SPLIT_PATTERN = re.compile(
    r"(?:[.;!?]+|\b(?:pero|sin\s+embargo|aunque|eso\s+si|en\s+cambio|igual\s+ahora|ahora\s+si|"
    r"ultimamente|hace\s+poco|de\s+repente)\b)",
    re.IGNORECASE,
)

# Normalización fonética/ortográfica común en notas APS chilenas
APS_TYPO_NORMALIZATIONS: List[Tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bkaleta\b", re.IGNORECASE), "caleta"),
    (re.compile(r"\bpika\b", re.IGNORECASE), "pica"),
    (re.compile(r"\bpikazon\b", re.IGNORECASE), "picazon"),
    (re.compile(r"\bsangraoo+\b", re.IGNORECASE), "sangro"),
    (re.compile(r"\bporotito\b", re.IGNORECASE), "poroto"),
    (re.compile(r"\bachiko\b", re.IGNORECASE), "achico"),
    (re.compile(r"\bharto+\b", re.IGNORECASE), "harto"),
    (re.compile(r"\barto+\b", re.IGNORECASE), "harto"),
]

BENIGN_CHRONICITY_PATTERN = re.compile(
    r"\b(?:igualito\s+hace\s+(?:mil\s+anos|anos|tiempo)|de\s+toda\s+la\s+vida(?:\s+igual)?|"
    r"ni\s+un\s+brillo|cero\s+(?:cambio|atado|drama)|ni\s+se\s+mueve|siempre\s+igual(?:ito)?)\b",
    re.IGNORECASE,
)

SHRINKING_REASSURANCE_PATTERN = re.compile(
    r"\b(?:se\s+(?:me\s+)?(?:achico|chupo|borro|esta\s+borrando|esta\s+sanando|esta\s+yendo)|"
    r"desapareciendo\s+solit[oa]|creo\s+que\s+se\s+(?:sano|curo))\b",
    re.IGNORECASE,
)

PATIENT_CLAIMS_NO_CHANGE_PATTERN = re.compile(
    r"\b(?:esta\s+igual(?:ito)?|no\s+ha\s+crecido|igual\s+que\s+siempre|sin\s+cambios|"
    r"ni\s+ha\s+cambiado|ni\s+se\s+mueve)\b",
    re.IGNORECASE,
)


def _strip_accents(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch)).lower()


def _normalize_aps_text(text: str) -> str:
    norm = _strip_accents(text)
    for pat, repl in APS_TYPO_NORMALIZATIONS:
        norm = pat.sub(repl, norm)
    return norm


# Reglas clínicas y modismos chilenos (normalizados sin tildes)
# Cada entrada: (criterion_key, medical_term, category, points, regex)
ANAMNESIS_RULES: List[Tuple[str, str, Literal["major", "minor", "risk_factor"], int, re.Pattern[str]]] = [
    (
        "bleeding_oozing_crust",
        "Sangrado, exudación o formación de costra (Glasgow Menor)",
        "minor",
        1,
        re.compile(
            r"\b(?:me\s+)?(?:sangr[oa]|sangro|sangraba|sangrando|sangrado|bota\s+(?:aguita|agua|liquido|sangre|pus)|"
            r"manch[oa]\s+(?:la\s+)?(?:polera|sabana|almohada|camisa|ropa)|"
            r"(?:cuerito|pelotita|granito)\s+que\s+(?:sangra|no\s+cierra)|"
            r"supura(?:ndo)?|exuda(?:cion|do)?|ulcera(?:do|cion)?|costr(?:a|oso|ita)|"
            r"se\s+(?:me\s+)?(?:rompe|partio|abrio)|herida\s+que\s+no\s+(?:sana|cicatriza|cierra))\b",
            re.IGNORECASE,
        ),
    ),
    (
        "sensory_pruritus_pain",
        "Prurito, ardor o alteración sensorial lesional (Glasgow Menor)",
        "minor",
        1,
        re.compile(
            r"\b(?:(?:me\s+|le\s+)?pic(?:a|aba)(?:\s+(?:caleta|harto|mucho|ene|bastante|demasiado|un\s+kilo|"
            r"mas\s+que\s+la\s+cresta|como\s+condenado))?|"
            r"picazon|picor|comezon|prurito|(?:me\s+|le\s+)?ard(?:e|ia)|ardor|"
            r"(?:me\s+|le\s+)?(?:duele|dolia)|dolor(?:oso)?|(?:me\s+|le\s+)?(?:pincha|tira|molesta)(?:\s+caleta)?|"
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
            r"(?:tamano\s+de|como|porte\s+de)\s+(?:una?\s+)?(?:moneda|arveja|poroto|lenteja\s+grande|borrador)|"
            r"crecio\s+(?:caleta|harto|mucho|de\s+la\s+nada|al\s+tiro))\b",
            re.IGNORECASE,
        ),
    ),
    (
        "reported_color_change",
        "Alteración cromática o policromía referida por el paciente (Glasgow Mayor)",
        "major",
        2,
        re.compile(
            r"\b(?:se\s+(?:me\s+|le\s+)?puso\s+(?:negro|negruzco|oscuro|morado|azulado|raro|feo|bicolor|manchado|de\s+dos\s+colores)|"
            r"cambio\s+de\s+color|varios\s+colores|mancha[s]?\s+negra[s]?|oscurecio|"
            r"(?:cototo|pelotita|lunar\s+carnoso)\s+(?:negro|negra|oscuro|oscura)|"
            r"aclaro\s+(?:al\s+medio|en\s+el\s+centro)|desaparecio\s+un\s+pedazo)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "acral_ungual_notes",
        "Localización acral o subungueal referida en anamnesis (alto riesgo melanoma acral)",
        "risk_factor",
        0,
        re.compile(
            r"\b(?:debajo\s+de\s+la\s+una|bajo\s+la\s+una|planta\s+del\s+pie|palma\s+de\s+la\s+mano|entre\s+los\s+dedos)\b",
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

    norm_text = _normalize_aps_text(raw)
    clauses = [c.strip() for c in CLAUSE_SPLIT_PATTERN.split(norm_text) if c and c.strip()]
    if not clauses:
        clauses = [norm_text]

    findings: List[ClinicalSymptomFinding] = []
    seen_keys: Dict[str, bool] = {}
    normalized_labels: List[str] = []
    negated_excluded: List[str] = []
    benign_notes: List[str] = []
    prior_excision = False

    for bmatch in BENIGN_CHRONICITY_PATTERN.finditer(norm_text):
        benign_notes.append(bmatch.group(0).strip())

    for key, med_term, category, points, pattern in ANAMNESIS_RULES:
        if key in seen_keys:
            continue
        for clause in clauses:
            matched_in_clause = False
            for match in pattern.finditer(clause):
                before = clause[max(0, match.start() - 48):match.start()]
                if NEGATION_BEFORE.search(before):
                    neg_phrase = match.group(0).strip()
                    if neg_phrase and neg_phrase not in negated_excluded:
                        negated_excluded.append(neg_phrase)
                    continue
                phrase = match.group(0).strip()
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
                    if med_term not in high_risk_flags:
                        high_risk_flags.append(med_term)
                if key == "prior_excision":
                    prior_excision = True
                matched_in_clause = True
                break
            if matched_in_clause:
                break

    total_pts = sum(f.glasgow_points for f in findings)
    return AnamnesisAnalysis(
        raw_notes_present=True,
        findings=findings,
        glasgow_anamnesis_points=total_pts,
        chilean_expressions_normalized=normalized_labels,
        negated_symptoms_excluded=negated_excluded,
        benign_stability_notes=benign_notes,
        contradiction_alerts=[],
        high_risk_context_flags=high_risk_flags,
        prior_excision_reported=prior_excision,
    )


def detect_clinical_contradictions(
    metrics: Dict[str, Any],
    patient_notes: str = "",
    anamnesis: Optional[AnamnesisAnalysis] = None,
) -> List[str]:
    """
    Detecta contradicciones críticas entre la percepción subjetiva del paciente y la morfometría objetiva:
      1) Falsa tranquilidad ante regresión tumoral ('se achicó solito / está sanando' con ΔÁrea <= -20%).
      2) Anosognosia / subestimación de crecimiento ('está igualito' con ΔÁrea > +20% o circularidad < 0.60).
    """
    raw = (patient_notes or "").strip()
    if not raw:
        return []
    norm = _normalize_aps_text(raw)
    delta_area = float(metrics.get("delta_area_percent", 0.0))
    circ_2 = float(metrics.get("control_2_circularity", 1.0))
    area_2 = float(metrics.get("control_2_area", 0.0))

    alerts: List[str] = []
    if delta_area <= -20.0 and SHRINKING_REASSURANCE_PATTERN.search(norm):
        if not (anamnesis and anamnesis.prior_excision_reported):
            alerts.append(
                f"Contradicción clínica crítica: paciente interpreta reducción ({delta_area}%) como "
                "curación benigna, pero una regresión espontánea >=20% puede indicar fenómeno de regresión "
                "tumoral inmunológica con alto riesgo de melanoma."
            )

    if (delta_area > 20.0 or (area_2 > 0.0 and circ_2 < 0.60)) and PATIENT_CLAIMS_NO_CHANGE_PATTERN.search(norm):
        alerts.append(
            f"Discrepancia paciente vs. morfometría: paciente refiere estabilidad subjetiva, pero "
            f"la medición objetiva muestra evolución de alto riesgo (Δ Área {delta_area}%, circularidad {circ_2})."
        )

    if anamnesis is not None:
        anamnesis.contradiction_alerts = alerts
    return alerts
