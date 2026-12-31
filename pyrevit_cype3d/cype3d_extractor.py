#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Extrator de barras IFC (STEP ISO-10303-21) -> JSON de intercâmbio para o pyRevit.

Versão 2 (CPython 3, sem dependências externas).

Regras:
- Coordenadas vêm da cadeia real de IfcLocalPlacement (com rotação) e da geometria
  do elemento: linha de eixo (IfcPolyline em 'Axis') ou sólido extrudado (IfcExtrudedAreaSolid).
- Sem valores padrão: elemento sem geometria verificável vai para 'skipped' com motivo.
- Perfil: 1) ObjectType, 2) nome da entidade de perfil (IfcIShapeProfileDef etc.).
  Nome do elemento (Name) nunca é usado como perfil.
- Unidades: IfcSIUnit de comprimento com prefixo (MILLI). Sem unidade declarada, nenhum elemento
  é convertido: todos vão para 'skipped' com motivo UNIDADE_NAO_DECLARADA (PROJECT_DIRECTIVES §5).
- Eixo: a linha de eixo passa pelo centro da seção no plano do perfil (Position do perfil ou
  centroide do polígono). Perfis compostos sem cálculo de centro ficam com confiança BAIXA.
- native_element_creation_verified é sempre False até validação no Revit 2026.2.
"""

import os
import re
import sys
import json
import math
import logging
from typing import Any, Dict, List, Optional, Tuple

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("cype3d_extractor")

TARGET_CLASSES = ("IFCBEAM", "IFCCOLUMN", "IFCMEMBER", "IFCSTRUCTURALCURVEMEMBER")
PREFIX_SCALE = {None: 1.0, "MILLI": 0.001, "CENTI": 0.01, "KILO": 1000.0}

Vec3 = Tuple[float, float, float]
Matrix = List[List[float]]


class Ref:
    __slots__ = ("id",)

    def __init__(self, ident: int):
        self.id = ident

    def __repr__(self) -> str:  # pragma: no cover - depuração
        return "#%d" % self.id


# ---------------------------------------------------------------------------
# Leitura STEP
# ---------------------------------------------------------------------------

class _ArgParser:
    """Parser recursivo para a lista de atributos de uma entidade STEP."""

    NUM = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[Ee][-+]?\d+)?")
    IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")

    def __init__(self, text: str):
        self.s = text
        self.i = 0

    def _ws(self) -> None:
        while self.i < len(self.s) and self.s[self.i] in " \t\r\n":
            self.i += 1

    def value(self) -> Any:
        self._ws()
        c = self.s[self.i]
        if c == "(":
            self.i += 1
            items: List[Any] = []
            while True:
                self._ws()
                if self.s[self.i] == ")":
                    self.i += 1
                    return items
                items.append(self.value())
                self._ws()
                if self.s[self.i] == ",":
                    self.i += 1
        if c == "'":
            self.i += 1
            buf: List[str] = []
            while True:
                ch = self.s[self.i]
                if ch == "'":
                    if self.i + 1 < len(self.s) and self.s[self.i + 1] == "'":
                        buf.append("'")
                        self.i += 2
                        continue
                    self.i += 1
                    return "".join(buf)
                buf.append(ch)
                self.i += 1
        if c == "#":
            m = re.compile(r"#(\d+)").match(self.s, self.i)
            self.i = m.end()
            return Ref(int(m.group(1)))
        if c in "$*":
            self.i += 1
            return None
        if c == "." and not self.s[self.i + 1].isdigit():
            end = self.s.index(".", self.i + 1)
            token = self.s[self.i + 1:end]
            self.i = end + 1
            return token
        m = self.NUM.match(self.s, self.i)
        if m and (c.isdigit() or c in "+-."):
            self.i = m.end()
            return float(m.group(0))
        m = self.IDENT.match(self.s, self.i)
        if m:
            name = m.group(0)
            self.i = m.end()
            self._ws()
            if self.s[self.i] == "(":
                inner = self.value()
                return ("TYPED", name, inner)
            return ("NAME", name)
        raise ValueError("token inesperado na posição %d: %r" % (self.i, self.s[self.i:self.i + 20]))


def _split_records(text: str) -> List[str]:
    start = text.find("DATA;")
    if start < 0:
        raise ValueError("Seção DATA não encontrada: arquivo STEP inválido")
    end = text.find("ENDSEC;", start)
    body = text[start + 5:end if end > 0 else len(text)]
    records: List[str] = []
    cur: List[str] = []
    in_str = False
    for ch in body:
        if ch == "'":
            in_str = not in_str
        if ch == ";" and not in_str:
            records.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    return [r for r in records if r.startswith("#")]


_REC_RE = re.compile(r"^#(\d+)\s*=\s*([A-Z0-9_]+)\s*\((.*)\)\s*$", re.S)


class StepModel:
    def __init__(self, text: str):
        self.schema = "UNKNOWN"
        m = re.search(r"FILE_SCHEMA\s*\(\s*\(\s*'([^']+)'", text)
        if m:
            self.schema = m.group(1).upper()
        self.ents: Dict[int, Tuple[str, List[Any]]] = {}
        self.by_type: Dict[str, List[int]] = {}
        for rec in _split_records(text):
            m = _REC_RE.match(rec)
            if not m:
                continue
            ident, etype, args_text = int(m.group(1)), m.group(2), m.group(3)
            try:
                args = _ArgParser("(" + args_text + ")").value()
            except Exception:
                continue
            self.ents[ident] = (etype, args)
            self.by_type.setdefault(etype, []).append(ident)

    def get(self, ref: Any) -> Optional[Tuple[str, List[Any]]]:
        if isinstance(ref, Ref):
            return self.ents.get(ref.id)
        return None

    def type_of(self, ref: Any) -> Optional[str]:
        e = self.get(ref)
        return e[0] if e else None


# ---------------------------------------------------------------------------
# Álgebra 3D (sem numpy)
# ---------------------------------------------------------------------------

def _norm(v: Vec3) -> Vec3:
    l = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    if l == 0:
        raise ValueError("vetor nulo")
    return (v[0] / l, v[1] / l, v[2] / l)


def _dot(a: Vec3, b: Vec3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a: Vec3, b: Vec3) -> Vec3:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _matmul(a: Matrix, b: Matrix) -> Matrix:
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def _apply(m: Matrix, p: Vec3) -> Vec3:
    return (
        m[0][0] * p[0] + m[0][1] * p[1] + m[0][2] * p[2] + m[0][3],
        m[1][0] * p[0] + m[1][1] * p[1] + m[1][2] * p[2] + m[1][3],
        m[2][0] * p[0] + m[2][1] * p[1] + m[2][2] * p[2] + m[2][3],
    )


def _apply_dir(m: Matrix, v: Vec3) -> Vec3:
    return (
        m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2],
        m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2],
        m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2],
    )


def _polygon_centroid(pts: List[Tuple[float, float]]) -> Tuple[float, float, float]:
    """Centroide e área orientada de um polígono 2D (fórmula do polígono de Green)."""
    a = 0.0
    cx = 0.0
    cy = 0.0
    n = len(pts)
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        cross = x0 * y1 - x1 * y0
        a += cross
        cx += (x0 + x1) * cross
        cy += (y0 + y1) * cross
    a *= 0.5
    if abs(a) < 1e-12:
        return 0.0, 0.0, 0.0
    return cx / (6.0 * a), cy / (6.0 * a), a


def _identity() -> Matrix:
    return [[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0], [0.0, 0.0, 1.0, 0.0], [0.0, 0.0, 0.0, 1.0]]


# ---------------------------------------------------------------------------
# Extrator
# ---------------------------------------------------------------------------

class Cype3DExtractor:
    def __init__(self, ifc_file_path: str):
        self.ifc_file_path = ifc_file_path
        self.model: Optional[StepModel] = None
        self.unit_scale: Optional[float] = None
        self.unit_source = "NOT_DECLARED"

    # --- geometria básica ------------------------------------------------
    def _pt(self, ref: Any) -> Vec3:
        e = self.model.get(ref)
        if not e or e[0] != "IFCCARTESIANPOINT":
            raise ValueError("ponto cartesiano esperado")
        c = e[1][0]
        return (c[0], c[1], c[2] if len(c) > 2 else 0.0)

    def _dir(self, ref: Any) -> Vec3:
        e = self.model.get(ref)
        if not e or e[0] != "IFCDIRECTION":
            raise ValueError("direção esperada")
        c = e[1][0]
        return (c[0], c[1], c[2] if len(c) > 2 else 0.0)

    def _axis2placement3d(self, ref: Any) -> Matrix:
        e = self.model.get(ref)
        if not e or e[0] != "IFCAXIS2PLACEMENT3D":
            raise ValueError("IfcAxis2Placement3D esperado")
        loc = self._pt(e[1][0])
        z = _norm(self._dir(e[1][1])) if e[1][1] is not None else (0.0, 0.0, 1.0)
        x_ref = self._dir(e[1][2]) if e[1][2] is not None else (1.0, 0.0, 0.0)
        d = _dot(x_ref, z)
        x = _norm((x_ref[0] - d * z[0], x_ref[1] - d * z[1], x_ref[2] - d * z[2]))
        y = _cross(z, x)
        return [
            [x[0], y[0], z[0], loc[0]],
            [x[1], y[1], z[1], loc[1]],
            [x[2], y[2], z[2], loc[2]],
            [0.0, 0.0, 0.0, 1.0],
        ]

    def _local_placement(self, ref: Any, depth: int = 0) -> Matrix:
        if depth > 200:
            raise ValueError("cadeia de IfcLocalPlacement muito profunda")
        e = self.model.get(ref)
        if not e or e[0] != "IFCLOCALPLACEMENT":
            raise ValueError("IfcLocalPlacement esperado")
        m_local = self._axis2placement3d(e[1][1])
        if isinstance(e[1][0], Ref):
            return _matmul(self._local_placement(e[1][0], depth + 1), m_local)
        return m_local

    # --- unidades ----------------------------------------------------------
    def _detect_units(self) -> None:
        # Regra do projeto (PROJECT_DIRECTIVES §5): sem unidade declarada não se assume metro nem milímetro.
        self.unit_scale = None
        self.unit_source = "NOT_DECLARED"
        for ident in self.model.by_type.get("IFCSIUNIT", []):
            _, args = self.model.ents[ident]
            if len(args) >= 4 and args[1] == "LENGTHUNIT":
                prefix = args[2] if isinstance(args[2], str) else None
                if prefix in PREFIX_SCALE:
                    self.unit_scale = PREFIX_SCALE[prefix]
                    self.unit_source = "IFCSIUNIT_LENGTHUNIT" + ("_" + prefix if prefix else "")
                    return

    # --- perfil ------------------------------------------------------------
    def _profile_name(self, ref: Any) -> Tuple[Optional[str], Optional[str]]:
        e = self.model.get(ref)
        if not e:
            return None, None
        etype, args = e
        kind = etype.replace("IFC", "").replace("PROFILEDEF", "")
        name = args[1] if len(args) > 1 and isinstance(args[1], str) and args[1] else None
        return kind, name

    def _pt2(self, ref: Any) -> Tuple[float, float]:
        e = self.model.get(ref)
        if not e or e[0] != "IFCCARTESIANPOINT":
            raise ValueError("ponto 2D esperado")
        c = e[1][0]
        return (c[0], c[1])

    def _profile_offset(self, prof_ref: Any) -> Tuple[float, float, str]:
        """
        Centro da seção no plano do perfil (x, y), e a fonte dessa informação.
        - Perfis paramétricos: Position opcional (IfcAxis2Placement2D); sem Position o perfil é centrado na origem.
        - Perfil arbitrário fechado: centroide da área do polígono.
        - Demais (ex.: composto): não calculado; a confiança da geometria fica BAIXA.
        """
        e = self.model.get(prof_ref)
        if not e:
            return 0.0, 0.0, "NOT_COMPUTED"
        etype, args = e
        parametric = (
            "IFCISHAPEPROFILEDEF", "IFCRECTANGLEPROFILEDEF", "IFCCIRCLEPROFILEDEF",
            "IFCLSHAPEPROFILEDEF", "IFCUSHAPEPROFILEDEF", "IFCCSHAPEPROFILEDEF", "IFCTSHAPEPROFILEDEF",
        )
        if etype in parametric:
            pos = args[2] if len(args) > 2 else None
            pe = self.model.get(pos) if pos is not None else None
            if pe is None:
                return 0.0, 0.0, "PARAMETRIC_CENTRED"
            if pe[0] == "IFCAXIS2PLACEMENT2D":
                ox, oy = self._pt2(pe[1][0])
                return ox, oy, "PROFILE_POSITION"
            raise ValueError("Position de perfil inesperado: %s" % pe[0])
        if etype == "IFCARBITRARYCLOSEDPROFILEDEF":
            poly = self.model.get(args[2])
            if not poly or poly[0] != "IFCPOLYLINE":
                return 0.0, 0.0, "NOT_COMPUTED"
            pts = [self._pt2(r) for r in poly[1][0]]
            if len(pts) < 3:
                return 0.0, 0.0, "NOT_COMPUTED"
            cx, cy, area = _polygon_centroid(pts)
            if abs(area) < 1e-12:
                return 0.0, 0.0, "NOT_COMPUTED"
            return cx, cy, "POLYGON_CENTROID"
        if etype == "IFCCOMPOSITEPROFILEDEF":
            # Centroide ponderado pela área dos sub-perfis arbitrários (todos no mesmo plano do perfil)
            total_a = 0.0
            sx = 0.0
            sy = 0.0
            for sub_ref in args[2] or []:
                sub = self.model.get(sub_ref)
                if not sub or sub[0] != "IFCARBITRARYCLOSEDPROFILEDEF":
                    return 0.0, 0.0, "NOT_COMPUTED"
                poly = self.model.get(sub[1][2])
                if not poly or poly[0] != "IFCPOLYLINE":
                    return 0.0, 0.0, "NOT_COMPUTED"
                pts = [self._pt2(r) for r in poly[1][0]]
                if len(pts) < 3:
                    return 0.0, 0.0, "NOT_COMPUTED"
                cx, cy, area = _polygon_centroid(pts)
                if abs(area) < 1e-12:
                    return 0.0, 0.0, "NOT_COMPUTED"
                a = abs(area)
                total_a += a
                sx += cx * a
                sy += cy * a
            if total_a <= 0:
                return 0.0, 0.0, "NOT_COMPUTED"
            return sx / total_a, sy / total_a, "COMPOSITE_AREA_CENTROID"
        return 0.0, 0.0, "NOT_COMPUTED"

    # --- elemento ----------------------------------------------------------
    def _extract_element(self, ident: int, etype: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        _, args = self.model.ents[ident]
        if len(args) < 6:
            return None, "ATRIBUTOS_INSUFICIENTES"
        name = args[2] if isinstance(args[2], str) else None
        object_type = args[4] if isinstance(args[4], str) and args[4] else None
        placement_ref = next((a for a in args if self.model.type_of(a) == "IFCLOCALPLACEMENT"), None)
        shape_ref = next((a for a in args if self.model.type_of(a) == "IFCPRODUCTDEFINITIONSHAPE"), None)
        if placement_ref is None:
            return None, "SEM_PLACEMENT"
        if shape_ref is None:
            return None, "SEM_REPRESENTACAO"

        m_place = self._local_placement(placement_ref)
        reps = self.model.get(shape_ref)[1][2] or []
        axis_rep = None
        body_rep = None
        for r in reps:
            re_ = self.model.get(r)
            if not re_:
                continue
            identifier = re_[1][1]
            if identifier == "Axis":
                axis_rep = re_
            elif identifier == "Body":
                body_rep = re_

        p1 = p2 = None
        source = None
        profile_kind = None
        profile_entity_name = None
        profile_offset_source = None

        if axis_rep is not None:
            for item in axis_rep[1][3] or []:
                ie = self.model.get(item)
                if ie and ie[0] == "IFCPOLYLINE":
                    pts = ie[1][0]
                    if len(pts) >= 2:
                        p1 = _apply(m_place, self._pt(pts[0]))
                        p2 = _apply(m_place, self._pt(pts[-1]))
                        source = "AXIS_POLYLINE"
                        break

        if p1 is None and body_rep is not None:
            for item in body_rep[1][3] or []:
                ie = self.model.get(item)
                if ie and ie[0] == "IFCEXTRUDEDAREASOLID":
                    prof_ref, pos_ref, dir_ref, depth = ie[1][0], ie[1][1], ie[1][2], ie[1][3]
                    m_pos = self._axis2placement3d(pos_ref) if pos_ref is not None else _identity()
                    m_solid = _matmul(m_place, m_pos)
                    d = _norm(self._dir(dir_ref))
                    ox, oy, profile_offset_source = self._profile_offset(prof_ref)
                    p1 = _apply(m_solid, (ox, oy, 0.0))
                    p2 = _apply(m_solid, (ox + d[0] * depth, oy + d[1] * depth, d[2] * depth))
                    source = "EXTRUDED_SOLID_AXIS"
                    profile_kind, profile_entity_name = self._profile_name(prof_ref)
                    break

        if p1 is None:
            return None, "SEM_EIXO_NEM_SOLIDO_EXTRUDADO"

        s = self.unit_scale
        p1 = (p1[0] * s, p1[1] * s, p1[2] * s)
        p2 = (p2[0] * s, p2[1] * s, p2[2] * s)
        length = math.sqrt(sum((b - a) ** 2 for a, b in zip(p1, p2)))
        if length <= 0:
            return None, "COMPRIMENTO_ZERO"
        dz = abs(p2[2] - p1[2])
        vertical = dz >= 0.9 * length
        category = "StructuralColumns" if (etype == "IFCCOLUMN" or vertical) else "StructuralFraming"

        profile_name = object_type or profile_entity_name
        profile_source = "OBJECT_TYPE" if object_type else ("PROFILE_ENTITY" if profile_entity_name else None)

        return {
            "express_id": ident,
            "global_id": args[0] if isinstance(args[0], str) else None,
            "name": name,
            "ifc_type": etype,
            "object_type": object_type,
            "category": category,
            "profile_name": profile_name,
            "profile_source": profile_source,
            "profile_kind": profile_kind,
            "geometry_source": source,
            "profile_offset_source": profile_offset_source,
            "geometry_confidence": "LOW" if profile_offset_source == "NOT_COMPUTED" else "HIGH",
            "start_point": {"x": round(p1[0], 6), "y": round(p1[1], 6), "z": round(p1[2], 6)},
            "end_point": {"x": round(p2[0], 6), "y": round(p2[1], 6), "z": round(p2[2], 6)},
            "length_m": round(length, 6),
        }, None

    # --- API pública -----------------------------------------------------
    def extract(self) -> Dict[str, Any]:
        if not os.path.exists(self.ifc_file_path):
            raise FileNotFoundError("Arquivo IFC não encontrado: %s" % self.ifc_file_path)
        logger.info("Lendo IFC: %s", self.ifc_file_path)
        with open(self.ifc_file_path, "r", encoding="utf-8", errors="replace") as f:
            text = f.read()
        self.model = StepModel(text)
        self._detect_units()

        elements: List[Dict[str, Any]] = []
        skipped: List[Dict[str, Any]] = []
        for etype in TARGET_CLASSES:
            for ident in self.model.by_type.get(etype, []):
                if self.unit_scale is None:
                    skipped.append({"express_id": ident, "ifc_type": etype, "reason": "UNIDADE_NAO_DECLARADA"})
                    continue
                try:
                    elem, reason = self._extract_element(ident, etype)
                except Exception as exc:  # erro de parser não vira coordenada padrão
                    elem, reason = None, "ERRO_PARSER: %s" % exc
                if elem is not None:
                    elements.append(elem)
                else:
                    skipped.append({"express_id": ident, "ifc_type": etype, "reason": reason})

        logger.info("Extraídos %d elementos; %d ignorados (com motivo).", len(elements), len(skipped))
        return {
            "metadata": {
                "source_file": os.path.basename(self.ifc_file_path),
                "schema": self.model.schema,
                "extractor": "cype3d_extractor v2 (STEP nativo)",
                "units": "METERS" if self.unit_scale is not None else "UNKNOWN",
                "unit_source": self.unit_source,
                "total_elements": len(elements),
                "total_skipped": len(skipped),
                "native_element_creation_verified": False,
            },
            "elements": elements,
            "skipped": skipped,
        }

    def save_json(self, output_json_path: str) -> str:
        data = self.extract()
        os.makedirs(os.path.dirname(os.path.abspath(output_json_path)), exist_ok=True)
        with open(output_json_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        logger.info("Relatório de intercâmbio salvo em: %s", output_json_path)
        return output_json_path


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: python cype3d_extractor.py <arquivo.ifc> [saida.json]")
        sys.exit(1)
    out = sys.argv[2] if len(sys.argv) > 2 else "cype3d_to_revit.json"
    Cype3DExtractor(sys.argv[1]).save_json(out)
