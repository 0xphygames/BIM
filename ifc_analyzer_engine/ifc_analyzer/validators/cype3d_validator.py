from typing import List
from ifc_analyzer.models.element import BIMElementModel
from ifc_analyzer.models.report import IncompatibilityIssueModel, IncompatibilitySeverity

def validate_cype3d_compatibility(
    elements: List[BIMElementModel]
) -> List[IncompatibilityIssueModel]:
    """
    Validates IFC file elements against CYPE 3D 'Introdução Automática IFC' importer rules.
    """
    issues: List[IncompatibilityIssueModel] = []
    
    # Check if file has any structural analytical members
    has_analytical = any(e.is_analytical for e in elements)
    if not has_analytical:
        issues.append(IncompatibilityIssueModel(
            issue_code="CYPE3D_NO_ANALYTICAL_MODEL",
            severity=IncompatibilitySeverity.WARNING,
            target_software="CYPE 3D",
            description="O arquivo IFC contém apenas o modelo físico 3D e não possui modelo de análise estrutural (IfcStructuralAnalysisModel / IfcStructuralCurveMember).",
            impact="Ficheiros IFC que apenas dispõem do modelo físico podem ter limitações na introdução automática direta de barras no CYPE 3D.",
            corrective_action="Garantir exportação do modelo analítico de eixos no software BIM ou usar introdução por barras de extrusão."
        ))

    for elem in elements:
        gid = elem.global_id
        name = elem.name or f"Elem #{elem.express_id}"
        cls = elem.ifc_class
        geom = elem.geometry

        # Section profile missing
        if cls in ("IFCCOLUMN", "IFCBEAM") and not geom.section_profile:
            issues.append(IncompatibilityIssueModel(
                issue_code="CYPE3D_PROFILE_MAPPING_MISSING",
                severity=IncompatibilitySeverity.INFO,
                target_software="CYPE 3D",
                element_global_id=gid,
                element_name=name,
                ifc_class=cls,
                description=f"Elemento {cls} '{name}' sem perfil de seção padronizado.",
                impact="Exigirá atribuição manual de perfil no assistente de importação do CYPE 3D.",
                corrective_action="Incluir PropertySets com dimensões (b1, h1) ou perfis cadastrados no IFC."
            ))

    return issues
