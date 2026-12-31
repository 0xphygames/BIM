from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field
from ifc_analyzer.models.base import IFCSchema, SoftwareVendor, UnitsModel, SpatialStoreyModel, IncompatibilitySeverity

class IncompatibilityIssueModel(BaseModel):
    issue_code: str
    severity: IncompatibilitySeverity
    target_software: str  # CYPECAD or CYPE3D
    element_global_id: Optional[str] = None
    element_name: Optional[str] = None
    ifc_class: Optional[str] = None
    description: str
    impact: str
    corrective_action: str

class SectionMaterialSummaryModel(BaseModel):
    sections: Dict[str, int] = Field(default_factory=dict)
    materials: Dict[str, int] = Field(default_factory=dict)
    profiles: Dict[str, int] = Field(default_factory=dict)

class IFCDiagnosticReport(BaseModel):
    file_name: str
    schema_version: IFCSchema
    generator_software: SoftwareVendor
    generator_raw_string: Optional[str] = None
    timestamp: Optional[str] = None
    units: UnitsModel = Field(default_factory=UnitsModel)
    
    # Spatial Structure
    project_name: Optional[str] = None
    building_name: Optional[str] = None
    storeys: List[SpatialStoreyModel] = Field(default_factory=list)
    
    # Quantitative Summaries
    total_elements: int = 0
    count_by_class: Dict[str, int] = Field(default_factory=dict)
    elements_by_storey: Dict[str, Dict[str, int]] = Field(default_factory=dict)
    sections_and_materials: SectionMaterialSummaryModel = Field(default_factory=SectionMaterialSummaryModel)
    
    # Special Categories
    generic_entities: List[Dict[str, Any]] = Field(default_factory=list)
    complex_geometries: List[Dict[str, Any]] = Field(default_factory=list)
    missing_properties_summary: List[Dict[str, Any]] = Field(default_factory=list)
    
    # Target Software Incompatibilities
    cypecad_incompatibilities: List[IncompatibilityIssueModel] = Field(default_factory=list)
    cype3d_incompatibilities: List[IncompatibilityIssueModel] = Field(default_factory=list)
    
    # Diagnostic Metrics
    total_proxies: int = 0
    total_breps: int = 0
    total_reinforcements: int = 0
    coordinate_origin_offset_m: float = 0.0
    overall_compatibility_rating_cypecad: float = 100.0  # Percentage 0-100%
    overall_compatibility_rating_cype3d: float = 100.0   # Percentage 0-100%
