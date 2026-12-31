import logging
from typing import List, Dict, Any, Tuple, Optional
from ifc_analyzer.parsers.ifc_wrapper import IFCModelWrapper
from ifc_analyzer.models.base import SpatialStoreyModel, UnitsModel, SoftwareVendor

logger = logging.getLogger(__name__)

def extract_units(wrapper: IFCModelWrapper) -> UnitsModel:
    units = UnitsModel()
    unit_entities = wrapper.get_by_type("IFCSIUNIT") + wrapper.get_by_type("IFCCONVERSIONBASEDUNIT")
    
    for u in unit_entities:
        if wrapper.is_ifcopenshell:
            try:
                utype = str(getattr(u, 'UnitType', ''))
                if utype == 'LENGTHUNIT':
                    prefix = str(getattr(u, 'Prefix', '')) or ''
                    name = str(getattr(u, 'Name', 'METRE'))
                    units.length_unit = f"{prefix}{name}".upper()
                elif utype == 'AREAUNIT':
                    units.area_unit = str(getattr(u, 'Name', 'SQUARE_METRE')).upper()
                elif utype == 'VOLUMEUNIT':
                    units.volume_unit = str(getattr(u, 'Name', 'CUBIC_METRE')).upper()
                elif utype == 'PLANEANGLEUNIT':
                    units.angle_unit = str(getattr(u, 'Name', 'DEGREE')).upper()
            except Exception:
                pass
        else:
            # Native StepEntity
            args = u.get_args()
            raw_str = str(args)
            if 'LENGTHUNIT' in raw_str:
                if 'CENTI' in raw_str:
                    units.length_unit = "CENTIMETRE"
                elif 'MILLI' in raw_str:
                    units.length_unit = "MILLIMETRE"
                else:
                    units.length_unit = "METRE"
            elif 'AREAUNIT' in raw_str:
                units.area_unit = "SQUARE_METRE"
            elif 'VOLUMEUNIT' in raw_str:
                units.volume_unit = "CUBIC_METRE"
            elif 'PLANEANGLEUNIT' in raw_str:
                if 'DEGREE' in raw_str:
                    units.angle_unit = "DEGREE"
                else:
                    units.angle_unit = "RADIAN"
            units.raw_units.append(f"{u.entity_type}({args})")
            
    return units


def extract_software_vendor(wrapper: IFCModelWrapper) -> Tuple[SoftwareVendor, str]:
    header_name = wrapper.header_name
    app_entities = wrapper.get_by_type("IFCAPPLICATION")
    
    vendor = SoftwareVendor.UNKNOWN
    raw_info = header_name
    
    for app in app_entities:
        if wrapper.is_ifcopenshell:
            app_name = str(getattr(app, 'ApplicationFullName', '') or getattr(app, 'ApplicationIdentifier', ''))
        else:
            app_name = str(app.get_args())
        raw_info += f" | {app_name}"
        
    raw_info_upper = raw_info.upper()
    
    if "TQS" in raw_info_upper:
        vendor = SoftwareVendor.TQS
    elif "EBERICK" in raw_info_upper:
        vendor = SoftwareVendor.EBERICK
    elif "REVIT" in raw_info_upper:
        vendor = SoftwareVendor.REVIT
    elif "ARCHICAD" in raw_info_upper or "GRAPHISOFT" in raw_info_upper:
        vendor = SoftwareVendor.ARCHICAD
    elif "CYPE" in raw_info_upper:
        vendor = SoftwareVendor.CYPECAD
    elif "VISUALARQ" in raw_info_upper:
        vendor = SoftwareVendor.VISUALARQ
        
    return vendor, raw_info


def extract_spatial_structure(wrapper: IFCModelWrapper, length_unit: str) -> Tuple[Optional[str], Optional[str], List[SpatialStoreyModel], Dict[int, SpatialStoreyModel]]:
    project_name = "Projeto Estrutural"
    building_name = "Edifício"
    storeys: List[SpatialStoreyModel] = []
    storey_map_by_id: Dict[int, SpatialStoreyModel] = {}
    
    # Scale factor to meters
    unit_scale_to_m = 1.0
    if length_unit == "CENTIMETRE":
        unit_scale_to_m = 0.01
    elif length_unit == "MILLIMETRE":
        unit_scale_to_m = 0.001

    proj_ents = wrapper.get_by_type("IFCPROJECT")
    if proj_ents:
        p = proj_ents[0]
        if wrapper.is_ifcopenshell:
            project_name = getattr(p, 'Name', '') or project_name
        else:
            args = p.get_args()
            if len(args) > 2 and isinstance(args[2], str):
                project_name = args[2]

    bldg_ents = wrapper.get_by_type("IFCBUILDING")
    if bldg_ents:
        b = bldg_ents[0]
        if wrapper.is_ifcopenshell:
            building_name = getattr(b, 'Name', '') or building_name
        else:
            args = b.get_args()
            if len(args) > 2 and isinstance(args[2], str):
                building_name = args[2]

    storey_ents = wrapper.get_by_type("IFCBUILDINGSTOREY")
    for s in storey_ents:
        if wrapper.is_ifcopenshell:
            gid = getattr(s, 'GlobalId', '')
            name = getattr(s, 'Name', 'Pavimento')
            elev_val = float(getattr(s, 'Elevation', 0.0) or 0.0)
            exp_id = getattr(s, 'id', 0)
        else:
            exp_id = s.express_id
            args = s.get_args()
            gid = args[0] if len(args) > 0 and isinstance(args[0], str) else f"STOREY_{exp_id}"
            name = args[2] if len(args) > 2 and isinstance(args[2], str) else f"Storey_{exp_id}"
            elev_val = 0.0
            if len(args) > 8 and isinstance(args[8], (int, float)):
                elev_val = float(args[8])

        elev_m = elev_val * unit_scale_to_m
        st_model = SpatialStoreyModel(
            global_id=gid,
            name=name,
            elevation=round(elev_m, 3),
            raw_elevation=elev_val
        )
        storeys.append(st_model)
        storey_map_by_id[exp_id] = st_model

    # Sort storeys by elevation ascending
    storeys.sort(key=lambda x: x.elevation)
    return project_name, building_name, storeys, storey_map_by_id
