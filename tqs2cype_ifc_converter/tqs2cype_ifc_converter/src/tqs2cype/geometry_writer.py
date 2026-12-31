from __future__ import annotations

from typing import Any
import numpy as np

from structural_mapping.models import ExtrusionCandidate
from .ifc_utils import body_representations, get_body_context


def _normalise(vector: np.ndarray) -> np.ndarray:
    norm = float(np.linalg.norm(vector))
    if norm <= 1e-10:
        raise ValueError("Vetor de orientação nulo.")
    return vector / norm


def _placement_matrix(candidate: ExtrusionCandidate) -> np.ndarray:
    z_axis = _normalise(np.asarray(candidate.axis_direction, dtype=np.float64))
    x_raw = np.asarray(candidate.local_x_direction, dtype=np.float64)
    x_axis = _normalise(x_raw - np.dot(x_raw, z_axis) * z_axis)
    y_axis = _normalise(np.cross(z_axis, x_axis))
    expected_y = np.asarray(candidate.local_y_direction, dtype=np.float64)
    if np.dot(y_axis, expected_y) < 0:
        x_axis = -x_axis
        y_axis = -y_axis

    matrix = np.eye(4, dtype=np.float64)
    matrix[:3, 0] = x_axis
    matrix[:3, 1] = y_axis
    matrix[:3, 2] = z_axis
    matrix[:3, 3] = np.asarray(candidate.axis_origin_m, dtype=np.float64)
    return matrix


def write_parametric_column_geometry(model: Any, product: Any, candidate: ExtrusionCandidate) -> None:
    """Replace the product Body with a parametric circular/rectangular extrusion.

    Only profiles supported by the CYPECAD column import rules are emitted here.
    The product placement is set from the inferred world axis; profile dimensions
    are converted from SI metres to the IFC project's length units.
    """
    import ifcopenshell.api
    # Submódulos não são importados automaticamente por "import ifcopenshell.api".
    import ifcopenshell.api.geometry
    import ifcopenshell.api.profile
    import ifcopenshell.util.unit

    if candidate.profile_kind not in {"RECTANGLE", "CIRCLE"}:
        raise ValueError(f"Perfil não suportado para coluna CYPECAD: {candidate.profile_kind}")
    if candidate.inner_profiles_2d_m:
        raise ValueError("Seção com vazios internos não será reduzida a perfil simples.")
    if candidate.depth_m <= 0:
        raise ValueError("Profundidade de extrusão inválida.")

    unit_scale = ifcopenshell.util.unit.calculate_unit_scale(model)
    if not unit_scale or unit_scale <= 0:
        raise ValueError("Não foi possível determinar a escala das unidades IFC.")

    if candidate.profile_kind == "RECTANGLE":
        if not candidate.profile_width_m or not candidate.profile_depth_m:
            raise ValueError("Dimensões do perfil retangular ausentes.")
        profile = ifcopenshell.api.profile.add_parameterized_profile(
            model, ifc_class="IfcRectangleProfileDef"
        )
        profile.XDim = candidate.profile_width_m / unit_scale
        profile.YDim = candidate.profile_depth_m / unit_scale
        profile_name = f"TQS2CYPE_RECT_{candidate.profile_width_m:.4f}x{candidate.profile_depth_m:.4f}m"
    else:
        if not candidate.profile_radius_m or candidate.profile_radius_m <= 0:
            raise ValueError("Raio do perfil circular ausente ou inválido.")
        profile = ifcopenshell.api.profile.add_parameterized_profile(
            model, ifc_class="IfcCircleProfileDef"
        )
        profile.Radius = candidate.profile_radius_m / unit_scale
        profile_name = f"TQS2CYPE_CIRC_D{2*candidate.profile_radius_m:.4f}m"

    if hasattr(profile, "ProfileName"):
        profile.ProfileName = profile_name

    body_context = get_body_context(model)
    new_representation = ifcopenshell.api.geometry.add_profile_representation(
        model,
        context=body_context,
        profile=profile,
        depth=candidate.depth_m,
    )

    # Snapshot old body reps and world placement. Assign the new representation first;
    # only detach old geometry after the new placement succeeds.
    old_body_representations = list(body_representations(product))
    old_placement = None
    try:
        if getattr(product, "ObjectPlacement", None):
            import ifcopenshell.util.placement
            old_placement = ifcopenshell.util.placement.get_local_placement(product.ObjectPlacement)
    except Exception:
        old_placement = None

    ifcopenshell.api.geometry.assign_representation(
        model, product=product, representation=new_representation
    )
    try:
        ifcopenshell.api.geometry.edit_object_placement(
            model,
            product=product,
            matrix=_placement_matrix(candidate),
            is_si=True,
            should_transform_children=False,
        )
    except Exception:
        # Roll back the newly assigned representation and restore source placement.
        try:
            ifcopenshell.api.geometry.unassign_representation(
                model, product=product, representation=new_representation
            )
            if old_placement is not None:
                ifcopenshell.api.geometry.edit_object_placement(
                    model, product=product, matrix=old_placement, is_si=True,
                    should_transform_children=False,
                )
        finally:
            raise

    for old_representation in old_body_representations:
        ifcopenshell.api.geometry.unassign_representation(
            model, product=product, representation=old_representation
        )
        try:
            if not model.get_inverse(old_representation):
                ifcopenshell.api.geometry.remove_representation(
                    model, representation=old_representation
                )
        except Exception:
            # An orphaned source representation is safer than deleting shared geometry.
            pass
