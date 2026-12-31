from pathlib import Path
import sys

# The existing M2 unit tests are copied into the project tests and use only NumPy.
from structural_mapping.config import InferenceConfig
from structural_mapping.inference import infer_extrusion
from structural_mapping.mesh import TriangleMesh
from structural_mapping.models import InferenceStatus
import numpy as np


def box_mesh(width=0.30, depth=0.50, height=3.0):
    x, y, z = width / 2, depth / 2, height
    vertices = np.array([
        [-x,-y,0],[x,-y,0],[x,y,0],[-x,y,0],
        [-x,-y,z],[x,-y,z],[x,y,z],[-x,y,z],
    ], dtype=np.float64)
    triangles = np.array([
        [0,2,1],[0,3,2],[4,5,6],[4,6,7],
        [0,1,5],[0,5,4],[1,2,6],[1,6,5],
        [2,3,7],[2,7,6],[3,0,4],[3,4,7],
    ], dtype=np.int64)
    return TriangleMesh(vertices, triangles)


def test_m2_confirms_rectangular_prism_candidate():
    result = infer_extrusion("0AAAAAAAAAAAAAAAAAAAAA", "IfcBuildingElementProxy", "Pilar P1", box_mesh(), InferenceConfig())
    assert result.status in {InferenceStatus.EXTRUSION_CONFIRMED, InferenceStatus.EXTRUSION_CANDIDATE}
    assert result.candidate is not None
    assert result.candidate.profile_kind == "RECTANGLE"
