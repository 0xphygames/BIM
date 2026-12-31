from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any


ALLOWED_TARGETS = {
    "IfcColumn",
    "IfcBeam",
    "IfcSlab",
    "IfcFooting",
    "IfcWall",
    "IfcWallStandardCase",
    "IfcRoof",
}


@dataclass(slots=True)
class Classification:
    target_ifc_class: str | None
    confidence: float
    reasons: list[str] = field(default_factory=list)
    predefined_type: str | None = None
    is_manual: bool = False


def _safe_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (str, int, float, bool)):
        return str(value)
    return ""


def _collect_text(element: Any) -> str:
    parts: list[str] = []
    for attr in ("Name", "Description", "ObjectType", "Tag", "ElementType"):
        parts.append(_safe_text(getattr(element, attr, None)))
    try:
        import ifcopenshell.util.element
        psets = ifcopenshell.util.element.get_psets(element)
        for pset_name, props in psets.items():
            parts.append(str(pset_name))
            if isinstance(props, dict):
                for key, value in props.items():
                    if key == "id":
                        continue
                    parts.append(str(key))
                    parts.append(_safe_text(value))
    except Exception:
        pass
    return " ".join(p for p in parts if p).casefold()


def classify_product(element: Any, overrides: dict[str, Any] | None = None, rules: list[dict[str, Any]] | None = None) -> Classification:
    """Classify conservatively. Ambiguous short tags do not trigger automatic reassignment."""
    gid = getattr(element, "GlobalId", None) or ""
    overrides = overrides or {}
    manual = overrides.get(gid)
    if manual:
        target = manual.get("target_ifc_class")
        if target not in ALLOWED_TARGETS:
            raise ValueError(f"Override inválido para {gid}: {target!r}. Permitidos: {sorted(ALLOWED_TARGETS)}")
        note = manual.get("notes")
        reasons = ["Classificação definida explicitamente pelo usuário no arquivo de mapeamento."]
        if note:
            reasons.append(str(note))
        return Classification(
            target_ifc_class=target,
            confidence=1.0,
            reasons=reasons,
            predefined_type=manual.get("predefined_type"),
            is_manual=True,
        )

    source_class = element.is_a()
    direct = {
        "IfcColumn": "IfcColumn",
        "IfcBeam": "IfcBeam",
        "IfcSlab": "IfcSlab",
        "IfcFooting": "IfcFooting",
        "IfcWall": "IfcWall",
        "IfcWallStandardCase": "IfcWallStandardCase",
        "IfcRoof": "IfcRoof",
    }
    if source_class in direct:
        predefined = None
        if source_class == "IfcFooting":
            predefined = getattr(element, "PredefinedType", None)
            if not predefined:
                direct_text = _collect_text(element)
                if re.search(r"\b(viga(?:s)? de fundacao|viga(?:s)? de fundação|baldrame|footing beam)\b", direct_text, re.IGNORECASE):
                    predefined = "FOOTING_BEAM"
                elif re.search(r"\b(sapata(?:s)?|pad footing)\b", direct_text, re.IGNORECASE):
                    predefined = "PAD_FOOTING"
                else:
                    predefined = "NOTDEFINED"
        if source_class == "IfcBeam":
            source_text = _collect_text(element)
            if re.search(r"\b(viga(?:s)? de fundacao|viga(?:s)? de fundação|baldrame|footing beam)\b", source_text, re.IGNORECASE):
                return Classification(
                    "IfcFooting", 0.96,
                    ["IfcBeam identificado explicitamente como viga de fundação/baldrame; mapeado para IfcFooting FOOTING_BEAM."],
                    "FOOTING_BEAM",
                )
        return Classification(direct[source_class], 1.0, [f"Classe IFC de origem já reconhecida: {source_class}."], predefined)

    if source_class != "IfcBuildingElementProxy":
        return Classification(None, 0.0, [f"Classe {source_class} não faz parte do escopo físico inicial do conversor."])

    text = _collect_text(element)
    # Project-specific regex rules are evaluated before built-in conventions.
    for rule in rules or []:
        if rule.get("ifc_class") and rule["ifc_class"] != source_class:
            continue
        pattern = rule.get("regex")
        target = rule.get("target_ifc_class")
        if not pattern or target not in ALLOWED_TARGETS:
            continue
        if re.search(pattern, text, flags=re.IGNORECASE):
            score = float(rule.get("confidence", 0.98))
            if not 0.0 <= score <= 1.0:
                continue
            return Classification(
                target, score,
                [f"Regra personalizada do projeto aplicada: /{pattern}/i.", str(rule.get("reason") or "")],
                rule.get("predefined_type"),
            )

    # Long-form terms are deliberately used first. They are much safer than single-letter tags.
    rules = [
        ("IfcColumn", [r"\bpilar(?:es)?\b", r"\bcoluna(?:s)?\b", r"\bcolumn(?:s)?\b"], 0.97, None),
        ("IfcSlab", [r"\blaje(?:s)?\b", r"\bslab(?:s)?\b", r"\blosa(?:s)?\b"], 0.97, None),
        ("IfcFooting", [r"\bsapata(?:s)?\b", r"\bbloco de fundacao\b", r"\bbloco de fundação\b", r"\bfooting\b"], 0.97, "PAD_FOOTING"),
        ("IfcFooting", [r"\bviga(?:s)? de fundacao\b", r"\bviga(?:s)? de fundação\b", r"\bbaldrame\b", r"\bfooting beam\b"], 0.96, "FOOTING_BEAM"),
        ("IfcWall", [r"\bparede(?:s)?\b", r"\bmuro(?:s)?\b", r"\bwall(?:s)?\b"], 0.95, None),
        ("IfcRoof", [r"\bcobertura(?:s)?\b", r"\broof(?:s)?\b"], 0.95, None),
        ("IfcBeam", [r"\bviga(?:s)?\b", r"\bbeam(?:s)?\b"], 0.94, None),
    ]
    for target, patterns, score, predefined in rules:
        if any(re.search(pattern, text, flags=re.IGNORECASE) for pattern in patterns):
            return Classification(
                target, score,
                [f"IfcBuildingElementProxy classificado por nomenclatura/propriedades como {target}."],
                predefined,
            )

    # A label such as P12, V04, L2 or S1 by itself is ambiguous across authoring conventions.
    short_tag = re.search(r"\b(?:P|V|L|S|B)\s*[-_]?\s*\d{1,4}\b", text, re.IGNORECASE)
    reasons = ["IfcBuildingElementProxy sem classe estrutural explícita ou nome inequívoco."]
    if short_tag:
        reasons.append("Tag curta detectada, mas não utilizada para reclassificação automática por ser ambígua.")
    return Classification(None, 0.0, reasons)
