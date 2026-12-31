from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field

class MaterialInfoModel(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None  # CONCRETE, STEEL, TIMBER, MASONRY, UNKNOWN
    fck_mpa: Optional[float] = None
    density_kg_m3: Optional[float] = None

class PropertySetModel(BaseModel):
    name: str
    properties: Dict[str, Any] = Field(default_factory=dict)

class QuantitySetModel(BaseModel):
    name: str
    quantities: Dict[str, float] = Field(default_factory=dict)
