from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from ifc_analyzer.models.base import GeometryRepresentationType

class SectionProfileModel(BaseModel):
    profile_name: Optional[str] = None
    profile_type: Optional[str] = None  # RECTANGULAR, CIRCULAR, I_SHAPE, ARBITRARY, CUSTOM
    width_mm: Optional[float] = None
    height_mm: Optional[float] = None
    diameter_mm: Optional[float] = None
    area_cm2: Optional[float] = None
    perimeter_cm: Optional[float] = None

class GeometryInfoModel(BaseModel):
    representation_type: GeometryRepresentationType = GeometryRepresentationType.UNKNOWN
    ifc_shape_entity: str = "Unknown"  # IfcExtrudedAreaSolid, IfcFacetedBrep, etc.
    is_extruded: bool = False
    is_brep: bool = False
    is_tessellated: bool = False
    is_curved: bool = False
    has_clipping: bool = False
    section_profile: Optional[SectionProfileModel] = None
    has_openings: bool = False
    openings_count: int = 0
    eccentricity_x_mm: float = 0.0
    eccentricity_y_mm: float = 0.0
    bounding_box_diag_m: Optional[float] = None
