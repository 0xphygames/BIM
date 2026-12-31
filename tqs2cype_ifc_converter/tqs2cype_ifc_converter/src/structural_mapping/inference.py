from __future__ import annotations

import math
import numpy as np

from .config import InferenceConfig
from .mesh import TriangleMesh, inspect_mesh, pca_axis
from .models import ExtrusionCandidate, InferenceResult, InferenceStatus, SectionMetrics
from .sections import extract_section, section_consistency, _polygon_area


def _classify_profile(section: SectionMetrics, config: InferenceConfig) -> tuple[str, float | None, float | None, float | None]:
    points = np.asarray(section.outer_loop_points_2d_m, dtype=np.float64)
    centroid = points.mean(axis=0)
    radii = np.linalg.norm(points - centroid, axis=1)
    radius = float(radii.mean())
    radial_cv = float(radii.std() / max(radius, 1e-12))
    if len(points) >= 12 and radial_cv <= config.profile_circle_radial_cv:
        return "CIRCLE", None, None, radius

    width, depth = section.width_m, section.depth_m
    area_ratio = section.area_m2 / max(width * depth, 1e-12)
    if len(points) == 4 and area_ratio >= 0.985:
        return "RECTANGLE", width, depth, None
    return "ARBITRARY_CLOSED_PROFILE", width, depth, None


def infer_extrusion(global_id: str, ifc_class: str, name: str | None,
                    mesh: TriangleMesh, config: InferenceConfig | None = None) -> InferenceResult:
    config = config or InferenceConfig()
    reasons: list[str] = []

    if len(mesh.triangles) > config.maximum_triangles:
        return InferenceResult(global_id, ifc_class, name, InferenceStatus.NOT_SUPPORTED, 0.0,
                               [f"Malha excede o limite configurado de {config.maximum_triangles} triângulos."])

    try:
        normalized_mesh, diagnostics = inspect_mesh(mesh, config)
        centroid, axis, local_x, local_y, dominance = pca_axis(normalized_mesh)
    except Exception as exc:
        return InferenceResult(global_id, ifc_class, name, InferenceStatus.GEOMETRY_EXTRACTION_FAILED,
                               0.0, [f"Falha na análise geométrica: {exc}"])

    reasons.append(f"Dominância do eixo principal: {dominance:.3f}.")
    if not diagnostics.is_closed_manifold:
        reasons.append(f"Malha não fechada: {diagnostics.boundary_edge_count} arestas de borda e {diagnostics.non_manifold_edge_count} arestas não-manifold.")
        return InferenceResult(global_id, ifc_class, name, InferenceStatus.REVIEW_REQUIRED, 0.15, reasons, diagnostics)

    projections = (normalized_mesh.vertices - centroid) @ axis
    min_proj, max_proj = float(projections.min()), float(projections.max())
    depth = max_proj - min_proj
    if depth < config.minimum_depth_m:
        return InferenceResult(global_id, ifc_class, name, InferenceStatus.NOT_SUPPORTED, 0.15,
                               reasons + [f"Comprimento principal abaixo do mínimo de {config.minimum_depth_m} m."], diagnostics)
    if dominance < config.min_axis_dominance:
        return InferenceResult(global_id, ifc_class, name, InferenceStatus.REVIEW_REQUIRED, 0.30,
                               reasons + ["Não há eixo longitudinal suficientemente dominante para presumir uma extrusão."], diagnostics)

    sections: list[SectionMetrics] = []
    for ratio in config.section_station_ratios:
        section = extract_section(normalized_mesh, axis, centroid, min_proj, max_proj, ratio,
                                  local_x, local_y, config)
        if section is None:
            return InferenceResult(global_id, ifc_class, name, InferenceStatus.REVIEW_REQUIRED, 0.25,
                                   reasons + [f"Não foi possível fechar o contorno da seção na estação {ratio:.2f}."], diagnostics)
        sections.append(section)

    consistent, consistency_error, consistency_reasons = section_consistency(sections, config)
    reasons.extend(consistency_reasons)
    if not consistent:
        return InferenceResult(global_id, ifc_class, name, InferenceStatus.REVIEW_REQUIRED, 0.40,
                               reasons, diagnostics)

    reference = sections[len(sections) // 2]
    profile_kind, width, section_depth, radius = _classify_profile(reference, config)
    section_area = reference.area_m2
    estimated_volume = section_area * depth
    source_volume = abs(diagnostics.signed_volume_m3)
    volume_error = abs(estimated_volume - source_volume) / max(estimated_volume, source_volume, 1e-12)
    if source_volume <= 1e-12:
        reasons.append("Volume assinado da malha é nulo ou não confiável; revisar orientação/topologia das faces.")
        return InferenceResult(global_id, ifc_class, name, InferenceStatus.REVIEW_REQUIRED, 0.50,
                               reasons, diagnostics)
    if volume_error > config.volume_relative_tolerance:
        reasons.append(f"Volume do prisma difere do volume da malha em {volume_error:.2%}.")
        return InferenceResult(global_id, ifc_class, name, InferenceStatus.REVIEW_REQUIRED, 0.55,
                               reasons, diagnostics)

    base_origin = centroid + axis * min_proj
    candidate = ExtrusionCandidate(
        axis_origin_m=base_origin.tolist(),
        axis_direction=axis.tolist(),
        local_x_direction=local_x.tolist(),
        local_y_direction=local_y.tolist(),
        depth_m=depth,
        profile_kind=profile_kind,
        profile_width_m=width,
        profile_depth_m=section_depth,
        profile_radius_m=radius,
        outer_profile_2d_m=reference.outer_loop_points_2d_m,
        inner_profiles_2d_m=reference.inner_loops_2d_m,
        section_area_m2=section_area,
        estimated_solid_volume_m3=estimated_volume,
        source_mesh_volume_m3=source_volume,
        volume_relative_error=volume_error,
        section_consistency_error=consistency_error,
        station_sections=sections,
    )
    score = 0.90
    # Limites vindos da configuração (antes havia 0.01 fixo, em desacordo com config.py).
    if volume_error < config.volume_relative_tolerance and consistency_error < config.section_relative_tolerance:
        score = 0.97
    status = InferenceStatus.EXTRUSION_CONFIRMED if score >= 0.95 else InferenceStatus.EXTRUSION_CANDIDATE
    reasons.append(f"Perfil inferido: {profile_kind}; erro de volume {volume_error:.4f}.")
    reasons.append("Candidato geométrico calculado em coordenadas globais SI (metros); o IFC original não foi alterado.")
    return InferenceResult(global_id, ifc_class, name, status, score, reasons, diagnostics, candidate)
