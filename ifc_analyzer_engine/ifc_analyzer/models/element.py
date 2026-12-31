from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field
from ifc_analyzer.models.geometry import GeometryInfoModel
from ifc_analyzer.models.properties import MaterialInfoModel, PropertySetModel

class BIMElementModel(BaseModel):
    global_id: str
    express_id: int
    ifc_class: str
    name: Optional[str] = None
    object_type: Optional[str] = None
    storey_name: Optional[str] = "Unassigned"
    storey_global_id: Optional[str] = None
    is_proxy: bool = False
    is_analytical: bool = False
    is_reinforcement: bool = False
    confidence_score: float = 1.0  # 0.0 to 1.0 score for classification certainty
    classified_type: str = "UNKNOWN"  # COLUMN, BEAM, SLAB, FOOTING, WALL, PROXY, REINFORCEMENT
    geometry: GeometryInfoModel = Field(default_factory=GeometryInfoModel)
    material: MaterialInfoModel = Field(default_factory=MaterialInfoModel)
    property_sets: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    quantities: Dict[str, float] = Field(default_factory=dict)
    missing_critical_properties: List[str] = Field(default_factory=list)
