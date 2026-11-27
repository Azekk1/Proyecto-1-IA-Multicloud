"""
Motor determinista de Triage Clínico Dermatológico — DermaGuard AI.
Única fuente de verdad (Single Source of Truth) alineada al protocolo oficial:
PROT-DERMA-2026-V2 (docs/protocolo_triage_urgencia_dermatologia.md).
"""

from typing import Any, Dict, List, Literal

from pydantic import BaseModel, Field

PROTOCOL_VERSION = "PROT-DERMA-2026-V2"


class TriageAssessment(BaseModel):
    level_number: int = Field(..., ge=1, le=4)
    level_code: str
    color: Literal["red", "orange", "yellow", "green"]
    priority_label: str
    max_response_time: str
    summary: str
    recommended_action: str
    triggered_rules: List[str] = Field(default_factory=list)
    protocol_version: str = PROTOCOL_VERSION


def evaluate_clinical_triage(metrics: Dict[str, Any]) -> TriageAssessment:
    """
    Evalúa los parámetros morfométricos diferenciales conforme a PROT-DERMA-2026-V2:
      - Nivel 1 (Rojo, <= 48-72h):
          * Expansión rápida: delta_area_percent > +20%
          * Regresión tumoral espontánea: delta_area_percent <= -30%
          * Caída severa de circularidad: delta_circularity < -0.08 (con lesión visible)
          * Atipia perimetral severa: control_2_circularity < 0.60 (con lesión visible)
      - Nivel 2 (Naranjo, <= 15 días hábiles):
          * Variación moderada de área: +5% < delta_area_percent <= +20%
          * Reducción moderada no explicada: -30% < delta_area_percent < -5%
          * Circularidad moderadamente irregular: 0.60 <= control_2_circularity <= 0.72
      - Nivel 3 (Amarillo, <= 30 días):
          * Variación limítrofe de área: +3% < delta_area_percent <= +5%
      - Nivel 4 (Verde, Seguimiento Anual):
          * Estabilidad benigna: -5% <= delta_area_percent <= +3% y circularidad > 0.72
    """
    delta_area = float(metrics.get("delta_area_percent", 0.0))
    delta_circ = float(metrics.get("delta_circularity", 0.0))
    area_1 = float(metrics.get("control_1_area", 0.0))
    area_2 = float(metrics.get("control_2_area", 0.0))
    circ_2 = float(metrics.get("control_2_circularity", 0.0))

    has_visible_lesion_2 = area_2 > 0.0

    # --- NIVEL 1: ROJO (SOSPECHA ALTA / URGENCIA <= 48-72 HORAS) ---
    n1_rules: List[str] = []
    if delta_area <= -30.0:
        n1_rules.append(
            f"Regresión tumoral espontánea (Δ Área {delta_area}% <= -30%)"
        )
    if delta_area > 20.0:
        n1_rules.append(
            f"Expansión dimensional acelerada ABCDE (Δ Área +{delta_area}% > +20%)"
        )
    if has_visible_lesion_2 and delta_circ < -0.08:
        n1_rules.append(
            f"Caída severa de circularidad (Δ Circularidad {delta_circ} < -0.08)"
        )
    if has_visible_lesion_2 and circ_2 < 0.60:
        n1_rules.append(
            f"Atipia estructural perimetral severa (Circularidad actual {circ_2} < 0.60)"
        )
    # Caso especial: lesión nueva que no existía en control basal
    if area_1 == 0.0 and area_2 > 0.0:
        n1_rules.append("Aparición de lesión pigmentada de novo en control actual")

    if n1_rules:
        if delta_area <= -30.0:
            summary = (
                "Reducción significativa de superficie compatible con fenómeno de "
                "regresión tumoral; no debe interpretarse como curación benigna."
            )
            action = (
                "Evaluación oncológica urgente, búsqueda de velo azul-blanquecino, "
                "palpación ganglionar y biopsia escisional"
            )
        else:
            summary = (
                "Hallazgos morfométricos de alto riesgo (expansión >20% o atipia "
                "geométrica severa) compatibles con sospecha de melanoma."
            )
            action = (
                "Derivación urgente a dermatoscopia digital confirmatoria y "
                "biopsia escisional con margen de 2 mm a 5 mm"
            )

        return TriageAssessment(
            level_number=1,
            level_code="NIVEL 1 (ROJO)",
            color="red",
            priority_label="Nivel 1 (Rojo) — Prioridad Alta / Urgencia (<= 48–72 h)",
            max_response_time="<= 48 a 72 horas",
            summary=summary,
            recommended_action=action,
            triggered_rules=n1_rules,
        )

    # --- NIVEL 2: NARANJO (ATIPIA MODERADA / NEVO DISPLÁSICO <= 15 DÍAS HÁBILES) ---
    n2_rules: List[str] = []
    if 5.0 < delta_area <= 20.0:
        n2_rules.append(
            f"Crecimiento dimensional moderado (Δ Área +{delta_area}%, rango +5% a +20%)"
        )
    if -30.0 < delta_area < -5.0:
        n2_rules.append(
            f"Reducción dimensional moderada (Δ Área {delta_area}%, rango -5% a -30%)"
        )
    if has_visible_lesion_2 and 0.60 <= circ_2 <= 0.72:
        n2_rules.append(
            f"Bordes levemente irregulares / atipia moderada (Circularidad {circ_2} en [0.60, 0.72])"
        )

    if n2_rules:
        return TriageAssessment(
            level_number=2,
            level_code="NIVEL 2 (NARANJO)",
            color="orange",
            priority_label="Nivel 2 (Naranjo) — Atipia Estructural Moderada (<= 15 días hábiles)",
            max_response_time="<= 15 días hábiles",
            summary=(
                "Variación dimensional o irregularidad perimetral moderada "
                "compatible con nevo displásico o lesión en evolución activa."
            ),
            recommended_action=(
                "Mapeo corporal total con dermatoscopia digital de seguimiento "
                "estrecho y evaluación por dermatólogo oncólogo"
            ),
            triggered_rules=n2_rules,
        )

    # --- NIVEL 3: AMARILLO (LESIÓN LÍMITE / SEGUIMIENTO VIGILADO <= 30 DÍAS) ---
    n3_rules: List[str] = []
    if 3.0 < delta_area <= 5.0:
        n3_rules.append(
            f"Variación limítrofe de superficie (Δ Área +{delta_area}%, rango +3% a +5%)"
        )

    if n3_rules:
        return TriageAssessment(
            level_number=3,
            level_code="NIVEL 3 (AMARILLO)",
            color="yellow",
            priority_label="Nivel 3 (Amarillo) — Lesión Límite / Control Adelantado (<= 30 días)",
            max_response_time="<= 30 días",
            summary=(
                "Variación limítrofe de superficie que amerita control comparativo "
                "adelantado para descartar progresión temprana."
            ),
            recommended_action="Control fotográfico dermatoscópico comparativo seriado en <= 30 días",
            triggered_rules=n3_rules,
        )

    # --- NIVEL 4: VERDE (ESTABILIDAD BENIGNA / SEGUIMIENTO ANUAL) ---
    return TriageAssessment(
        level_number=4,
        level_code="NIVEL 4 (VERDE)",
        color="green",
        priority_label="Nivel 4 (Verde) — Estabilidad Benigna / Seguimiento Habitual",
        max_response_time="Seguimiento Anual",
        summary=(
            "Parámetros dimensionales (-5% a +3%) y simetría perimetral "
            "(circularidad > 0.72) dentro de rangos de estabilidad biológica."
        ),
        recommended_action=(
            "Alta telemédica transitoria con autoexamen mensual, fotoprotección "
            "y control fotográfico anual"
        ),
        triggered_rules=["Estabilidad morfométrica y dimensional dentro de rangos benignos"],
    )
