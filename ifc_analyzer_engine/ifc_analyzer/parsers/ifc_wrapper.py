import os
import logging
from typing import Optional, List, Dict, Any
from ifc_analyzer.parsers.step_reader import NativeSTEPParser, StepEntity

logger = logging.getLogger(__name__)

class IFCModelWrapper:
    """Unified wrapper providing clean inspection API across native STEP parser or ifcopenshell."""
    def __init__(self, file_path: str):
        self.file_path = file_path
        self.file_name = os.path.basename(file_path)
        self.is_ifcopenshell = False
        self.ifc_file = None
        self.step_parser: Optional[NativeSTEPParser] = None
        
        try:
            import ifcopenshell
            self.ifc_file = ifcopenshell.open(file_path)
            self.is_ifcopenshell = True
            logger.info(f"Loaded {self.file_name} using ifcopenshell bindings.")
        except Exception as e:
            logger.info(f"ifcopenshell unavailable or failed ({e}). Falling back to NativeSTEPParser.")
            self.step_parser = NativeSTEPParser(file_path)

    @property
    def schema(self) -> str:
        if self.is_ifcopenshell and self.ifc_file:
            return getattr(self.ifc_file, 'schema', 'IFC2X3').upper()
        if self.step_parser:
            return self.step_parser.schema
        return "UNKNOWN"

    @property
    def header_name(self) -> str:
        if self.is_ifcopenshell and self.ifc_file:
            try:
                return str(self.ifc_file.header.file_name.name)
            except Exception:
                return ""
        if self.step_parser:
            return self.step_parser.header_name
        return ""

    def get_by_type(self, entity_type: str) -> List[Any]:
        if self.is_ifcopenshell and self.ifc_file:
            try:
                return list(self.ifc_file.by_type(entity_type))
            except Exception:
                return []
        if self.step_parser:
            return self.step_parser.get_by_type(entity_type)
        return []

    def get_by_id(self, express_id: int) -> Optional[Any]:
        if self.is_ifcopenshell and self.ifc_file:
            try:
                return self.ifc_file.by_id(express_id)
            except Exception:
                return None
        if self.step_parser:
            return self.step_parser.get_by_id(express_id)
        return None
