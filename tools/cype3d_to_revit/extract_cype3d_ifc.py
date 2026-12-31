#!/usr/bin/env python3
"""
Read-only IFC (IFC2X3/IFC4) to JSON structural bar extractor for CYPE 3D -> Revit (pyRevit).

Key guarantees (PROJECT_DIRECTIVES.md):
- Original IFC is strictly read-only (SHA-256 verified before and after extraction).
- No guessed default coordinates: elements whose placement/axis cannot be resolved go to skipped[].
- No assumed length units: missing units emit an explicit warning and factor=None.
- Section profile names are separated from element Name (IfcRoot.Name):
    1. IfcElement.ObjectType
    2. Profile representation entity (IfcIShapeProfileDef, IfcRectangleProfileDef,
       IfcCompositeProfileDef, IfcCircleProfileDef, etc.)
    3. PropertySets (Pset_TQS_Geometria, Pset_BeamCommon, Pset_ColumnCommon)
- Reuses ifc_analyzer_engine/ifc_analyzer/parsers/step_reader.py when available.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

# Ensure we can reuse the canonical NativeSTEPParser from ifc_analyzer_engine if present
REPO_ROOT = Path(__file__).resolve().parents[2]
ANALYZER_ROOT = REPO_ROOT / "ifc_analyzer_engine"
if ANALYZER_ROOT.exists() and str(ANALYZER_ROOT) not in sys.path:
    sys.path.insert(0, str(ANALYZER_ROOT))

try:
    from ifc_analyzer.parsers.step_reader import (  # type: ignore
        NativeSTEPParser,
        StepEntity,
        convert_step_token,
    )
    _USING_CANONICAL_PARSER = True
except ImportError:
    NativeSTEPParser = None  # type: ignore
    StepEntity = Any  # type: ignore
    convert_step_token = None  # type: ignore
    _USING_CANONICAL_PARSER = False


Vec3 = Tuple[float, float, float]
Mat3 = Tuple[Vec3, Vec3, Vec3]  # Columns: (x_axis, y_axis, z_axis)

SI_PREFIX_FACTORS: Dict[str, float] = {
    ".EXA.": 1e18,
    ".PETA.": 1e15,
    ".TERA.": 1e12,
    ".GIGA.": 1e9,
    ".MEGA.": 1e6,
    ".KILO.": 1e3,
    ".HECTO.": 1e2,
    ".DECA.": 1e1,
    ".DECI.": 1e-1,
    ".CENTI.": 1e-2,
    ".MILLI.": 1e-3,
    ".MICRO.": 1e-6,
    ".NANO.": 1e-9,
}

SCHEMA_VERSION = "1.0.0"
SLANTED_VERTICAL_COS_THRESHOLD = 0.999


# ---------------------------------------------------------------------------
# Safe STEP argument parser (handles nested parens, escaped quotes, tuples)
# ---------------------------------------------------------------------------

def _decode_step_string(raw: str) -> str:
    val = raw[1:-1] if len(raw) >= 2 and raw[0] == "'" and raw[-1] == "'" else raw
    val = val.replace("''", "'")
    val = re.sub(
        r"\\X\\([0-9A-Fa-f]{2})",
        lambda m: bytes.fromhex(m.group(1)).decode("latin1", errors="replace"),
        val,
    )
    val = re.sub(
        r"\\X2\\([0-9A-Fa-f]+)\\X0\\",
        lambda m: bytes.fromhex(m.group(1)).decode("utf-16-be", errors="replace"),
        val,
    )
    return val


def _parse_token(tok: str) -> Any:
    tok = tok.strip()
    if not tok or tok == "$" or tok == "*":
        return None
    if tok == ".T.":
        return True
    if tok == ".F.":
        return False
    if tok.startswith("'") and tok.endswith("'"):
        return _decode_step_string(tok)
    if tok.startswith("#") and tok[1:].isdigit():
        return int(tok[1:])
    if tok.startswith("(") and tok.endswith(")"):
        return split_step_args(tok[1:-1])
    m_typed = re.match(r"^([A-Z0-9_]+)\((.*)\)$", tok, re.DOTALL)
    if m_typed:
        return _parse_token(m_typed.group(2))
    try:
        if "." in tok or "E" in tok or "e" in tok:
            return float(tok)
        return int(tok)
    except ValueError:
        return tok


def split_step_args(raw_params: str) -> List[Any]:
    """Split top-level comma-separated STEP arguments without stripping sibling tuples."""
    tokens: List[str] = []
    current: List[str] = []
    depth = 0
    in_str = False
    i = 0
    n = len(raw_params)

    while i < n:
        ch = raw_params[i]
        if in_str:
            current.append(ch)
            if ch == "'":
                if i + 1 < n and raw_params[i + 1] == "'":
                    current.append("'")
                    i += 1
                else:
                    in_str = False
        else:
            if ch == "'":
                in_str = True
                current.append(ch)
            elif ch == "(":
                depth += 1
                current.append(ch)
            elif ch == ")":
                depth -= 1
                current.append(ch)
            elif ch == "," and depth == 0:
                tokens.append("".join(current).strip())
                current = []
            else:
                current.append(ch)
        i += 1

    tail = "".join(current).strip()
    if tail or tokens:
        tokens.append(tail)

    return [_parse_token(t) for t in tokens]


def entity_args(ent: Any) -> List[Any]:
    """Return safely parsed top-level arguments for a STEP entity."""
    if ent is None:
        return []
    raw = getattr(ent, "raw_params", "")
    return split_step_args(raw)


def entity_arg(ent: Any, idx: int, default: Any = None) -> Any:
    args = entity_args(ent)
    if 0 <= idx < len(args):
        return args[idx]
    return default


class _FallbackEntity:
    def __init__(self, express_id: int, entity_type: str, raw_params: str):
        self.express_id = express_id
        self.entity_type = entity_type.upper()
        self.raw_params = raw_params


class _FallbackSTEPParser:
    """Minimal fallback used only if ifc_analyzer_engine is not on disk."""

    def __init__(self, file_path: str):
        self.file_path = file_path
        self.schema = "UNKNOWN"
        self.entities: Dict[int, Any] = {}
        self.entities_by_type: Dict[str, List[Any]] = {}
        self._parse()

    def _parse(self) -> None:
        with open(self.file_path, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()

        h = re.search(r"HEADER;\s*(.*?)\s*ENDSEC;", content, re.DOTALL | re.IGNORECASE)
        if h:
            sm = re.search(r"FILE_SCHEMA\s*\(\s*\(\s*'([^']+)'", h.group(1), re.IGNORECASE)
            if sm:
                self.schema = sm.group(1).upper()

        d = re.search(r"DATA;\s*(.*?)\s*ENDSEC;", content, re.DOTALL | re.IGNORECASE)
        data_str = d.group(1) if d else content

        pattern = re.compile(r"#(\d+)\s*=\s*([A-Z0-9_]+)\s*\((.*?)\)\s*;", re.DOTALL | re.IGNORECASE)
        for m in pattern.finditer(data_str):
            eid = int(m.group(1))
            etype = m.group(2).upper()
            ent = _FallbackEntity(eid, etype, m.group(3))
            self.entities[eid] = ent
            self.entities_by_type.setdefault(etype, []).append(ent)

    def get_by_id(self, express_id: int) -> Optional[Any]:
        return self.entities.get(express_id)

    def get_by_type(self, entity_type: str) -> List[Any]:
        return self.entities_by_type.get(entity_type.upper(), [])


def _load_step(file_path: str) -> Any:
    if _USING_CANONICAL_PARSER and NativeSTEPParser is not None:
        return NativeSTEPParser(file_path)
    return _FallbackSTEPParser(file_path)


# ---------------------------------------------------------------------------
# 3D Linear Algebra helpers
# ---------------------------------------------------------------------------

def _v_add(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _v_sub(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _v_scale(v: Vec3, s: float) -> Vec3:
    return (v[0] * s, v[1] * s, v[2] * s)


def _v_dot(a: Vec3, b: Vec3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _v_cross(a: Vec3, b: Vec3) -> Vec3:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _v_len(v: Vec3) -> float:
    return math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])


def _v_norm(v: Vec3, fallback: Vec3 = (0.0, 0.0, 1.0)) -> Vec3:
    ln = _v_len(v)
    if ln < 1e-12:
        return fallback
    return (v[0] / ln, v[1] / ln, v[2] / ln)


def _v_round(v: Vec3, ndigits: int = 6) -> List[float]:
    return [round(v[0], ndigits), round(v[1], ndigits), round(v[2], ndigits)]


def _make_basis(z_raw: Optional[Vec3], x_raw: Optional[Vec3]) -> Mat3:
    z_axis = _v_norm(z_raw if z_raw is not None else (0.0, 0.0, 1.0), (0.0, 0.0, 1.0))
    if x_raw is None:
        # IFC default RefDirection orthogonal to z_axis
        ref = (1.0, 0.0, 0.0) if abs(z_axis[0]) < 0.9 else (0.0, 1.0, 0.0)
    else:
        ref = x_raw
    proj = _v_dot(ref, z_axis)
    x_orth = _v_sub(ref, _v_scale(z_axis, proj))
    if _v_len(x_orth) < 1e-9:
        alt = (1.0, 0.0, 0.0) if abs(z_axis[0]) < 0.9 else (0.0, 1.0, 0.0)
        x_orth = _v_sub(alt, _v_scale(z_axis, _v_dot(alt, z_axis)))
    x_axis = _v_norm(x_orth, (1.0, 0.0, 0.0))
    y_axis = _v_norm(_v_cross(z_axis, x_axis), (0.0, 1.0, 0.0))
    return (x_axis, y_axis, z_axis)


def _mat_mul_vec(m: Mat3, v: Vec3) -> Vec3:
    bx, by, bz = m
    return (
        v[0] * bx[0] + v[1] * by[0] + v[2] * bz[0],
        v[0] * bx[1] + v[1] * by[1] + v[2] * bz[1],
        v[0] * bx[2] + v[1] * by[2] + v[2] * bz[2],
    )


def _compose_transform(
    parent_o: Vec3, parent_m: Mat3, local_o: Vec3, local_m: Mat3
) -> Tuple[Vec3, Mat3]:
    world_o = _v_add(parent_o, _mat_mul_vec(parent_m, local_o))
    world_m = (
        _v_norm(_mat_mul_vec(parent_m, local_m[0]), (1.0, 0.0, 0.0)),
        _v_norm(_mat_mul_vec(parent_m, local_m[1]), (0.0, 1.0, 0.0)),
        _v_norm(_mat_mul_vec(parent_m, local_m[2]), (0.0, 0.0, 1.0)),
    )
    return world_o, world_m


def _identity_transform() -> Tuple[Vec3, Mat3]:
    return (0.0, 0.0, 0.0), ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def _transform_point(origin: Vec3, basis: Mat3, pt: Vec3) -> Vec3:
    return _v_add(origin, _mat_mul_vec(basis, pt))


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------------------
# IFC Reading Helpers
# ---------------------------------------------------------------------------

def _as_float(val: Any) -> Optional[float]:
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, (int, float)):
        return float(val)
    return None


def _get_point(step: Any, ref_id: Any, scale: float) -> Optional[Vec3]:
    if not isinstance(ref_id, int):
        return None
    ent = step.get_by_id(ref_id)
    if ent is None or ent.entity_type != "IFCCARTESIANPOINT":
        return None
    coords = entity_arg(ent, 0)
    if not isinstance(coords, list) or len(coords) < 2:
        return None
    x = _as_float(coords[0])
    y = _as_float(coords[1])
    z = _as_float(coords[2]) if len(coords) >= 3 else 0.0
    if x is None or y is None or z is None:
        return None
    return (x * scale, y * scale, z * scale)


def _get_direction(step: Any, ref_id: Any) -> Optional[Vec3]:
    if not isinstance(ref_id, int):
        return None
    ent = step.get_by_id(ref_id)
    if ent is None or ent.entity_type != "IFCDIRECTION":
        return None
    ratios = entity_arg(ent, 0)
    if not isinstance(ratios, list) or len(ratios) < 2:
        return None
    dx = _as_float(ratios[0])
    dy = _as_float(ratios[1])
    dz = _as_float(ratios[2]) if len(ratios) >= 3 else 0.0
    if dx is None or dy is None or dz is None:
        return None
    v = (dx, dy, dz)
    if _v_len(v) < 1e-12:
        return None
    return _v_norm(v)


def _get_axis2_placement(step: Any, ref_id: Any, scale: float) -> Tuple[Vec3, Mat3]:
    if not isinstance(ref_id, int):
        return _identity_transform()
    ent = step.get_by_id(ref_id)
    if ent is None:
        return _identity_transform()
    if ent.entity_type == "IFCAXIS2PLACEMENT3D":
        origin = _get_point(step, entity_arg(ent, 0), scale) or (0.0, 0.0, 0.0)
        z_dir = _get_direction(step, entity_arg(ent, 1))
        x_dir = _get_direction(step, entity_arg(ent, 2))
        return origin, _make_basis(z_dir, x_dir)
    if ent.entity_type == "IFCAXIS2PLACEMENT2D":
        origin = _get_point(step, entity_arg(ent, 0), scale) or (0.0, 0.0, 0.0)
        x_dir = _get_direction(step, entity_arg(ent, 1))
        return origin, _make_basis((0.0, 0.0, 1.0), x_dir)
    return _identity_transform()


def resolve_local_placement(
    step: Any,
    placement_id: Any,
    scale: float,
    visited: Optional[Set[int]] = None,
) -> Tuple[Vec3, Mat3]:
    if not isinstance(placement_id, int):
        return _identity_transform()
    if visited is None:
        visited = set()
    if placement_id in visited:
        return _identity_transform()
    visited.add(placement_id)

    ent = step.get_by_id(placement_id)
    if ent is None or ent.entity_type != "IFCLOCALPLACEMENT":
        return _identity_transform()

    parent_ref = entity_arg(ent, 0)
    rel_ref = entity_arg(ent, 1)
    local_o, local_m = _get_axis2_placement(step, rel_ref, scale)

    if not isinstance(parent_ref, int):
        return local_o, local_m

    parent_o, parent_m = resolve_local_placement(step, parent_ref, scale, visited)
    return _compose_transform(parent_o, parent_m, local_o, local_m)


def _extract_length_unit(step: Any) -> Tuple[str, Optional[float], List[str]]:
    """Return (original_length_unit, factor_to_meters, warnings). Never assumes units silently."""
    warnings: List[str] = []
    assignments = step.get_by_type("IFCUNITASSIGNMENT")
    for assign in assignments:
        unit_refs = entity_arg(assign, 0)
        if not isinstance(unit_refs, list):
            continue
        for uid in unit_refs:
            if not isinstance(uid, int):
                continue
            u = step.get_by_id(uid)
            if u is None:
                continue
            if u.entity_type == "IFCSIUNIT":
                utype = entity_arg(u, 1)
                prefix = entity_arg(u, 2)
                name = entity_arg(u, 3)
                if utype == ".LENGTHUNIT.":
                    prefix_str = str(prefix).upper() if prefix is not None else ""
                    name_str = str(name).replace(".", "").upper() if name else "UNKNOWN"
                    if name_str == "METRE":
                        if not prefix_str or prefix_str == "$":
                            return "METRE", 1.0, warnings
                        if prefix_str in SI_PREFIX_FACTORS:
                            clean_prefix = prefix_str.replace(".", "")
                            return f"{clean_prefix}_{name_str}", SI_PREFIX_FACTORS[prefix_str], warnings
                    warnings.append(f"Unrecognized SI length unit: {prefix_str} {name_str}")
                    return f"{prefix_str}_{name_str}".strip("_"), None, warnings
            elif u.entity_type == "IFCCONVERSIONBASEDUNIT":
                utype = entity_arg(u, 1)
                uname = str(entity_arg(u, 2) or "UNKNOWN").upper()
                factor_ref = entity_arg(u, 3)
                if utype == ".LENGTHUNIT." and isinstance(factor_ref, int):
                    mwu = step.get_by_id(factor_ref)
                    if mwu is not None and mwu.entity_type == "IFCMEASUREWITHUNIT":
                        val = _as_float(entity_arg(mwu, 0))
                        base_ref = entity_arg(mwu, 1)
                        base_factor = 1.0
                        if isinstance(base_ref, int):
                            bu = step.get_by_id(base_ref)
                            if bu is not None and bu.entity_type == "IFCSIUNIT":
                                bp = str(entity_arg(bu, 2) or "").upper()
                                base_factor = SI_PREFIX_FACTORS.get(bp, 1.0)
                        if val is not None:
                            return uname, val * base_factor, warnings

    warnings.append(
        "No LENGTHUNIT declared in IFCUNITASSIGNMENT. Coordinates cannot be reliably scaled to meters."
    )
    return "UNKNOWN", None, warnings


def _extract_property_sets(step: Any) -> Dict[int, Dict[str, Dict[str, Any]]]:
    result: Dict[int, Dict[str, Dict[str, Any]]] = {}
    for rel in step.get_by_type("IFCRELDEFINESBYPROPERTIES"):
        related = entity_arg(rel, 4)
        pdef_ref = entity_arg(rel, 5)
        if not isinstance(related, list) or not isinstance(pdef_ref, int):
            continue
        pdef = step.get_by_id(pdef_ref)
        if pdef is None or pdef.entity_type != "IFCPROPERTYSET":
            continue
        pset_name = entity_arg(pdef, 2)
        if not isinstance(pset_name, str) or not pset_name:
            continue
        props: Dict[str, Any] = {}
        prop_refs = entity_arg(pdef, 4)
        if isinstance(prop_refs, list):
            for pid in prop_refs:
                if not isinstance(pid, int):
                    continue
                pent = step.get_by_id(pid)
                if pent is None or pent.entity_type != "IFCPROPERTYSINGLEVALUE":
                    continue
                pname = entity_arg(pent, 0)
                pval = entity_arg(pent, 2)
                if isinstance(pname, str) and pname:
                    props[pname] = pval
        for oid in related:
            if isinstance(oid, int):
                result.setdefault(oid, {})[pset_name] = props
    return result


def _extract_materials(step: Any) -> Dict[int, str]:
    mat_by_elem: Dict[int, str] = {}

    def resolve_mat_name(ref_id: Any) -> Optional[str]:
        if not isinstance(ref_id, int):
            return None
        ent = step.get_by_id(ref_id)
        if ent is None:
            return None
        if ent.entity_type == "IFCMATERIAL":
            return entity_arg(ent, 0)
        if ent.entity_type == "IFCMATERIALPROFILESETUSAGE":
            return resolve_mat_name(entity_arg(ent, 0))
        if ent.entity_type == "IFCMATERIALPROFILESET":
            name = entity_arg(ent, 0)
            profs = entity_arg(ent, 2)
            if isinstance(profs, list) and profs:
                mp = step.get_by_id(profs[0]) if isinstance(profs[0], int) else None
                if mp is not None:
                    inner = resolve_mat_name(entity_arg(mp, 0))
                    if inner:
                        return inner
            return name
        if ent.entity_type == "IFCMATERIALLAYERSETUSAGE":
            return resolve_mat_name(entity_arg(ent, 0))
        if ent.entity_type == "IFCMATERIALLAYERSET":
            layers = entity_arg(ent, 0)
            if isinstance(layers, list) and layers:
                layer = step.get_by_id(layers[0]) if isinstance(layers[0], int) else None
                if layer is not None:
                    return resolve_mat_name(entity_arg(layer, 0))
            return entity_arg(ent, 1)
        if ent.entity_type == "IFCMATERIALLIST":
            mats = entity_arg(ent, 0)
            if isinstance(mats, list) and mats:
                return resolve_mat_name(mats[0])
        return None

    for rel in step.get_by_type("IFCRELASSOCIATESMATERIAL"):
        related = entity_arg(rel, 4)
        mat_ref = entity_arg(rel, 5)
        mat_name = resolve_mat_name(mat_ref)
        if isinstance(related, list) and mat_name:
            for eid in related:
                if isinstance(eid, int):
                    mat_by_elem[eid] = str(mat_name)
    return mat_by_elem


def _extract_storeys_and_containment(
    step: Any, scale: float
) -> Tuple[List[Dict[str, Any]], Dict[int, Dict[str, Any]]]:
    storeys_by_id: Dict[int, Dict[str, Any]] = {}
    for st in step.get_by_type("IFCBUILDINGSTOREY"):
        gid = entity_arg(st, 0) or ""
        name = entity_arg(st, 2) or f"Storey_{st.express_id}"
        placement_ref = entity_arg(st, 5)
        placed_o, _ = resolve_local_placement(step, placement_ref, scale)
        raw_elev = _as_float(entity_arg(st, 9))
        elev_m = raw_elev * scale if raw_elev is not None else placed_o[2]
        storeys_by_id[st.express_id] = {
            "express_id": st.express_id,
            "global_id": str(gid),
            "name": str(name),
            "elevation_m": round(elev_m, 6),
        }

    elem_to_storey: Dict[int, Dict[str, Any]] = {}
    for rel in step.get_by_type("IFCRELCONTAINEDINSPATIALSTRUCTURE"):
        related = entity_arg(rel, 4)
        struct_ref = entity_arg(rel, 5)
        if isinstance(struct_ref, int) and struct_ref in storeys_by_id and isinstance(related, list):
            for eid in related:
                if isinstance(eid, int):
                    elem_to_storey[eid] = storeys_by_id[struct_ref]

    storeys_sorted = sorted(storeys_by_id.values(), key=lambda s: s["elevation_m"])
    return storeys_sorted, elem_to_storey


def _extract_material_profile_map(step: Any) -> Dict[int, int]:
    """Map element express_id -> IfcProfileDef express_id from IfcMaterialProfileSetUsage."""
    out: Dict[int, int] = {}
    for rel in step.get_by_type("IFCRELASSOCIATESMATERIAL"):
        related = entity_arg(rel, 4)
        mat_ref = entity_arg(rel, 5)
        if not isinstance(related, list) or not isinstance(mat_ref, int):
            continue
        ent = step.get_by_id(mat_ref)
        if ent is None:
            continue
        if ent.entity_type == "IFCMATERIALPROFILESETUSAGE":
            ps_ref = entity_arg(ent, 0)
            ent = step.get_by_id(ps_ref) if isinstance(ps_ref, int) else None
        if ent is not None and ent.entity_type == "IFCMATERIALPROFILESET":
            mprofs = entity_arg(ent, 2)
            if isinstance(mprofs, list) and mprofs:
                mp = step.get_by_id(mprofs[0]) if isinstance(mprofs[0], int) else None
                if mp is not None and mp.entity_type == "IFCMATERIALPROFILE":
                    pref = entity_arg(mp, 2)
                    if isinstance(pref, int):
                        for eid in related:
                            if isinstance(eid, int):
                                out[eid] = pref
    return out


# ---------------------------------------------------------------------------
# Profile extraction (ObjectType -> ProfileDef -> PropertySets)
# ---------------------------------------------------------------------------

def _parse_profile_entity(step: Any, prof_ref: Any, scale: float) -> Dict[str, Any]:
    if not isinstance(prof_ref, int):
        return {"ifc_type": None, "entity_profile_name": None, "dimensions_m": {}, "constituents": []}
    ent = step.get_by_id(prof_ref)
    if ent is None:
        return {"ifc_type": None, "entity_profile_name": None, "dimensions_m": {}, "constituents": []}

    etype = ent.entity_type
    args = entity_args(ent)
    pname = args[1] if len(args) > 1 and isinstance(args[1], str) and args[1].strip() else None
    dims: Dict[str, float] = {}
    constituents: List[Dict[str, Any]] = []

    if etype == "IFCISHAPEPROFILEDEF":
        # (ProfileType, ProfileName, Position, OverallWidth, OverallDepth, WebThickness, FlangeThickness, FilletRadius)
        keys = [
            (3, "width"),
            (4, "depth"),
            (5, "web_thickness"),
            (6, "flange_thickness"),
            (7, "fillet_radius"),
        ]
        for idx, k in keys:
            v = _as_float(args[idx]) if idx < len(args) else None
            if v is not None:
                dims[k] = round(v * scale, 6)
    elif etype in ("IFCRECTANGLEPROFILEDEF", "IFCRECTANGLEHOLLOWPROFILEDEF"):
        # (ProfileType, ProfileName, Position, XDim, YDim [, WallThickness])
        for idx, k in [(3, "width"), (4, "depth"), (5, "wall_thickness")]:
            v = _as_float(args[idx]) if idx < len(args) else None
            if v is not None:
                dims[k] = round(v * scale, 6)
    elif etype in ("IFCCIRCLEPROFILEDEF", "IFCCIRCLEHOLLOWPROFILEDEF"):
        r = _as_float(args[3]) if len(args) > 3 else None
        if r is not None:
            dims["radius"] = round(r * scale, 6)
            dims["diameter"] = round(r * 2.0 * scale, 6)
        wt = _as_float(args[4]) if etype == "IFCCIRCLEHOLLOWPROFILEDEF" and len(args) > 4 else None
        if wt is not None:
            dims["wall_thickness"] = round(wt * scale, 6)
    elif etype in ("IFCLSHAPEPROFILEDEF", "IFCUSHAPEPROFILEDEF", "IFCTSHAPEPROFILEDEF", "IFCCSHAPEPROFILEDEF"):
        # Basic overall Depth (idx 3) and Width (idx 4) for standard parametric profiles
        for idx, k in [(3, "depth"), (4, "width"), (5, "web_thickness"), (6, "flange_thickness")]:
            v = _as_float(args[idx]) if idx < len(args) else None
            if v is not None:
                dims[k] = round(v * scale, 6)
    elif etype == "IFCCOMPOSITEPROFILEDEF":
        # (ProfileType, ProfileName, Profiles, Label)
        sub_refs = args[2] if len(args) > 2 and isinstance(args[2], list) else []
        label = args[3] if len(args) > 3 and isinstance(args[3], str) and args[3].strip() else None
        if not pname and label:
            pname = label
        for sref in sub_refs:
            constituents.append(_parse_profile_entity(step, sref, scale))
    elif etype in ("IFCDERIVEDPROFILEDEF",):
        # (ProfileType, ProfileName, ParentProfile, Operator, Label)
        parent_info = _parse_profile_entity(step, args[2] if len(args) > 2 else None, scale)
        if not pname:
            pname = parent_info.get("entity_profile_name")
        dims = dict(parent_info.get("dimensions_m") or {})
        constituents = list(parent_info.get("constituents") or [])
    elif etype in ("IFCARBITRARYCLOSEDPROFILEDEF", "IFCARBITRARYPROFILEDEFWITHVOIDS"):
        # Extract 2D outer curve bounding dimensions as secondary geometry reference
        curve_ref = args[2] if len(args) > 2 else None
        pts2 = _extract_polyline_points(step, curve_ref, scale)
        if pts2:
            xs = [p[0] for p in pts2]
            ys = [p[1] for p in pts2]
            dims["bbox_width"] = round(max(xs) - min(xs), 6)
            dims["bbox_depth"] = round(max(ys) - min(ys), 6)

    return {
        "ifc_type": etype,
        "entity_profile_name": pname,
        "dimensions_m": dims,
        "constituents": constituents,
    }


def _resolve_profile(
    step: Any,
    object_type: Optional[str],
    prof_ref: Optional[int],
    psets: Dict[str, Dict[str, Any]],
    scale: float,
) -> Dict[str, Any]:
    """
    Resolve profile name and dimensions in strict priority order:
      1. IfcElement.ObjectType
      2. Profile representation entity (IfcIShapeProfileDef, IfcRectangleProfileDef,
         IfcCompositeProfileDef, IfcCircleProfileDef, etc.)
      3. PropertySets (Pset_TQS_Geometria, Pset_BeamCommon, Pset_ColumnCommon)
    Never uses IfcRoot.Name (bar ID like 'Viga V1') as profile name.
    """
    ent_info = _parse_profile_entity(step, prof_ref, scale)
    dims = dict(ent_info.get("dimensions_m") or {})
    ifc_type = ent_info.get("ifc_type")
    constituents = ent_info.get("constituents") or []

    clean_obj = object_type.strip() if isinstance(object_type, str) and object_type.strip() else None
    ent_pname = ent_info.get("entity_profile_name")

    profile_name: Optional[str] = None
    name_source = "MISSING"
    provenance = "missing"

    if clean_obj:
        profile_name = clean_obj
        name_source = "ObjectType"
        provenance = "declared_ifc"
    elif ent_pname:
        profile_name = ent_pname
        name_source = ifc_type or "ProfileDef"
        provenance = "declared_ifc"
    else:
        for pset_name in ("Pset_BeamCommon", "Pset_ColumnCommon", "Pset_TQS_Geometria"):
            ps = psets.get(pset_name) or {}
            ref_val = ps.get("Reference")
            if isinstance(ref_val, str) and ref_val.strip():
                profile_name = ref_val.strip()
                name_source = pset_name
                provenance = "declared_ifc"
                break

    # Supplement missing dimensions from Pset_TQS_Geometria if absent
    tqs_geo = psets.get("Pset_TQS_Geometria") or {}
    if "width" not in dims:
        for k in ("Largura", "Dimensao_b1"):
            v = _as_float(tqs_geo.get(k))
            if v is not None:
                dims["width"] = round(v * scale, 6)
                break
    if "depth" not in dims:
        for k in ("Altura", "Dimensao_h1"):
            v = _as_float(tqs_geo.get(k))
            if v is not None:
                dims["depth"] = round(v * scale, 6)
                break

    if profile_name is None and dims:
        provenance = "computed_from_geometry"

    return {
        "name": profile_name,
        "name_source": name_source,
        "ifc_type": ifc_type,
        "entity_profile_name": ent_pname,
        "dimensions_m": dims,
        "constituents": constituents,
        "provenance": provenance,
    }


# ---------------------------------------------------------------------------
# Axis & Extrusion Extraction (handles MappedItem, ExtrudedAreaSolid, Curves)
# ---------------------------------------------------------------------------

def _extract_polyline_points(step: Any, curve_ref: Any, scale: float) -> List[Vec3]:
    if not isinstance(curve_ref, int):
        return []
    ent = step.get_by_id(curve_ref)
    if ent is None:
        return []

    if ent.entity_type == "IFCPOLYLINE":
        pt_refs = entity_arg(ent, 0)
        if not isinstance(pt_refs, list):
            return []
        pts: List[Vec3] = []
        for pid in pt_refs:
            p = _get_point(step, pid, scale)
            if p is not None:
                pts.append(p)
        return pts

    if ent.entity_type == "IFCTRIMMEDCURVE":
        basis_ref = entity_arg(ent, 0)
        trim1 = entity_arg(ent, 1)
        trim2 = entity_arg(ent, 2)
        p1 = _extract_trim_point(step, basis_ref, trim1, scale)
        p2 = _extract_trim_point(step, basis_ref, trim2, scale)
        if p1 is not None and p2 is not None:
            return [p1, p2]

    if ent.entity_type == "IFCLINE":
        p0 = _get_point(step, entity_arg(ent, 0), scale)
        vec_ref = entity_arg(ent, 1)
        if p0 is not None and isinstance(vec_ref, int):
            vec_ent = step.get_by_id(vec_ref)
            if vec_ent is not None and vec_ent.entity_type == "IFCVECTOR":
                d = _get_direction(step, entity_arg(vec_ent, 0))
                mag = _as_float(entity_arg(vec_ent, 1)) or 1.0
                if d is not None:
                    return [p0, _v_add(p0, _v_scale(d, mag * scale))]

    if ent.entity_type == "IFCINDEXEDPOLYCURVE":
        pts_list_ref = entity_arg(ent, 0)
        if isinstance(pts_list_ref, int):
            pl = step.get_by_id(pts_list_ref)
            if pl is not None and pl.entity_type in ("IFCCARTESIANPOINTLIST3D", "IFCCARTESIANPOINTLIST2D"):
                coord_list = entity_arg(pl, 0)
                if isinstance(coord_list, list):
                    out: List[Vec3] = []
                    for c in coord_list:
                        if isinstance(c, list) and len(c) >= 2:
                            x = _as_float(c[0]) or 0.0
                            y = _as_float(c[1]) or 0.0
                            z = _as_float(c[2]) if len(c) >= 3 else 0.0
                            out.append((x * scale, y * scale, z * scale))
                    return out

    return []


def _extract_trim_point(step: Any, basis_ref: Any, trim_list: Any, scale: float) -> Optional[Vec3]:
    if not isinstance(trim_list, list):
        return None
    for item in trim_list:
        if isinstance(item, int):
            p = _get_point(step, item, scale)
            if p is not None:
                return p
            # Parameter index or entity reference fallback
            ent = step.get_by_id(item)
            if ent is not None and ent.entity_type == "IFCPOINTONCURVE":
                return _eval_point_on_curve(step, ent, scale)
        elif isinstance(item, (float, int)):
            if isinstance(basis_ref, int):
                return _eval_curve_param(step, basis_ref, float(item), scale)
    return None


def _eval_curve_param(step: Any, curve_ref: int, param: float, scale: float) -> Optional[Vec3]:
    c_ent = step.get_by_id(curve_ref)
    if c_ent is None:
        return None
    if c_ent.entity_type == "IFCLINE":
        p0 = _get_point(step, entity_arg(c_ent, 0), scale)
        vec_ref = entity_arg(c_ent, 1)
        if p0 is not None and isinstance(vec_ref, int):
            vec_ent = step.get_by_id(vec_ref)
            if vec_ent is not None and vec_ent.entity_type == "IFCVECTOR":
                d = _get_direction(step, entity_arg(vec_ent, 0))
                mag = _as_float(entity_arg(vec_ent, 1)) or 1.0
                if d is not None:
                    return _v_add(p0, _v_scale(d, param * mag * scale))
    elif c_ent.entity_type == "IFCPOLYLINE":
        pts = _extract_polyline_points(step, curve_ref, scale)
        if len(pts) >= 2:
            if param <= 0.0:
                return pts[0]
            if param >= len(pts) - 1:
                return pts[-1]
            idx = int(math.floor(param))
            t = param - idx
            return _v_add(pts[idx], _v_scale(_v_sub(pts[idx + 1], pts[idx]), t))
    return None


def _eval_point_on_curve(step: Any, ent: Any, scale: float) -> Optional[Vec3]:
    basis_ref = entity_arg(ent, 0)
    param = _as_float(entity_arg(ent, 1))
    if isinstance(basis_ref, int) and param is not None:
        return _eval_curve_param(step, basis_ref, param, scale)
    return None


def _extract_edge_endpoints(step: Any, edge_ref: Any, scale: float) -> Optional[Tuple[Vec3, Vec3]]:
    if not isinstance(edge_ref, int):
        return None
    ent = step.get_by_id(edge_ref)
    if ent is None or ent.entity_type not in ("IFCEDGE", "IFCEDGECURVE", "IFCORIENTEDEDGE"):
        return None

    def vertex_pt(vref: Any) -> Optional[Vec3]:
        if not isinstance(vref, int):
            return None
        vent = step.get_by_id(vref)
        if vent is None or vent.entity_type != "IFCVERTEXPOINT":
            return None
        geom_ref = entity_arg(vent, 0)
        if not isinstance(geom_ref, int):
            return None
        gent = step.get_by_id(geom_ref)
        if gent is None:
            return None
        if gent.entity_type == "IFCCARTESIANPOINT":
            return _get_point(step, geom_ref, scale)
        if gent.entity_type == "IFCPOINTONCURVE":
            return _eval_point_on_curve(step, gent, scale)
        return None

    if ent.entity_type == "IFCORIENTEDEDGE":
        base_edge = entity_arg(ent, 2)
        orient = entity_arg(ent, 3)
        res = _extract_edge_endpoints(step, base_edge, scale)
        if res is None:
            return None
        return (res[1], res[0]) if orient is False else res

    p0 = vertex_pt(entity_arg(ent, 0))
    p1 = vertex_pt(entity_arg(ent, 1))
    if p0 is not None and p1 is not None:
        return p0, p1
    return None


def _compute_cross_section_rotation(
    start_m: Vec3,
    end_m: Vec3,
    prof_x_world: Vec3,
    prof_y_world: Vec3,
    is_column: bool,
) -> Tuple[float, bool]:
    """
    Compute (cross_section_rotation_rad, is_slanted).
    - Vertical column: angle of profile X-axis in global XY plane.
    - Beam / slanted column: signed angle of profile Y-axis relative to projected global +Z.
    """
    axis = _v_sub(end_m, start_m)
    length = _v_len(axis)
    if length < 1e-9:
        return 0.0, False
    axis_u = _v_scale(axis, 1.0 / length)
    cos_z = abs(axis_u[2])
    is_vertical = cos_z >= SLANTED_VERTICAL_COS_THRESHOLD

    if is_column and is_vertical:
        # Angle of profile local X in XY plane
        return math.atan2(prof_x_world[1], prof_x_world[0]), False

    is_slanted = is_column and not is_vertical
    global_up: Vec3 = (0.0, 0.0, 1.0)
    proj_up = _v_sub(global_up, _v_scale(axis_u, _v_dot(global_up, axis_u)))
    if _v_len(proj_up) < 1e-6:
        # Nearly vertical beam fallback reference
        proj_up = (0.0, 1.0, 0.0)
    ref_up = _v_norm(proj_up)
    proj_py = _v_sub(prof_y_world, _v_scale(axis_u, _v_dot(prof_y_world, axis_u)))
    if _v_len(proj_py) < 1e-6:
        return 0.0, is_slanted
    py_u = _v_norm(proj_py)
    sin_a = _v_dot(axis_u, _v_cross(ref_up, py_u))
    cos_a = _v_dot(ref_up, py_u)
    return math.atan2(sin_a, cos_a), is_slanted


def _extract_representation_geometry(
    step: Any,
    shape_ref: Any,
    elem_o: Vec3,
    elem_m: Mat3,
    scale: float,
    visited_items: Optional[Set[int]] = None,
) -> Dict[str, Any]:
    """
    Walk all ShapeRepresentations (Body, Axis, Edge) and resolve MappedItem recursively.
    Returns exact world start/end, profile ref, profile world X/Y axes, and source method.
    """
    if visited_items is None:
        visited_items = set()

    result: Dict[str, Any] = {
        "extrusion": None,
        "axis": None,
        "has_brep": False,
        "shape_entities": [],
    }

    if not isinstance(shape_ref, int):
        return result
    pds = step.get_by_id(shape_ref)
    if pds is None:
        return result

    repr_refs: List[int] = []
    if pds.entity_type == "IFCPRODUCTDEFINITIONSHAPE":
        r = entity_arg(pds, 2)
        if isinstance(r, list):
            repr_refs = [x for x in r if isinstance(x, int)]
    elif pds.entity_type == "IFCSHAPEREPRESENTATION":
        repr_refs = [shape_ref]

    def walk_item(item_id: int, cur_o: Vec3, cur_m: Mat3, repr_id: str) -> None:
        if item_id in visited_items:
            return
        visited_items.add(item_id)
        item = step.get_by_id(item_id)
        if item is None:
            return
        itype = item.entity_type
        result["shape_entities"].append(itype)

        if itype == "IFCMAPPEDITEM":
            src_ref = entity_arg(item, 0)
            tgt_ref = entity_arg(item, 1)
            if not isinstance(src_ref, int):
                return
            src = step.get_by_id(src_ref)
            if src is None or src.entity_type != "IFCREPRESENTATIONMAP":
                return
            map_origin_ref = entity_arg(src, 0)
            map_repr_ref = entity_arg(src, 1)
            map_o, map_m = _get_axis2_placement(step, map_origin_ref, scale)

            tgt_o, tgt_m = _identity_transform()
            if isinstance(tgt_ref, int):
                tgt = step.get_by_id(tgt_ref)
                if tgt is not None and tgt.entity_type.startswith("IFCCARTESIANTRANSFORMATIONOPERATOR"):
                    ax1 = _get_direction(step, entity_arg(tgt, 0))
                    ax2 = _get_direction(step, entity_arg(tgt, 1))
                    loc = _get_point(step, entity_arg(tgt, 2), scale) or (0.0, 0.0, 0.0)
                    ax3 = _get_direction(step, entity_arg(tgt, 4))
                    z_dir = ax3 if ax3 is not None else (_v_cross(ax1, ax2) if ax1 and ax2 else (0.0, 0.0, 1.0))
                    tgt_o = loc
                    tgt_m = _make_basis(z_dir, ax1)

            next_o, next_m = _compose_transform(cur_o, cur_m, tgt_o, tgt_m)
            next_o, next_m = _compose_transform(next_o, next_m, map_o, map_m)

            if isinstance(map_repr_ref, int):
                mrep = step.get_by_id(map_repr_ref)
                if mrep is not None and mrep.entity_type == "IFCSHAPEREPRESENTATION":
                    m_items = entity_arg(mrep, 3)
                    m_id = str(entity_arg(mrep, 1) or repr_id)
                    if isinstance(m_items, list):
                        for sub_id in m_items:
                            if isinstance(sub_id, int):
                                walk_item(sub_id, next_o, next_m, m_id)
            return

        if itype == "IFCEXTRUDEDAREASOLID" and result["extrusion"] is None:
            prof_ref = entity_arg(item, 0)
            pos_ref = entity_arg(item, 1)
            dir_ref = entity_arg(item, 2)
            depth_raw = _as_float(entity_arg(item, 3))
            if depth_raw is None or depth_raw <= 0.0:
                return
            depth_m = depth_raw * scale
            pos_o, pos_m = _get_axis2_placement(step, pos_ref, scale)
            ext_dir_local = _get_direction(step, dir_ref) or (0.0, 0.0, 1.0)

            solid_o, solid_m = _compose_transform(cur_o, cur_m, pos_o, pos_m)
            ext_dir_world = _v_norm(_mat_mul_vec(solid_m, ext_dir_local))
            end_world = _v_add(solid_o, _v_scale(ext_dir_world, depth_m))

            result["extrusion"] = {
                "method": "IfcExtrudedAreaSolid",
                "start_m": solid_o,
                "end_m": end_world,
                "length_m": _v_len(_v_sub(end_world, solid_o)),
                "profile_ref": prof_ref if isinstance(prof_ref, int) else None,
                "prof_x_world": solid_m[0],
                "prof_y_world": solid_m[1],
                "axis_z_world": solid_m[2],
            }
            return

        if itype in ("IFCFACEBASEDSURFACEMODEL", "IFCFACETEDBREP", "IFCSHELLBASEDSURFACEMODEL", "IFCTRIANGULATEDFACESET"):
            result["has_brep"] = True
            return

        if itype in ("IFCEDGE", "IFCEDGECURVE", "IFCORIENTEDEDGE") and result["axis"] is None:
            ep = _extract_edge_endpoints(step, item_id, scale)
            if ep is not None:
                p0 = _transform_point(cur_o, cur_m, ep[0])
                p1 = _transform_point(cur_o, cur_m, ep[1])
                result["axis"] = {
                    "method": itype,
                    "start_m": p0,
                    "end_m": p1,
                    "length_m": _v_len(_v_sub(p1, p0)),
                    "prof_x_world": cur_m[0],
                    "prof_y_world": cur_m[1],
                }
            return

        if itype == "IFCTOPOLOGYREPRESENTATION":
            return

        if itype in ("IFCPOLYLINE", "IFCTRIMMEDCURVE", "IFCLINE", "IFCINDEXEDPOLYCURVE") and result["axis"] is None:
            pts = _extract_polyline_points(step, item_id, scale)
            if len(pts) >= 2:
                p0 = _transform_point(cur_o, cur_m, pts[0])
                p1 = _transform_point(cur_o, cur_m, pts[-1])
                result["axis"] = {
                    "method": itype,
                    "start_m": p0,
                    "end_m": p1,
                    "length_m": _v_len(_v_sub(p1, p0)),
                    "prof_x_world": cur_m[0],
                    "prof_y_world": cur_m[1],
                }

    for r_id in repr_refs:
        rep = step.get_by_id(r_id)
        if rep is None or rep.entity_type not in ("IFCSHAPEREPRESENTATION", "IFCTOPOLOGYREPRESENTATION"):
            continue
        repr_id = str(entity_arg(rep, 1) or "")
        items = entity_arg(rep, 3)
        if isinstance(items, list):
            for iid in items:
                if isinstance(iid, int):
                    walk_item(iid, elem_o, elem_m, repr_id)

    return result


# ---------------------------------------------------------------------------
# Main extraction pipeline
# ---------------------------------------------------------------------------

def extract_cype3d_bars(ifc_path: Path) -> Dict[str, Any]:
    if not ifc_path.exists():
        raise FileNotFoundError(f"IFC file not found: {ifc_path}")

    sha_before = _sha256_file(ifc_path)
    step = _load_step(str(ifc_path))

    unit_name, length_factor, unit_warnings = _extract_length_unit(step)
    scale = length_factor if length_factor is not None else 1.0

    storeys, elem_to_storey = _extract_storeys_and_containment(step, scale)
    elem_psets = _extract_property_sets(step)
    elem_materials = _extract_materials(step)
    elem_mat_profiles = _extract_material_profile_map(step)

    target_types = (
        ("IFCBEAM", "BEAM"),
        ("IFCCOLUMN", "COLUMN"),
        ("IFCSTRUCTURALCURVEMEMBER", None),
    )

    bars: List[Dict[str, Any]] = []
    skipped: List[Dict[str, Any]] = []

    for ifc_class, default_cat in target_types:
        for ent in step.get_by_type(ifc_class):
            args = entity_args(ent)
            gid = str(args[0]) if len(args) > 0 and args[0] is not None else ""
            name = str(args[2]) if len(args) > 2 and args[2] is not None else f"{ifc_class}_{ent.express_id}"
            object_type = str(args[4]) if len(args) > 4 and isinstance(args[4], str) else None
            placement_ref = args[5] if len(args) > 5 else None
            shape_ref = args[6] if len(args) > 6 else None

            if not gid:
                skipped.append({
                    "express_id": ent.express_id,
                    "ifc_class": ifc_class,
                    "name": name,
                    "reason": "MISSING_GLOBAL_ID",
                })
                continue

            if length_factor is None:
                skipped.append({
                    "global_id": gid,
                    "express_id": ent.express_id,
                    "ifc_class": ifc_class,
                    "name": name,
                    "reason": "UNKNOWN_LENGTH_UNIT",
                })
                continue

            elem_o, elem_m = resolve_local_placement(step, placement_ref, scale)
            geo = _extract_representation_geometry(step, shape_ref, elem_o, elem_m, scale)

            ext = geo["extrusion"]
            ax = geo["axis"]
            chosen = ext if ext is not None else ax

            if chosen is None:
                reason = "NON_EXTRUDED_REPRESENTATION" if geo["has_brep"] else "UNRESOLVED_GEOMETRY"
                skipped.append({
                    "global_id": gid,
                    "express_id": ent.express_id,
                    "ifc_class": ifc_class,
                    "name": name,
                    "reason": reason,
                    "shape_entities": geo["shape_entities"],
                })
                continue

            start_m: Vec3 = chosen["start_m"]
            end_m: Vec3 = chosen["end_m"]
            length_m: float = chosen["length_m"]

            if length_m < 1e-4:
                skipped.append({
                    "global_id": gid,
                    "express_id": ent.express_id,
                    "ifc_class": ifc_class,
                    "name": name,
                    "reason": "ZERO_LENGTH_ELEMENT",
                })
                continue

            # Determine category (for IfcStructuralCurveMember inspect orientation/PredefinedType)
            category = default_cat
            if category is None:
                axis_u = _v_norm(_v_sub(end_m, start_m))
                if abs(axis_u[2]) >= SLANTED_VERTICAL_COS_THRESHOLD:
                    category = "COLUMN"
                else:
                    category = "BEAM"

            is_column = category == "COLUMN"
            rot_rad, is_slanted = _compute_cross_section_rotation(
                start_m,
                end_m,
                chosen["prof_x_world"],
                chosen["prof_y_world"],
                is_column,
            )

            # Profile lookup: representation SweptArea first, then IfcMaterialProfileSet
            prof_ref = ext["profile_ref"] if ext is not None else elem_mat_profiles.get(ent.express_id)
            psets = elem_psets.get(ent.express_id) or {}
            profile = _resolve_profile(step, object_type, prof_ref, psets, scale)

            warnings: List[str] = []
            if not profile["name"]:
                warnings.append("PROFILE_NAME_MISSING")
            if ext is None and ax is not None:
                warnings.append(f"AXIS_ONLY_GEOMETRY:{chosen['method']}")

            storey = elem_to_storey.get(ent.express_id)
            bar_dir = _v_norm(_v_sub(end_m, start_m))

            bars.append({
                "global_id": gid,
                "express_id": ent.express_id,
                "ifc_class": ifc_class,
                "category": category,
                "name": name,
                "object_type": object_type,
                "storey_name": storey["name"] if storey else None,
                "material_name": elem_materials.get(ent.express_id),
                "start_m": _v_round(start_m, 6),
                "end_m": _v_round(end_m, 6),
                "length_m": round(length_m, 6),
                "axis_direction": _v_round(bar_dir, 6),
                "local_x_axis": _v_round(chosen["prof_x_world"], 6),
                "local_y_axis": _v_round(chosen["prof_y_world"], 6),
                "cross_section_rotation_rad": round(rot_rad, 6),
                "is_slanted": is_slanted,
                "geometry_method": chosen["method"],
                "profile": profile,
                "warnings": warnings,
            })

    sha_after = _sha256_file(ifc_path)
    source_unchanged = sha_before == sha_after

    total_beams = sum(1 for b in bars if b["category"] == "BEAM")
    total_cols = sum(1 for b in bars if b["category"] == "COLUMN")
    distinct_profiles = sorted({b["profile"]["name"] for b in bars if b["profile"]["name"]})

    return {
        "schema_version": SCHEMA_VERSION,
        "source": {
            "file_name": ifc_path.name,
            "sha256": sha_before,
            "source_unchanged": source_unchanged,
            "ifc_schema": getattr(step, "schema", "UNKNOWN"),
            "original_length_unit": unit_name,
            "length_factor_to_meters": length_factor,
            "parser_backend": "ifc_analyzer.parsers.step_reader" if _USING_CANONICAL_PARSER else "fallback_step",
            "extracted_at": datetime.now(timezone.utc).isoformat(),
            "warnings": unit_warnings,
        },
        "levels": storeys,
        "bars": bars,
        "skipped": skipped,
        "summary": {
            "total_bars": len(bars),
            "total_beams": total_beams,
            "total_columns": total_cols,
            "skipped_count": len(skipped),
            "distinct_profiles_count": len(distinct_profiles),
            "distinct_profiles": distinct_profiles,
            "native_element_creation_verified": False,
        },
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Extract CYPE 3D IFC structural bars (IfcBeam/IfcColumn/IfcStructuralCurveMember) to SI JSON for pyRevit."
    )
    parser.add_argument("input_ifc", help="Path to source IFC file (read-only).")
    parser.add_argument(
        "-o",
        "--output",
        help="Output JSON path (defaults to <input_stem>_cype3d_bars.json next to input).",
    )
    args = parser.parse_args(argv)

    ifc_path = Path(args.input_ifc).resolve()
    if not ifc_path.exists():
        print(f"[ERROR] Input IFC not found: {ifc_path}", file=sys.stderr)
        return 1

    out_path = (
        Path(args.output).resolve()
        if args.output
        else ifc_path.with_name(f"{ifc_path.stem}_cype3d_bars.json")
    )

    payload = extract_cype3d_bars(ifc_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    s = payload["summary"]
    print(
        f"[OK] Extracted {s['total_bars']} bars ({s['total_beams']} beams, {s['total_columns']} columns), "
        f"{s['skipped_count']} skipped, {s['distinct_profiles_count']} distinct profiles -> {out_path}"
    )
    if payload["source"]["warnings"]:
        for w in payload["source"]["warnings"]:
            print(f"[WARNING] {w}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
