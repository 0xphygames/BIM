from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class InferenceConfig:
    # IfcOpenShell returns geometry in SI metres by default when convert-back-units is False.
    geometry_unit: str = "m"
    weld_tolerance_m: float = 1e-5
    plane_tolerance_m: float = 1e-7
    min_axis_dominance: float = 1.50
    section_relative_tolerance: float = 0.025
    section_shape_rms_tolerance: float = 0.020
    volume_relative_tolerance: float = 0.035
    minimum_depth_m: float = 0.05
    section_station_ratios: tuple[float, ...] = (0.19, 0.43, 0.68, 0.83)
    profile_circle_radial_cv: float = 0.012
    rectangular_angle_tolerance_deg: float = 3.0
    maximum_triangles: int = 2_000_000
