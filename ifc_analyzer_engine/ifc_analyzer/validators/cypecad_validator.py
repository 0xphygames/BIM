from typing import List, Dict, Any
from ifc_analyzer.models.element import BIMElementModel
from ifc_analyzer.models.report import IncompatibilityIssueModel, IncompatibilitySeverity
from ifc_analyzer.models.base import GeometryRepresentationType

def validate_cypecad_compatibility(
    elements: List[BIMElementModel],
    coordinate_offset_m: float
) -> List[IncompatibilityIssueModel]:
    """
    Validates IFC file elements against CYPECAD 'Introdução Automática IFC' importer rules.
    Based on technical specification: TQS <-> CYPECAD OpenBIM interoperability requirements.
    """
    issues: List[IncompatibilityIssueModel] = []

    # 1. Coordinate Offset Rule
    if coordinate_offset_m > 1000.0:
        issues.append(IncompatibilityIssueModel(
            issue_code="CYPECAD_COORD_OFFSET",
            severity=IncompatibilitySeverity.WARNING,
            target_software="CYPECAD",
            description=f"Modelo com coordenadas distantes da origem cartesiana ({round(coordinate_offset_m, 1)}m > 1000m).",
            impact="O assistente do CYPECAD pode corromper a geometria ou posicionar a estrutura fora da área de trabalho.",
            corrective_action="Aplicar 'Transformação geométrica' na exportação do TQS para alinhar origem em (0,0,0)."
        ))

    for elem in elements:
        gid = elem.global_id
        name = elem.name or f"Elem #{elem.express_id}"
        cls = elem.ifc_class
        geom = elem.geometry

        # 2. Brep / FacetedBrep Geometry Rule
        if cls in ("IFCCOLUMN", "IFCBEAM", "IFCSLAB", "IFCFOOTING", "IFCWALL") and geom.is_brep:
            issues.append(IncompatibilityIssueModel(
                issue_code="CYPECAD_BREP_GEOMETRY",
                severity=IncompatibilitySeverity.CRITICAL,
                target_software="CYPECAD",
                element_global_id=gid,
                element_name=name,
                ifc_class=cls,
                description=f"Elemento {cls} '{name}' exportado com representação de superfície B-Rep ({geom.ifc_shape_entity}).",
                impact="O CYPECAD é incapaz de inferir a seção transversal e a diretriz analítica, descartando o elemento ou importando como objeto 3D genérico sem cálculo.",
                corrective_action="No TQS, desmarcar 'Superfície de contorno' e habilitar 'Base de sólidos extrudados no sistema local' ou usar preset Archicad 14+."
            ))

        # 3. Generic Proxy Entity Rule
        if elem.is_proxy:
            issues.append(IncompatibilityIssueModel(
                issue_code="CYPECAD_PROXY_ENTITY",
                severity=IncompatibilitySeverity.WARNING,
                target_software="CYPECAD",
                element_global_id=gid,
                element_name=name,
                ifc_class=cls,
                description=f"Elemento estrutural exportado como entidade genérica '{cls}'.",
                impact="O CYPECAD ignora o elemento na criação automática da fôrma de vigas/pilares nativos.",
                corrective_action="Ajustar o mapeamento semântico no software emissor para exportar como classe nativa IFC (IfcColumn, IfcBeam, IfcSlab)."
            ))

        # 4. Curved Beams without Discretization
        if cls == "IFCBEAM" and geom.is_curved:
            issues.append(IncompatibilityIssueModel(
                issue_code="CYPECAD_CURVED_BEAM",
                severity=IncompatibilitySeverity.CRITICAL,
                target_software="CYPECAD",
                element_global_id=gid,
                element_name=name,
                ifc_class=cls,
                description=f"Viga em arco/curva '{name}' sem discretização poligonal.",
                impact="Travamento do leitor de contornos do CYPECAD e rompimento do perímetro das lajes adjacentes.",
                corrective_action="Ativar a opção 'Vigas em arco são discretizadas em segmentos' no exportador do TQS."
            ))

        # 5. 3D Reinforcement Bar Bloat
        if elem.is_reinforcement or cls == "IFCREINFORCINGBAR":
            issues.append(IncompatibilityIssueModel(
                issue_code="CYPECAD_REINFORCEMENT_BLOAT",
                severity=IncompatibilitySeverity.CRITICAL,
                target_software="CYPECAD",
                element_global_id=gid,
                element_name=name,
                ifc_class=cls,
                description="Presença de armaduras 3D detalhadas (IfcReinforcingBar) no arquivo IFC.",
                impact="Sobrecarga severa e travamento do assistente de Introdução Automática do CYPECAD devido ao alto volume de objetos.",
                corrective_action="Desativar a exportação de armaduras 3D na janela de parâmetros IFC do TQS / Eberick."
            ))

    return issues
