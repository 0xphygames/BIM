from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator

from .config import InferenceConfig
from .inference import infer_extrusion
from .mesh import TriangleMesh
from .models import InferenceResult, InferenceStatus


@dataclass(slots=True)
class IFCMappingReport:
    source_file: str
    schema: str
    inspected_elements: int
    results: list[InferenceResult]

    def to_dict(self) -> dict:
        counts: dict[str, int] = {}
        for result in self.results:
            counts[result.status.value] = counts.get(result.status.value, 0) + 1
        return {
            "module": "Structural Mapping Engine",
            "version": "0.1.0",
            "source_file": self.source_file,
            "schema": self.schema,
            "source_modified": False,
            "inspected_elements": self.inspected_elements,
            "summary_by_status": counts,
            "results": [result.to_dict() for result in self.results],
        }


def _contains_face_based_surface_model(item, visited: set[int] | None = None) -> bool:
    visited = visited or set()
    try:
        entity_id = item.id()
    except Exception:
        entity_id = id(item)
    if entity_id in visited:
        return False
    visited.add(entity_id)

    try:
        if item.is_a("IfcFaceBasedSurfaceModel"):
            return True
    except Exception:
        return False

    # Mapped items and boolean operands can wrap the actual representation item.
    for attribute in ("MappingSource", "MappedRepresentation", "Items", "FirstOperand", "SecondOperand"):
        value = getattr(item, attribute, None)
        if value is None:
            continue
        if isinstance(value, (tuple, list)):
            if any(_contains_face_based_surface_model(child, visited) for child in value):
                return True
        else:
            if _contains_face_based_surface_model(value, visited):
                return True
    return False


def iter_face_based_products(model) -> Iterator[object]:
    for product in model.by_type("IfcProduct"):
        representation = getattr(product, "Representation", None)
        if not representation:
            continue
        found = False
        for shape_rep in getattr(representation, "Representations", ()) or ():
            for item in getattr(shape_rep, "Items", ()) or ():
                if _contains_face_based_surface_model(item):
                    found = True
                    break
            if found:
                break
        if found:
            yield product


def analyze_ifc_file(file_path: str, config: InferenceConfig | None = None) -> IFCMappingReport:
    try:
        import ifcopenshell
        import ifcopenshell.geom
    except ImportError as exc:
        raise RuntimeError("IfcOpenShell não está instalado. Execute: pip install -r requirements.txt") from exc

    model = ifcopenshell.open(file_path)
    settings = ifcopenshell.geom.settings()
    # Geometry kernel calculations are in SI metres by default. Keep world coordinates
    # so the candidate axis/origin are directly comparable with the source placement.
    settings.set(settings.USE_WORLD_COORDS, True)
    settings.set(settings.WELD_VERTICES, True)

    results: list[InferenceResult] = []
    products = list(iter_face_based_products(model))
    for product in products:
        gid = getattr(product, "GlobalId", None) or f"IFC-ID-{product.id()}"
        ifc_class = product.is_a()
        name = getattr(product, "Name", None)
        try:
            shape = ifcopenshell.geom.create_shape(settings, product)
            geometry = shape.geometry
            mesh = TriangleMesh.from_flat(geometry.verts, geometry.faces)
            result = infer_extrusion(gid, ifc_class, name, mesh, config)
        except Exception as exc:
            result = InferenceResult(
                global_id=gid,
                ifc_class=ifc_class,
                name=name,
                status=InferenceStatus.GEOMETRY_EXTRACTION_FAILED,
                confidence=0.0,
                reasons=[f"IfcOpenShell não conseguiu gerar malha analisável: {type(exc).__name__}: {exc}"],
            )
        results.append(result)

    return IFCMappingReport(
        source_file=file_path,
        schema=str(model.schema),
        inspected_elements=len(products),
        results=results,
    )
