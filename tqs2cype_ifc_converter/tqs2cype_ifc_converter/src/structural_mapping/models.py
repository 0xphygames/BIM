from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class InferenceStatus(str, Enum):
    EXTRUSION_CONFIRMED = "EXTRUSION_CONFIRMED"
    EXTRUSION_CANDIDATE = "EXTRUSION_CANDIDATE"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    NOT_SUPPORTED = "NOT_SUPPORTED"
    GEOMETRY_EXTRACTION_FAILED = "GEOMETRY_EXTRACTION_FAILED"


@dataclass(slots=True)
class MeshDiagnostics:
    vertex_count: int
    triangle_count: int
    welded_vertex_count: int
    boundary_edge_count: int
    non_manifold_edge_count: int
    degenerate_triangle_count: int
    is_closed_manifold: bool
    signed_volume_m3: float


@dataclass(slots=True)
class SectionMetrics:
    station_ratio: float
    area_m2: float
    perimeter_m: float
    width_m: float
    depth_m: float
    loop_count: int
    outer_loop_points_2d_m: list[list[float]] = field(default_factory=list)
    inner_loops_2d_m: list[list[list[float]]] = field(default_factory=list)


@dataclass(slots=True)
class ExtrusionCandidate:
    axis_origin_m: list[float]
    axis_direction: list[float]
    local_x_direction: list[float]
    local_y_direction: list[float]
    depth_m: float
    profile_kind: str
    profile_width_m: float | None
    profile_depth_m: float | None
    profile_radius_m: float | None
    outer_profile_2d_m: list[list[float]]
    inner_profiles_2d_m: list[list[list[float]]]
    section_area_m2: float
    estimated_solid_volume_m3: float
    source_mesh_volume_m3: float
    volume_relative_error: float | None
    section_consistency_error: float
    station_sections: list[SectionMetrics]


@dataclass(slots=True)
class InferenceResult:
    global_id: str
    ifc_class: str
    name: str | None
    status: InferenceStatus
    confidence: float
    reasons: list[str] = field(default_factory=list)
    diagnostics: MeshDiagnostics | None = None
    candidate: ExtrusionCandidate | None = None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["status"] = self.status.value
        return data
