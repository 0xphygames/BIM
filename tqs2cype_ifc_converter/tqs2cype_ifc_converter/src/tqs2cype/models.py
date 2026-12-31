from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(slots=True)
class ElementConversion:
    global_id: str
    name: str | None
    source_ifc_class: str
    target_ifc_class: str | None
    status: str
    confidence: float
    reasons: list[str] = field(default_factory=list)
    geometry_status: str = "NOT_PROCESSED"
    predefined_type: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class ConversionReport:
    source_file: str
    output_file: str
    source_schema: str
    target_schema: str
    source_modified: bool
    source_counts: dict[str, int]
    output_counts: dict[str, int]
    summary_by_status: dict[str, int]
    cypecad_notes: list[str]
    validation_errors: list[str]
    validation_warnings: list[str]
    elements: list[ElementConversion]

    def to_dict(self) -> dict[str, Any]:
        return {
            "product": "TQS2CYPE IFC Converter",
            "version": "0.1.0",
            "source_file": self.source_file,
            "output_file": self.output_file,
            "source_schema": self.source_schema,
            "target_schema": self.target_schema,
            "source_modified": self.source_modified,
            "source_counts": self.source_counts,
            "output_counts": self.output_counts,
            "summary_by_status": self.summary_by_status,
            "cypecad_notes": self.cypecad_notes,
            "validation_errors": self.validation_errors,
            "validation_warnings": self.validation_warnings,
            "elements": [e.to_dict() for e in self.elements],
        }
