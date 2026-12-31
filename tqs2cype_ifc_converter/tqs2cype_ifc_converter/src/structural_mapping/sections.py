from __future__ import annotations

import math
from typing import Iterable

import numpy as np

from .config import InferenceConfig
from .mesh import TriangleMesh
from .models import SectionMetrics


def _unique_points(points: list[np.ndarray], tolerance: float) -> list[np.ndarray]:
    found: dict[tuple[int, int], np.ndarray] = {}
    for point in points:
        key = (round(float(point[0]) / tolerance), round(float(point[1]) / tolerance))
        found.setdefault(key, point)
    return list(found.values())


def _polygon_area(points: np.ndarray) -> float:
    x, y = points[:, 0], points[:, 1]
    return float(abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))) * 0.5)


def _polygon_centroid(points: np.ndarray) -> np.ndarray:
    x, y = points[:, 0], points[:, 1]
    cross = x * np.roll(y, -1) - np.roll(x, -1) * y
    area6 = 3.0 * cross.sum()
    if abs(area6) < 1e-16:
        return points.mean(axis=0)
    cx = ((x + np.roll(x, -1)) * cross).sum() / area6
    cy = ((y + np.roll(y, -1)) * cross).sum() / area6
    return np.array([cx, cy], dtype=np.float64)


def _simplify_loop(points: np.ndarray, tolerance: float) -> np.ndarray:
    if len(points) < 4:
        return points
    result = points.copy()
    changed = True
    while changed and len(result) > 3:
        changed = False
        keep = []
        n = len(result)
        for i in range(n):
            prev = result[(i - 1) % n]
            current = result[i]
            nxt = result[(i + 1) % n]
            v1, v2 = current - prev, nxt - current
            denom = max(np.linalg.norm(v1) * np.linalg.norm(v2), 1e-18)
            cross_v = float(v1[0] * v2[1] - v1[1] * v2[0])
            baseline = nxt - prev
            cross_line = float(baseline[0] * (current - prev)[1] - baseline[1] * (current - prev)[0])
            sine = abs(cross_v) / denom
            distance = abs(cross_line) / max(np.linalg.norm(baseline), 1e-18)
            if sine < 1e-6 or distance <= tolerance:
                changed = True
            else:
                keep.append(current)
        if len(keep) >= 3:
            result = np.asarray(keep, dtype=np.float64)
        else:
            break
    return result


def _section_segments(mesh: TriangleMesh, axis: np.ndarray, origin: np.ndarray, station: float,
                      local_x: np.ndarray, local_y: np.ndarray, config: InferenceConfig) -> list[tuple[np.ndarray, np.ndarray]]:
    segments: list[tuple[np.ndarray, np.ndarray]] = []
    plane_point = origin + axis * station
    tol = config.plane_tolerance_m

    for tri_indices in mesh.triangles:
        tri = mesh.vertices[tri_indices]
        distances = (tri - plane_point) @ axis
        intersections: list[np.ndarray] = []
        for i, j in ((0, 1), (1, 2), (2, 0)):
            di, dj = float(distances[i]), float(distances[j])
            pi, pj = tri[i], tri[j]
            if abs(di) <= tol and abs(dj) <= tol:
                continue
            if abs(di) <= tol:
                intersections.append(pi)
            elif abs(dj) <= tol:
                intersections.append(pj)
            elif (di < 0 < dj) or (dj < 0 < di):
                t = di / (di - dj)
                intersections.append(pi + t * (pj - pi))
        intersections = _unique_points([
            np.array([np.dot(p - origin, local_x), np.dot(p - origin, local_y)], dtype=np.float64)
            for p in intersections
        ], max(config.weld_tolerance_m, tol * 10))
        if len(intersections) == 2:
            if np.linalg.norm(intersections[0] - intersections[1]) > config.weld_tolerance_m:
                segments.append((intersections[0], intersections[1]))
        elif len(intersections) > 2:
            # Degenerate plane/triangle coincidence. Keep the farthest pair conservatively.
            best = max(((a, b) for idx, a in enumerate(intersections) for b in intersections[idx + 1:]),
                       key=lambda pair: np.linalg.norm(pair[0] - pair[1]))
            if np.linalg.norm(best[0] - best[1]) > config.weld_tolerance_m:
                segments.append(best)
    return segments


def _segments_to_loops(segments: list[tuple[np.ndarray, np.ndarray]], tolerance: float) -> list[np.ndarray]:
    points: dict[tuple[int, int], np.ndarray] = {}
    adjacency: dict[tuple[int, int], set[tuple[int, int]]] = {}
    edges: set[tuple[tuple[int, int], tuple[int, int]]] = set()

    def key(p: np.ndarray) -> tuple[int, int]:
        return (round(float(p[0]) / tolerance), round(float(p[1]) / tolerance))

    for a, b in segments:
        ka, kb = key(a), key(b)
        if ka == kb:
            continue
        points.setdefault(ka, a)
        points.setdefault(kb, b)
        adjacency.setdefault(ka, set()).add(kb)
        adjacency.setdefault(kb, set()).add(ka)
        edges.add(tuple(sorted((ka, kb))))

    # A closed cross-section should produce degree-two vertices. Open/branching contours are rejected.
    if not adjacency or any(len(neighbours) != 2 for neighbours in adjacency.values()):
        return []

    unused = set(edges)
    loops: list[np.ndarray] = []
    while unused:
        first_edge = next(iter(unused))
        start, nxt = first_edge
        ordered = [start]
        previous, current = start, nxt
        unused.discard(tuple(sorted((previous, current))))
        guard = 0
        while current != start and guard <= len(adjacency) + 2:
            ordered.append(current)
            candidates = [n for n in adjacency[current] if n != previous]
            if len(candidates) != 1:
                return []
            following = candidates[0]
            unused.discard(tuple(sorted((current, following))))
            previous, current = current, following
            guard += 1
        if current != start or len(ordered) < 3:
            return []
        loop = np.asarray([points[k] for k in ordered], dtype=np.float64)
        loop = _simplify_loop(loop, tolerance)
        if len(loop) >= 3 and _polygon_area(loop) > tolerance**2:
            loops.append(loop)
    return sorted(loops, key=_polygon_area, reverse=True)


def _perimeter(points: np.ndarray) -> float:
    return float(np.linalg.norm(points - np.roll(points, -1, axis=0), axis=1).sum())


def _resample_closed(points: np.ndarray, count: int = 48) -> np.ndarray:
    closed = np.vstack([points, points[0]])
    lengths = np.linalg.norm(np.diff(closed, axis=0), axis=1)
    cumulative = np.concatenate([[0.0], np.cumsum(lengths)])
    if cumulative[-1] <= 1e-15:
        raise ValueError("Contorno com perímetro nulo.")
    samples = []
    for d in np.linspace(0.0, cumulative[-1], count, endpoint=False):
        idx = min(int(np.searchsorted(cumulative, d, side="right") - 1), len(lengths) - 1)
        t = (d - cumulative[idx]) / max(lengths[idx], 1e-15)
        samples.append(closed[idx] + t * (closed[idx + 1] - closed[idx]))
    return np.asarray(samples)


def _shape_rms(a: np.ndarray, b: np.ndarray) -> float:
    a = a - a.mean(axis=0)
    b = b - b.mean(axis=0)
    best = float("inf")
    for candidate in (b, b[::-1]):
        for shift in range(len(candidate)):
            rolled = np.roll(candidate, shift, axis=0)
            best = min(best, float(np.sqrt(np.mean(np.sum((a - rolled) ** 2, axis=1)))))
    scale = max(np.ptp(a[:, 0]), np.ptp(a[:, 1]), 1e-12)
    return best / scale


def extract_section(mesh: TriangleMesh, axis: np.ndarray, origin: np.ndarray, min_projection: float,
                    max_projection: float, ratio: float, local_x: np.ndarray, local_y: np.ndarray,
                    config: InferenceConfig) -> SectionMetrics | None:
    station = min_projection + (max_projection - min_projection) * ratio
    segments = _section_segments(mesh, axis, origin, station, local_x, local_y, config)
    loops = _segments_to_loops(segments, config.weld_tolerance_m * 2.0)
    if not loops:
        return None

    outer = loops[0]
    center = _polygon_centroid(outer)
    normalized_outer = outer - center
    width = float(np.ptp(normalized_outer[:, 0]))
    depth = float(np.ptp(normalized_outer[:, 1]))
    inner = []
    for loop in loops[1:]:
        inner.append((loop - _polygon_centroid(loop)).tolist())
    return SectionMetrics(
        station_ratio=ratio,
        area_m2=_polygon_area(outer),
        perimeter_m=_perimeter(outer),
        width_m=width,
        depth_m=depth,
        loop_count=len(loops),
        outer_loop_points_2d_m=normalized_outer.tolist(),
        inner_loops_2d_m=inner,
    )


def section_consistency(sections: list[SectionMetrics], config: InferenceConfig) -> tuple[bool, float, list[str]]:
    if len(sections) < 3:
        return False, 1.0, ["Menos de três seções transversais válidas foram obtidas."]
    reasons: list[str] = []
    errors: list[float] = []
    reference = sections[0]
    ref_profile = _resample_closed(np.asarray(reference.outer_loop_points_2d_m))
    for section in sections[1:]:
        if section.loop_count != reference.loop_count:
            return False, 1.0, ["A quantidade de contornos varia entre as seções."]
        for field_name in ("area_m2", "perimeter_m", "width_m", "depth_m"):
            a = float(getattr(reference, field_name))
            b = float(getattr(section, field_name))
            errors.append(abs(a - b) / max(abs(a), abs(b), 1e-12))
        profile = _resample_closed(np.asarray(section.outer_loop_points_2d_m))
        errors.append(_shape_rms(ref_profile, profile))
    maximum_error = max(errors, default=0.0)
    if maximum_error > config.section_relative_tolerance:
        reasons.append(f"Seção transversal variável: erro relativo máximo {maximum_error:.4f}.")
        return False, maximum_error, reasons
    if any(_shape_rms(ref_profile, _resample_closed(np.asarray(s.outer_loop_points_2d_m))) > config.section_shape_rms_tolerance for s in sections[1:]):
        reasons.append("A forma/orientação do perfil varia ao longo do eixo.")
        return False, maximum_error, reasons
    reasons.append(f"Seções consistentes; erro máximo estimado {maximum_error:.4f}.")
    return True, maximum_error, reasons
