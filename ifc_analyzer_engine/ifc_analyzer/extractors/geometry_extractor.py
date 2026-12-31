import logging
import math
from typing import Dict, Any, Tuple, Optional, List
from ifc_analyzer.parsers.ifc_wrapper import IFCModelWrapper
from ifc_analyzer.models.base import GeometryRepresentationType
from ifc_analyzer.models.geometry import GeometryInfoModel, SectionProfileModel

logger = logging.getLogger(__name__)

def analyze_element_geometry(
    express_id: int,
    ifc_class: str,
    wrapper: IFCModelWrapper,
    psets_dict: Dict[str, Dict[str, Any]]
) -> Tuple[GeometryInfoModel, float]:
    """
    Analyzes geometric representations of an element.
    Returns (GeometryInfoModel, max_coordinate_offset_m)
    """
    geom = GeometryInfoModel()
    max_offset_m = 0.0

    if wrapper.is_ifcopenshell:
        elem = wrapper.get_by_id(express_id)
        if elem and hasattr(elem, 'Representation') and elem.Representation:
            rep = elem.Representation
            for item in getattr(rep, 'Representations', []):
                rep_type = str(getattr(item, 'RepresentationType', ''))
                items = getattr(item, 'Items', [])
                for it in items:
                    it_type = it.is_a()
                    _classify_shape_entity(it_type, rep_type, geom)
    else:
        # Native StepEntity Inspection
        elem_entity = wrapper.get_by_id(express_id)
        if elem_entity:
            args = elem_entity.get_args()
            # In IFC structural elements (IfcColumn, IfcBeam, IfcSlab), shape rep is usually param 5 (#6146)
            shape_rep_ref = None
            for arg in args:
                if isinstance(arg, int) and arg in wrapper.step_parser.entities:
                    target_ent = wrapper.step_parser.get_by_id(arg)
                    if target_ent and target_ent.entity_type == 'IFCPRODUCTDEFINITIONSHAPE':
                        shape_rep_ref = target_ent
                        break
            
            if shape_rep_ref:
                pd_args = shape_rep_ref.get_args()
                reps_list = pd_args[2] if len(pd_args) > 2 and isinstance(pd_args[2], list) else []
                for s_ref in reps_list:
                    if isinstance(s_ref, int):
                        s_ent = wrapper.step_parser.get_by_id(s_ref)
                        if s_ent and s_ent.entity_type == 'IFCSHAPEREPRESENTATION':
                            s_args = s_ent.get_args()
                            rep_type_str = str(s_args[2]) if len(s_args) > 2 else ""
                            items = s_args[3] if len(s_args) > 3 and isinstance(s_args[3], list) else []
                            for item_ref in items:
                                if isinstance(item_ref, int):
                                    it_ent = wrapper.step_parser.get_by_id(item_ref)
                                    if it_ent:
                                        _classify_shape_entity(it_ent.entity_type, rep_type_str, geom)

    # Check for Cartesian Points offset (Origin distance)
    # Scan associated geometry points for extreme coordinates (>1000m = 1000000mm)
    max_offset_m = _check_coordinate_offset(express_id, wrapper)

    # Profile & Section extraction (from Psets or standard IFC profiles)
    geom.section_profile = _extract_section_profile(ifc_class, psets_dict, wrapper, express_id)

    # Check openings for slabs/beams
    if ifc_class in ("IFCSLAB", "IFCBEAM", "IFCWALL"):
        _check_openings(express_id, wrapper, geom)

    return geom, max_offset_m


def _classify_shape_entity(entity_type_name: str, rep_type_str: str, geom: GeometryInfoModel):
    ent_upper = entity_type_name.upper()
    rep_upper = rep_type_str.upper()

    if "EXTRUDEDAREASOLID" in ent_upper or "SWEPTSOLID" in rep_upper:
        geom.representation_type = GeometryRepresentationType.SWEPT_SOLID
        geom.ifc_shape_entity = entity_type_name
        geom.is_extruded = True
    elif "FACETEDBREP" in ent_upper or "BREP" in rep_upper or "FACESET" in ent_upper:
        geom.representation_type = GeometryRepresentationType.BREP
        geom.ifc_shape_entity = entity_type_name
        geom.is_brep = True
    elif "FACEBASEDSURFACEMODEL" in ent_upper or "SHELLBASEDSURFACEMODEL" in ent_upper or "SURFACEMODEL" in rep_upper:
        geom.representation_type = GeometryRepresentationType.SURFACE_MODEL
        geom.ifc_shape_entity = entity_type_name
        geom.is_brep = True
    elif "TRIANGULATEDFACESET" in ent_upper or "POLYGONALFACESET" in ent_upper or "TESSELLATION" in rep_upper:
        geom.representation_type = GeometryRepresentationType.TESSELLATION
        geom.ifc_shape_entity = entity_type_name
        geom.is_tessellated = True
    elif "BOOLEANCLIPPINGRESULT" in ent_upper or "CLIPPING" in rep_upper:
        geom.has_clipping = True
        if geom.representation_type == GeometryRepresentationType.UNKNOWN:
            geom.representation_type = GeometryRepresentationType.CLIPPING

    if "COMPOSITECURVE" in ent_upper or "TRIMMEDCURVE" in ent_upper or "NURBS" in ent_upper:
        geom.is_curved = True


def _extract_section_profile(
    ifc_class: str,
    psets_dict: Dict[str, Dict[str, Any]],
    wrapper: IFCModelWrapper,
    express_id: int
) -> Optional[SectionProfileModel]:
    prof = SectionProfileModel()

    # 1. Fallback to TQS / Eberick custom Psets (Pset_TQS_Geometria, Pset_TQS_Padrao, etc.)
    tqs_geom = psets_dict.get("Pset_TQS_Geometria", {})
    if tqs_geom:
        b1 = tqs_geom.get("Dimensao_b1") or tqs_geom.get("Largura")
        h1 = tqs_geom.get("Dimensao_h1") or tqs_geom.get("Altura")
        sec_type = tqs_geom.get("Secao", "R")
        
        if b1 is not None and isinstance(b1, (int, float)):
            prof.width_mm = float(b1) * (10.0 if float(b1) < 200 else 1.0) # convert cm to mm if needed
        if h1 is not None and isinstance(h1, (int, float)):
            prof.height_mm = float(h1) * (10.0 if float(h1) < 200 else 1.0)
        prof.profile_type = "RECTANGULAR" if sec_type == "R" else str(sec_type)
        if prof.width_mm and prof.height_mm:
            prof.area_cm2 = (prof.width_mm * prof.height_mm) / 100.0
            prof.profile_name = f"b={int(prof.width_mm)}mm x h={int(prof.height_mm)}mm"
            return prof

    # 2. Extract from standard Pset_BeamCommon / Pset_ColumnCommon
    beam_common = psets_dict.get("Pset_BeamCommon", {}) or psets_dict.get("Pset_ColumnCommon", {})
    if beam_common:
        w = beam_common.get("Width") or beam_common.get("Span")
        h = beam_common.get("Height")
        if w is not None and isinstance(w, (int, float)):
            prof.width_mm = float(w)
        if h is not None and isinstance(h, (int, float)):
            prof.height_mm = float(h)
        if prof.width_mm and prof.height_mm:
            prof.profile_type = "RECTANGULAR"
            prof.profile_name = f"{int(prof.width_mm)}x{int(prof.height_mm)}"
            return prof

    return prof if prof.profile_name else None


def _check_openings(express_id: int, wrapper: IFCModelWrapper, geom: GeometryInfoModel):
    # Check IfcRelVoidsElement
    voids = wrapper.get_by_type("IFCRELVOIDSELEMENT")
    count = 0
    for v in voids:
        if wrapper.is_ifcopenshell:
            host = getattr(v, 'RelatingBuildingElement', None)
            if host and getattr(host, 'id', 0) == express_id:
                count += 1
        else:
            args = v.get_args()
            if len(args) > 4 and args[4] == express_id:
                count += 1
    if count > 0:
        geom.has_openings = True
        geom.openings_count = count


def _check_coordinate_offset(express_id: int, wrapper: IFCModelWrapper) -> float:
    """Checks max Cartesian point distance from origin for coordinate alignment checks."""
    max_dist_m = 0.0
    pts = wrapper.get_by_type("IFCCARTESIANPOINT")
    # Sample first 20 points for fast origin offset calculation
    sample = pts[:30]
    for pt in sample:
        coords = []
        if wrapper.is_ifcopenshell:
            coords = getattr(pt, 'Coordinates', (0.0, 0.0, 0.0))
        else:
            args = pt.get_args()
            if args and isinstance(args[0], tuple):
                coords = list(args[0])
            elif args and isinstance(args[0], list):
                coords = args[0]
        
        if len(coords) >= 2:
            x, y = float(coords[0]), float(coords[1])
            dist_m = math.sqrt(x*x + y*y) / 100.0  # assuming cm in TQS default or m
            if dist_m > max_dist_m:
                max_dist_m = dist_m
    return max_dist_m
