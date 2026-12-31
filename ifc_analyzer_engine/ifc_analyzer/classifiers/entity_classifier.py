import re
from typing import Dict, Any, Tuple
from ifc_analyzer.models.geometry import GeometryInfoModel
from ifc_analyzer.models.properties import MaterialInfoModel

STRUCTURAL_CLASSES = {"IFCCOLUMN", "IFCBEAM", "IFCSLAB", "IFCFOOTING", "IFCWALL", "IFCROOF"}
PROXY_CLASSES = {"IFCBUILDINGELEMENTPROXY", "IFCPROXY", "IFCMEMBER", "IFCPLATE", "IFCDISCRETEACCESSORY"}
ANALYTICAL_CLASSES = {"IFCSTRUCTURALANALYSISMODEL", "IFCSTRUCTURALCURVEMEMBER", "IFCSTRUCTURALSURFACEMEMBER", "IFCSTRUCTURALPOINTCONNECTION"}
REINFORCEMENT_CLASSES = {"IFCREINFORCINGBAR", "IFCREINFORCINGMESH", "IFCTENDON"}

def classify_entity(
    ifc_class: str,
    name: str,
    object_type: str,
    geometry: GeometryInfoModel,
    psets_dict: Dict[str, Dict[str, Any]]
) -> Tuple[str, bool, bool, bool, float]:
    """
    Classifies an entity and computes a confidence score.
    Returns (classified_type, is_proxy, is_analytical, is_reinforcement, confidence_score)
    """
    cls_upper = ifc_class.upper()
    name_upper = (name or "").upper()
    type_upper = (object_type or "").upper()
    
    is_proxy = cls_upper in PROXY_CLASSES
    is_analytical = cls_upper in ANALYTICAL_CLASSES
    is_reinforcement = cls_upper in REINFORCEMENT_CLASSES or "REINFORCING" in cls_upper
    
    classified_type = "UNKNOWN"
    base_confidence = 0.5
    
    if cls_upper == "IFCCOLUMN":
        classified_type = "COLUMN"
        base_confidence = 0.90
    elif cls_upper == "IFCBEAM":
        classified_type = "BEAM"
        base_confidence = 0.90
    elif cls_upper == "IFCSLAB" or cls_upper == "IFCROOF":
        classified_type = "SLAB"
        base_confidence = 0.90
    elif cls_upper == "IFCFOOTING":
        classified_type = "FOOTING"
        base_confidence = 0.90
    elif cls_upper == "IFCWALL":
        classified_type = "WALL"
        base_confidence = 0.90
    elif is_reinforcement:
        classified_type = "REINFORCEMENT"
        base_confidence = 1.0
    elif is_analytical:
        classified_type = "ANALYTICAL_MEMBER"
        base_confidence = 0.95
    elif is_proxy:
        # Check if proxy can be inferred from name or Psets
        inferred, conf_bump = _infer_proxy_type(name_upper, type_upper, psets_dict)
        if inferred:
            classified_type = inferred
            base_confidence = 0.40 + conf_bump
        else:
            classified_type = "PROXY"
            base_confidence = 0.40
    else:
        classified_type = "GENERIC_OBJECT"
        base_confidence = 0.50

    # Geometry modifiers
    if geometry.is_extruded:
        base_confidence += 0.10
    elif geometry.is_brep:
        base_confidence -= 0.15  # Penalty for Brep (not parametric)

    # PropertySets modifiers
    if "Pset_TQS_Geometria" in psets_dict or "Pset_BeamCommon" in psets_dict or "Pset_ColumnCommon" in psets_dict:
        base_confidence += 0.05

    # Clamp confidence score between 0.0 and 1.0
    confidence_score = round(max(0.0, min(1.0, base_confidence)), 2)
    return classified_type, is_proxy, is_analytical, is_reinforcement, confidence_score


def _infer_proxy_type(name: str, object_type: str, psets: Dict[str, Dict[str, Any]]) -> Tuple[str, float]:
    """Infers structural category from name/Psets when element is exported as IfcBuildingElementProxy."""
    combined = f"{name} {object_type}".upper()
    
    # Check TQS Psets
    tqs_padrao = psets.get("Pset_TQS_Padrao", {})
    tqs_tipo = str(tqs_padrao.get("Tipo", "")).upper()
    if "PILAR" in tqs_tipo or "PILARES" in tqs_tipo:
        return "COLUMN", 0.35
    elif "VIGA" in tqs_tipo or "VIGAS" in tqs_tipo:
        return "BEAM", 0.35
    elif "LAJE" in tqs_tipo or "LAJES" in tqs_tipo:
        return "SLAB", 0.35

    if re.search(r'\b(PILAR|COLUMN|COL|P\d+)\b', combined):
        return "COLUMN", 0.30
    if re.search(r'\b(VIGA|BEAM|V\d+)\b', combined):
        return "BEAM", 0.30
    if re.search(r'\b(LAJE|SLAB|FORJADO|L\d+)\b', combined):
        return "SLAB", 0.30
    if re.search(r'\b(SAPATA|FOOTING|BLOCO)\b', combined):
        return "FOOTING", 0.30
    if re.search(r'\b(PAREDE|WALL|MURO)\b', combined):
        return "WALL", 0.30
        
    return "", 0.0
