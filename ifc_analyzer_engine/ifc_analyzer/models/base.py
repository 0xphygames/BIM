from enum import Enum
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field

class IFCSchema(str, Enum):
    IFC2X3 = "IFC2X3"
    IFC4 = "IFC4"
    IFC4X3 = "IFC4X3"
    UNKNOWN = "UNKNOWN"

class GeometryRepresentationType(str, Enum):
    SWEPT_SOLID = "SweptSolid"      # IfcExtrudedAreaSolid, IfcRevolvedAreaSolid
    BREP = "Brep"                    # IfcFacetedBrep, IfcFaceBasedSurfaceModel, IfcShellBasedSurfaceModel
    TESSELLATION = "Tessellation"    # IfcTriangulatedFaceSet, IfcPolygonalFaceSet
    CLIPPING = "Clipping"            # IfcBooleanClippingResult, IfcCSGSolid
    MAPPED_ITEM = "MappedItem"
    SURFACE_MODEL = "SurfaceModel"
    UNKNOWN = "Unknown"

class SoftwareVendor(str, Enum):
    TQS = "TQS"
    EBERICK = "EBERICK"
    REVIT = "REVIT"
    ARCHICAD = "ARCHICAD"
    CYPECAD = "CYPECAD"
    VISUALARQ = "VISUALARQ"
    UNKNOWN = "UNKNOWN"

class IncompatibilitySeverity(str, Enum):
    CRITICAL = "CRITICAL"  # Prevents import or causes complete failure
    WARNING = "WARNING"    # Imported as generic object / loss of parametric properties
    INFO = "INFO"          # Minor coordinate or attribute difference

class UnitsModel(BaseModel):
    length_unit: str = "METRE"
    area_unit: str = "SQUARE_METRE"
    volume_unit: str = "CUBIC_METRE"
    angle_unit: str = "DEGREE"
    raw_units: List[str] = Field(default_factory=list)

class SpatialStoreyModel(BaseModel):
    global_id: str
    name: str
    elevation: float
    raw_elevation: Optional[float] = None
    element_count: int = 0
