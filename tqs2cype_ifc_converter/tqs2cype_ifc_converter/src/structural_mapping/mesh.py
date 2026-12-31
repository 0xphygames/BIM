from __future__ import annotations

from dataclasses import dataclass
from collections import Counter, defaultdict
import math

import numpy as np

from .config import InferenceConfig
from .models import MeshDiagnostics


@dataclass(slots=True)
class TriangleMesh:
    vertices: np.ndarray  # Nx3, world coordinates in metres
    triangles: np.ndarray  # Mx3, zero-based indices

    @classmethod
    def from_flat(cls, vertices: object, faces: object) -> "TriangleMesh":
        v = np.asarray(vertices, dtype=np.float64)
        f = np.asarray(faces, dtype=np.int64)
        if v.size == 0 or v.size % 3:
            raise ValueError("Lista de vértices vazia ou não divisível por 3.")
        if f.size == 0 or f.size % 3:
            raise ValueError("Lista de faces vazia ou não formada por triângulos.")
        v = v.reshape((-1, 3))
        f = f.reshape((-1, 3))
        if np.any(f < 0) or np.any(f >= len(v)):
            raise ValueError("A malha contém índices de vértices inválidos.")
        return cls(vertices=v, triangles=f)


def _weld_vertices(mesh: TriangleMesh, tolerance: float) -> tuple[np.ndarray, np.ndarray]:
    if tolerance <= 0:
        raise ValueError("weld_tolerance deve ser maior que zero.")
    keys = np.rint(mesh.vertices / tolerance).astype(np.int64)
    unique_keys, inverse = np.unique(keys, axis=0, return_inverse=True)
    sums = np.zeros((len(unique_keys), 3), dtype=np.float64)
    counts = np.bincount(inverse)
    np.add.at(sums, inverse, mesh.vertices)
    welded = sums / counts[:, None]
    remapped = inverse[mesh.triangles]
    return welded, remapped


def inspect_mesh(mesh: TriangleMesh, config: InferenceConfig) -> tuple[TriangleMesh, MeshDiagnostics]:
    vertices, triangles = _weld_vertices(mesh, config.weld_tolerance_m)

    # Remove collapsed triangles created by welding and detect near-zero-area faces.
    distinct = (triangles[:, 0] != triangles[:, 1]) & (triangles[:, 1] != triangles[:, 2]) & (triangles[:, 2] != triangles[:, 0])
    triangles = triangles[distinct]
    tri_pts = vertices[triangles]
    cross = np.cross(tri_pts[:, 1] - tri_pts[:, 0], tri_pts[:, 2] - tri_pts[:, 0])
    double_areas = np.linalg.norm(cross, axis=1)
    nondegenerate = double_areas > config.weld_tolerance_m**2
    degenerate_count = int((~nondegenerate).sum() + (~distinct).sum())
    triangles = triangles[nondegenerate]

    if len(triangles) == 0:
        raise ValueError("Nenhum triângulo não degenerado permaneceu após a normalização da malha.")

    edge_counts: Counter[tuple[int, int]] = Counter()
    for tri in triangles:
        for a, b in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0])):
            edge_counts[tuple(sorted((int(a), int(b))))] += 1

    boundary_edges = sum(1 for count in edge_counts.values() if count == 1)
    nonmanifold_edges = sum(1 for count in edge_counts.values() if count > 2)
    closed = boundary_edges == 0 and nonmanifold_edges == 0

    pts = vertices[triangles]
    signed_volume = float(np.einsum("ij,ij->i", pts[:, 0], np.cross(pts[:, 1], pts[:, 2])).sum() / 6.0)

    normalized = TriangleMesh(vertices=vertices, triangles=triangles)
    diag = MeshDiagnostics(
        vertex_count=len(mesh.vertices),
        triangle_count=len(mesh.triangles),
        welded_vertex_count=len(vertices),
        boundary_edge_count=boundary_edges,
        non_manifold_edge_count=nonmanifold_edges,
        degenerate_triangle_count=degenerate_count,
        is_closed_manifold=closed,
        signed_volume_m3=signed_volume,
    )
    return normalized, diag


def pca_axis(mesh: TriangleMesh) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, float]:
    """Return centroid, principal axis, two transverse axes and dominance ratio."""
    centroid = mesh.vertices.mean(axis=0)
    centered = mesh.vertices - centroid
    covariance = (centered.T @ centered) / max(len(centered), 1)
    eigenvalues, eigenvectors = np.linalg.eigh(covariance)
    order = np.argsort(eigenvalues)[::-1]
    eigenvalues = np.maximum(eigenvalues[order], 0.0)
    eigenvectors = eigenvectors[:, order]

    axis = eigenvectors[:, 0]
    # Deterministic sign convention: largest-magnitude component is positive.
    dominant_component = int(np.argmax(np.abs(axis)))
    if axis[dominant_component] < 0:
        axis = -axis

    reference = np.array([0.0, 0.0, 1.0])
    if abs(float(np.dot(reference, axis))) > 0.90:
        reference = np.array([1.0, 0.0, 0.0])
    local_x = np.cross(reference, axis)
    norm_x = np.linalg.norm(local_x)
    if norm_x < 1e-12:
        raise ValueError("Não foi possível determinar o eixo local transversal.")
    local_x /= norm_x
    local_y = np.cross(axis, local_x)
    local_y /= np.linalg.norm(local_y)

    dominance = math.sqrt(eigenvalues[0] / max(eigenvalues[1], 1e-18))
    return centroid, axis, local_x, local_y, dominance
