import logging
from typing import Dict, Any, Tuple, List, Optional
from ifc_analyzer.parsers.ifc_wrapper import IFCModelWrapper
from ifc_analyzer.models.properties import MaterialInfoModel

logger = logging.getLogger(__name__)

def extract_element_properties(
    express_id: int,
    wrapper: IFCModelWrapper
) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, float], MaterialInfoModel]:
    """
    Extracts property sets, quantities, and materials associated with an element.
    Returns (psets_dict, quantities_dict, MaterialInfoModel)
    """
    psets_dict: Dict[str, Dict[str, Any]] = {}
    quantities_dict: Dict[str, float] = {}
    material_info = MaterialInfoModel()

    if wrapper.is_ifcopenshell:
        elem = wrapper.get_by_id(express_id)
        if elem:
            # Psets
            if hasattr(elem, 'IsDefinedBy'):
                for rel in getattr(elem, 'IsDefinedBy', []):
                    rel_def = getattr(rel, 'RelatingPropertyDefinition', None)
                    if rel_def:
                        _parse_pset_ifcopenshell(rel_def, psets_dict, quantities_dict)
            # Materials
            if hasattr(elem, 'HasAssociations'):
                for rel in getattr(elem, 'HasAssociations', []):
                    mat_select = getattr(rel, 'RelatingMaterial', None)
                    if mat_select:
                        _parse_material_ifcopenshell(mat_select, material_info)
    else:
        # Native StepEntity Parsing
        rel_defs = wrapper.get_by_type("IFCRELDEFINESBYPROPERTIES")
        for rel in rel_defs:
            args = rel.get_args()
            # RelatingPropertyDefinition is param 5 (#pset_id), RelatedObjects is param 4 (#elem_ids)
            if len(args) > 5:
                related_objs = args[4]
                pset_ref = args[5]
                
                # Check if our express_id is in related_objs list or single id
                is_related = False
                if isinstance(related_objs, list) and express_id in related_objs:
                    is_related = True
                elif isinstance(related_objs, int) and related_objs == express_id:
                    is_related = True
                    
                if is_related and isinstance(pset_ref, int):
                    pset_ent = wrapper.step_parser.get_by_id(pset_ref)
                    if pset_ent:
                        _parse_pset_native(pset_ent, wrapper, psets_dict, quantities_dict)

        # Materials
        rel_mats = wrapper.get_by_type("IFCRELASSOCIATESMATERIAL")
        for rel in rel_mats:
            args = rel.get_args()
            if len(args) > 5:
                related_objs = args[4]
                mat_ref = args[5]
                is_related = False
                if isinstance(related_objs, list) and express_id in related_objs:
                    is_related = True
                elif isinstance(related_objs, int) and related_objs == express_id:
                    is_related = True
                    
                if is_related and isinstance(mat_ref, int):
                    mat_ent = wrapper.step_parser.get_by_id(mat_ref)
                    if mat_ent:
                        _parse_material_native(mat_ent, wrapper, material_info)

    return psets_dict, quantities_dict, material_info


def _parse_pset_native(
    pset_ent: Any,
    wrapper: IFCModelWrapper,
    psets_dict: Dict[str, Dict[str, Any]],
    quantities_dict: Dict[str, float]
):
    p_args = pset_ent.get_args()
    pset_name = p_args[2] if len(p_args) > 2 and isinstance(p_args[2], str) else pset_ent.entity_type
    props_list = p_args[4] if len(p_args) > 4 and isinstance(p_args[4], list) else []

    props_dict = {}
    for p_ref in props_list:
        if isinstance(p_ref, int):
            prop_ent = wrapper.step_parser.get_by_id(p_ref)
            if prop_ent:
                v_args = prop_ent.get_args()
                if len(v_args) >= 3:
                    prop_name = str(v_args[0])
                    prop_val = v_args[2]
                    props_dict[prop_name] = prop_val
                    if isinstance(prop_val, (int, float)):
                        quantities_dict[prop_name] = float(prop_val)

    psets_dict[pset_name] = props_dict


def _parse_material_native(mat_ent: Any, wrapper: IFCModelWrapper, mat_info: MaterialInfoModel):
    m_args = mat_ent.get_args()
    if m_args and len(m_args) > 0:
        mat_info.name = str(m_args[0])
        mat_name_upper = mat_info.name.upper()
        if "CONC" in mat_name_upper or "CONCRETO" in mat_name_upper or "C30" in mat_name_upper or "C25" in mat_name_upper:
            mat_info.category = "CONCRETE"
        elif "STEEL" in mat_name_upper or "AÇO" in mat_name_upper or "CA50" in mat_name_upper:
            mat_info.category = "STEEL"
        elif "TIMBER" in mat_name_upper or "MADEIRA" in mat_name_upper:
            mat_info.category = "TIMBER"


def _parse_pset_ifcopenshell(rel_def: Any, psets_dict: Dict[str, Dict[str, Any]], quantities_dict: Dict[str, float]):
    if rel_def.is_a('IfcPropertySet'):
        name = rel_def.Name
        props = {}
        for p in getattr(rel_def, 'HasProperties', []):
            if p.is_a('IfcPropertySingleValue'):
                p_val = p.NominalValue.wrappedValue if p.NominalValue else None
                props[p.Name] = p_val
                if isinstance(p_val, (int, float)):
                    quantities_dict[p.Name] = float(p_val)
        psets_dict[name] = props


def _parse_material_ifcopenshell(mat_select: Any, mat_info: MaterialInfoModel):
    if mat_select.is_a('IfcMaterial'):
        mat_info.name = mat_select.Name
    elif mat_select.is_a('IfcMaterialLayerSetUsage'):
        mat_info.name = mat_select.ForLayerSet.LayerSetName if mat_select.ForLayerSet else "LayerSet"
