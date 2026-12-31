from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api
import ifcopenshell.util.element

from structural_mapping.config import InferenceConfig
from structural_mapping.ifc_adapter import analyze_ifc_file
from structural_mapping.models import InferenceStatus

from .classification import classify_product
from .geometry_writer import write_parametric_column_geometry
from .ifc_utils import body_representations, class_counts, has_extruded_area_solid
from .models import ConversionReport, ElementConversion


CYPECAD_NOTES = [
    "Perfil de destino baseado nas entidades documentadas pela CYPE para a Introdução automática IFC.",
    "IfcBeam comum não aparece como viga estrutural genérica na lista oficial de importação do CYPECAD; IfcBeam é indicado em condição específica de viga de fundação sobreposta a sapatas.",
    "A geração de vigas comuns pelo IFC não está garantida por esta conversão. Avaliar DXF/DWG ou entrada manual de vigas de contorno no CYPECAD.",
    "A importação IFC ocorre no assistente de Introdução automática durante a criação da obra; o conversor não controla esse assistente.",
    "A conversão de classe IFC não transfere cálculo, armaduras, combinações, esforços ou resultados do TQS para o modelo de cálculo do CYPECAD.",
]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class TQS2CYPEConverter:
    def __init__(
        self,
        source_path: str | Path,
        output_path: str | Path,
        mapping_path: str | Path | None = None,
        minimum_confidence: float = 0.90,
        reconstruct_columns: bool = True,
        only_confirmed_geometry: bool = True,
        inference_config: InferenceConfig | None = None,
    ) -> None:
        self.source_path = Path(source_path).resolve()
        self.output_path = Path(output_path).resolve()
        self.mapping_path = Path(mapping_path).resolve() if mapping_path else None
        self.minimum_confidence = minimum_confidence
        self.reconstruct_columns = reconstruct_columns
        self.only_confirmed_geometry = only_confirmed_geometry
        self.inference_config = inference_config or InferenceConfig()
        self.mapping_data = self._load_mapping()
        self.overrides = self.mapping_data.get("element_overrides", {})
        self.class_rules = self.mapping_data.get("rules", [])

    def _load_mapping(self) -> dict[str, Any]:
        if not self.mapping_path:
            return {}
        if not self.mapping_path.exists():
            raise FileNotFoundError(f"Arquivo de mapeamento não encontrado: {self.mapping_path}")
        data = json.loads(self.mapping_path.read_text(encoding="utf-8"))
        unknown = set(data) - {"element_overrides", "rules", "_comment", "_notes"}
        if unknown:
            raise ValueError(f"Chaves desconhecidas no mapeamento: {sorted(unknown)}")
        return data

    @staticmethod
    def _try_add_conversion_pset(model: Any, product: Any, data: dict[str, Any]) -> str | None:
        try:
            pset = ifcopenshell.api.pset.add_pset(
                model, product=product, name="Pset_TQS2CYPE_Conversion"
            )
            ifcopenshell.api.pset.edit_pset(model, pset=pset, properties=data)
            return None
        except Exception as exc:
            return f"Não foi possível adicionar Pset_TQS2CYPE_Conversion: {type(exc).__name__}: {exc}"

    @staticmethod
    def _set_predefined_type(product: Any, predefined_type: str | None) -> None:
        if not predefined_type:
            return
        if hasattr(product, "PredefinedType"):
            try:
                product.PredefinedType = predefined_type
            except Exception:
                # Keep original enumeration when the requested value is not valid for this schema/class.
                pass

    def _analyze_face_based(self) -> dict[str, Any]:
        report = analyze_ifc_file(str(self.source_path), self.inference_config)
        return {result.global_id: result for result in report.results}

    def run(self) -> ConversionReport:
        if not self.source_path.is_file():
            raise FileNotFoundError(f"IFC de origem não encontrado: {self.source_path}")
        if self.source_path == self.output_path:
            raise ValueError("O arquivo de saída não pode sobrescrever o IFC original.")
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        if self.output_path.suffix.casefold() != ".ifc":
            raise ValueError("A saída desta versão deve usar a extensão .ifc.")
        source_hash_before = _sha256(self.source_path)

        # Geometry extraction can be expensive; it is performed before modifying the in-memory model.
        extrusion_results = self._analyze_face_based() if self.reconstruct_columns else {}
        model = ifcopenshell.open(str(self.source_path))
        source_schema = str(model.schema)
        source_counts = class_counts(model)
        elements: list[ElementConversion] = []
        warnings: list[str] = []
        errors: list[str] = []
        status_counter: Counter[str] = Counter()

        products = list(model.by_type("IfcProduct"))
        for source_product in products:
            # Only physical building elements are candidates in this first CYPECAD profile.
            try:
                if not source_product.is_a("IfcElement"):
                    continue
            except Exception:
                continue

            gid = getattr(source_product, "GlobalId", None) or f"IFC-ID-{source_product.id()}"
            source_class = source_product.is_a()
            name = getattr(source_product, "Name", None)
            classification = classify_product(source_product, self.overrides, self.class_rules)

            if classification.target_ifc_class is None:
                # Keep unknown and non-physical classes unchanged, but record proxy objects for review.
                if source_class == "IfcBuildingElementProxy":
                    item = ElementConversion(
                        gid, name, source_class, None, "NEEDS_MANUAL_CLASSIFICATION", 0.0,
                        classification.reasons,
                    )
                    elements.append(item)
                    status_counter[item.status] += 1
                continue

            if classification.confidence < self.minimum_confidence and not classification.is_manual:
                item = ElementConversion(
                    gid, name, source_class, classification.target_ifc_class,
                    "BELOW_CONFIDENCE_THRESHOLD", classification.confidence,
                    classification.reasons + [f"Confiança abaixo do limite {self.minimum_confidence:.2f}; classe não alterada."],
                    predefined_type=classification.predefined_type,
                )
                elements.append(item)
                status_counter[item.status] += 1
                continue

            # Reassigning class preserves relationships and GUID via IfcOpenShell API.
            product = source_product
            target_class = classification.target_ifc_class
            if source_class != target_class:
                try:
                    product = ifcopenshell.api.root.reassign_class(
                        model,
                        product=source_product,
                        ifc_class=target_class,
                        predefined_type=classification.predefined_type,
                    )
                except Exception as exc:
                    item = ElementConversion(
                        gid, name, source_class, target_class, "CLASS_REASSIGNMENT_FAILED",
                        classification.confidence,
                        classification.reasons + [f"Falha ao reclassificar: {type(exc).__name__}: {exc}"],
                        predefined_type=classification.predefined_type,
                    )
                    elements.append(item)
                    status_counter[item.status] += 1
                    continue

            self._set_predefined_type(product, classification.predefined_type)
            reasons = list(classification.reasons)
            geometry_status = "SOURCE_GEOMETRY_PRESERVED"
            status = "CLASSIFIED_GEOMETRY_PRESERVED"

            # CYPECAD's documented face-based column recognition is limited to circular/rectangular sections.
            # Parametric replacement is attempted only for high-confidence prism inferences of those profiles.
            inference = extrusion_results.get(gid)
            if self.reconstruct_columns and target_class == "IfcColumn" and inference:
                allowed_statuses = {InferenceStatus.EXTRUSION_CONFIRMED}
                if not self.only_confirmed_geometry:
                    allowed_statuses.add(InferenceStatus.EXTRUSION_CANDIDATE)
                candidate = inference.candidate
                if inference.status in allowed_statuses and candidate:
                    if candidate.profile_kind in {"RECTANGLE", "CIRCLE"} and not candidate.inner_profiles_2d_m:
                        try:
                            write_parametric_column_geometry(model, product, candidate)
                            geometry_status = "REBUILT_AS_IFC_EXTRUDED_AREA_SOLID"
                            status = "RECLASSIFIED_AND_PARAMETRIZED"
                            reasons.extend(inference.reasons)
                        except Exception as exc:
                            geometry_status = "REBUILD_FAILED_SOURCE_BODY_RETAINED"
                            status = "GEOMETRY_REBUILD_FAILED"
                            reasons.append(f"Falha na reconstrução paramétrica; representação de origem mantida quando possível: {type(exc).__name__}: {exc}")
                            errors.append(f"{gid}: {reasons[-1]}")
                    else:
                        reasons.append(f"Perfil inferido {candidate.profile_kind} não atende ao perfil circular/retangular sem vazios exigido pelo perfil inicial de colunas CYPECAD.")
                        geometry_status = "SOURCE_GEOMETRY_PRESERVED_REVIEW"
                        status = "REVIEW_REQUIRED"
                elif inference:
                    reasons.extend(inference.reasons)
                    geometry_status = "SOURCE_GEOMETRY_PRESERVED_REVIEW"
                    status = "REVIEW_REQUIRED"

            # General beams are semantically kept as IfcBeam, but this does not guarantee native beam creation in CYPECAD.
            if target_class == "IfcBeam" and classification.predefined_type != "FOOTING_BEAM":
                reasons.append("A CYPECAD não documenta a importação genérica de IfcBeam como viga estrutural convencional; verificar a estratégia DXF/entrada de contornos.")
                if status == "CLASSIFIED_GEOMETRY_PRESERVED":
                    status = "CLASSIFIED_BUT_CYPECAD_BEAM_IMPORT_NOT_GUARANTEED"

            pset_warning = self._try_add_conversion_pset(
                model,
                product,
                {
                    "SourceGlobalId": gid,
                    "SourceIfcClass": source_class,
                    "TargetIfcClass": target_class,
                    "ConversionStatus": status,
                    "GeometryStatus": geometry_status,
                    "Confidence": float(classification.confidence),
                    "ConverterVersion": "0.1.0",
                },
            )
            if pset_warning:
                warnings.append(f"{gid}: {pset_warning}")

            item = ElementConversion(
                gid, name, source_class, target_class, status,
                classification.confidence, reasons, geometry_status,
                classification.predefined_type,
            )
            elements.append(item)
            status_counter[status] += 1

        # Write to a temporary sibling first; source file is never modified.
        temp_path = self.output_path.with_name(f"{self.output_path.stem}.tmp{self.output_path.suffix}")
        try:
            model.write(str(temp_path))
            temp_model = ifcopenshell.open(str(temp_path))
            output_counts = class_counts(temp_model)
            target_schema = str(temp_model.schema)
            if len(temp_model.by_type("IfcProject")) == 0:
                errors.append("O IFC de saída não contém IfcProject.")
            if len(temp_model.by_type("IfcBuilding")) == 0:
                warnings.append("Não foi encontrado IfcBuilding; conferir a hierarquia espacial antes da importação no CYPECAD.")
            if len(temp_model.by_type("IfcBuildingStorey")) == 0:
                warnings.append("Não foram encontrados IfcBuildingStorey; a importação automática de pavimentos no CYPECAD pode ficar comprometida.")
            if target_schema not in {"IFC2X3", "IFC4"}:
                warnings.append(f"Schema {target_schema} preservado, mas a rota inicial foi especificada para validação prioritária em IFC2X3/IFC4.")
            for element_result in elements:
                if element_result.status == "RECLASSIFIED_AND_PARAMETRIZED":
                    converted_product = temp_model.by_guid(element_result.global_id)
                    if not converted_product or not has_extruded_area_solid(converted_product):
                        errors.append(f"{element_result.global_id}: a geometria paramétrica esperada não foi encontrada após reabrir o IFC de saída.")
            for col in temp_model.by_type("IfcColumn"):
                col_gid = getattr(col, "GlobalId", f"IFC-ID-{col.id()}")
                if not getattr(col, "Representation", None):
                    warnings.append(f"Coluna {col_gid} sem representação geométrica.")
                elif not has_extruded_area_solid(col):
                    warnings.append(f"Coluna {col_gid} mantém representação original; confirmar que a seção exportada por faces é circular ou retangular antes da importação no CYPECAD.")
            temp_path.replace(self.output_path)
        except Exception:
            if temp_path.exists():
                temp_path.unlink()
            raise

        source_modified = _sha256(self.source_path) != source_hash_before
        return ConversionReport(
            source_file=str(self.source_path),
            output_file=str(self.output_path),
            source_schema=source_schema,
            target_schema=target_schema,
            source_modified=source_modified,
            source_counts=source_counts,
            output_counts=output_counts,
            summary_by_status=dict(sorted(status_counter.items())),
            cypecad_notes=CYPECAD_NOTES,
            validation_errors=errors,
            validation_warnings=warnings,
            elements=elements,
        )
