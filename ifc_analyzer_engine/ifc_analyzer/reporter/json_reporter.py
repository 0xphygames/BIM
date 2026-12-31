import json
import logging
from typing import Dict, Any, List, Optional
from ifc_analyzer.parsers.ifc_wrapper import IFCModelWrapper
from ifc_analyzer.extractors import extract_units, extract_software_vendor, extract_spatial_structure, analyze_element_geometry, extract_element_properties
from ifc_analyzer.classifiers import classify_entity
from ifc_analyzer.validators import validate_cypecad_compatibility, validate_cype3d_compatibility
from ifc_analyzer.models import IFCSchema, BIMElementModel, IFCDiagnosticReport, SectionMaterialSummaryModel, IncompatibilitySeverity

logger = logging.getLogger(__name__)

class IFCAnalyzerEngine:
    def __init__(self, file_path: str):
        self.file_path = file_path
        self.wrapper = IFCModelWrapper(file_path)

    def analyze(self) -> IFCDiagnosticReport:
        schema_raw = self.wrapper.schema
        schema_enum = IFCSchema.UNKNOWN
        if "2X3" in schema_raw:
            schema_enum = IFCSchema.IFC2X3
        elif "4X3" in schema_raw:
            schema_enum = IFCSchema.IFC4X3
        elif "4" in schema_raw:
            schema_enum = IFCSchema.IFC4

        vendor_enum, raw_vendor_str = extract_software_vendor(self.wrapper)
        units = extract_units(self.wrapper)
        proj_name, bldg_name, storeys, storey_map = extract_spatial_structure(self.wrapper, units.length_unit)

        # Target structural element classes to scan
        target_classes = [
            "IFCCOLUMN", "IFCBEAM", "IFCSLAB", "IFCFOOTING", "IFCWALL", "IFCROOF",
            "IFCBUILDINGELEMENTPROXY", "IFCPROXY", "IFCMEMBER", "IFCPLATE",
            "IFCREINFORCINGBAR", "IFCSTRUCTURALCURVEMEMBER", "IFCSTRUCTURALSURFACEMEMBER"
        ]

        raw_elements: List[Any] = []
        for tc in target_classes:
            raw_elements.extend(self.wrapper.get_by_type(tc))

        elements: List[BIMElementModel] = []
        count_by_class: Dict[str, int] = {}
        elements_by_storey: Dict[str, Dict[str, int]] = {}
        sections_dict: Dict[str, int] = {}
        materials_dict: Dict[str, int] = {}
        profiles_dict: Dict[str, int] = {}

        generic_entities_list: List[Dict[str, Any]] = []
        complex_geometries_list: List[Dict[str, Any]] = []
        missing_properties_list: List[Dict[str, Any]] = []

        total_proxies = 0
        total_breps = 0
        total_reinforcements = 0
        max_coord_offset_m = 0.0

        # Create storey map for quick spatial lookup
        # Also check spatial relations if available
        spatial_relations = self._map_spatial_relations()

        for raw_elem in raw_elements:
            if self.wrapper.is_ifcopenshell:
                exp_id = getattr(raw_elem, 'id', 0)
                ifc_class = str(raw_elem.is_a()).upper()
                gid = str(getattr(raw_elem, 'GlobalId', f"GID_{exp_id}"))
                name = str(getattr(raw_elem, 'Name', '') or '')
                obj_type = str(getattr(raw_elem, 'ObjectType', '') or '')
            else:
                exp_id = raw_elem.express_id
                ifc_class = raw_elem.entity_type
                args = raw_elem.get_args()
                gid = str(args[0]) if len(args) > 0 and isinstance(args[0], str) else f"GID_{exp_id}"
                name = str(args[2]) if len(args) > 2 and isinstance(args[2], str) else ""
                obj_type = str(args[4]) if len(args) > 4 and isinstance(args[4], str) else ""

            count_by_class[ifc_class] = count_by_class.get(ifc_class, 0) + 1

            # Storey resolution
            st_name = "Unassigned"
            st_gid = None
            st_id = spatial_relations.get(exp_id)
            if st_id and st_id in storey_map:
                st_info = storey_map[st_id]
                st_name = st_info.name
                st_gid = st_info.global_id

            # Extract properties & geometry
            psets_dict, quantities_dict, mat_info = extract_element_properties(exp_id, self.wrapper)
            geom_info, offset_m = analyze_element_geometry(exp_id, ifc_class, self.wrapper, psets_dict)
            if offset_m > max_coord_offset_m:
                max_coord_offset_m = offset_m

            # Classify element & compute confidence score
            cls_type, is_proxy, is_analytical, is_reinf, conf_score = classify_entity(
                ifc_class, name, obj_type, geom_info, psets_dict
            )

            if is_proxy:
                total_proxies += 1
                generic_entities_list.append({
                    "express_id": exp_id,
                    "global_id": gid,
                    "name": name,
                    "ifc_class": ifc_class,
                    "inferred_type": cls_type,
                    "confidence_score": conf_score
                })

            if geom_info.is_brep or geom_info.is_tessellated:
                total_breps += 1
                complex_geometries_list.append({
                    "express_id": exp_id,
                    "global_id": gid,
                    "name": name,
                    "ifc_class": ifc_class,
                    "representation_type": geom_info.representation_type.value,
                    "shape_entity": geom_info.ifc_shape_entity
                })

            if is_reinf:
                total_reinforcements += 1

            # Missing properties check
            missing_props = []
            if not mat_info.name and ifc_class in ("IFCCOLUMN", "IFCBEAM", "IFCSLAB"):
                missing_props.append("Material")
            if not geom_info.section_profile and ifc_class in ("IFCCOLUMN", "IFCBEAM"):
                missing_props.append("SectionProfile")
            if st_name == "Unassigned" and ifc_class in ("IFCCOLUMN", "IFCBEAM", "IFCSLAB"):
                missing_props.append("BuildingStorey")

            if missing_props:
                missing_properties_list.append({
                    "express_id": exp_id,
                    "global_id": gid,
                    "name": name,
                    "ifc_class": ifc_class,
                    "missing": missing_props
                })

            # Section & Material summaries
            if geom_info.section_profile and geom_info.section_profile.profile_name:
                p_name = geom_info.section_profile.profile_name
                profiles_dict[p_name] = profiles_dict.get(p_name, 0) + 1
            if mat_info.name:
                materials_dict[mat_info.name] = materials_dict.get(mat_info.name, 0) + 1

            # Storey element breakdown
            if st_name not in elements_by_storey:
                elements_by_storey[st_name] = {}
            elements_by_storey[st_name][ifc_class] = elements_by_storey[st_name].get(ifc_class, 0) + 1

            element_model = BIMElementModel(
                global_id=gid,
                express_id=exp_id,
                ifc_class=ifc_class,
                name=name,
                object_type=obj_type,
                storey_name=st_name,
                storey_global_id=st_gid,
                is_proxy=is_proxy,
                is_analytical=is_analytical,
                is_reinforcement=is_reinf,
                confidence_score=conf_score,
                classified_type=cls_type,
                geometry=geom_info,
                material=mat_info,
                property_sets=psets_dict,
                quantities=quantities_dict,
                missing_critical_properties=missing_props
            )
            elements.append(element_model)

        # Update storey element counts
        for st in storeys:
            st.element_count = sum(elements_by_storey.get(st.name, {}).values())

        # Validate Incompatibilities
        cypecad_issues = validate_cypecad_compatibility(elements, max_coord_offset_m)
        cype3d_issues = validate_cype3d_compatibility(elements)

        # Compute Compatibility Ratings (0-100%)
        crit_cad = sum(1 for i in cypecad_issues if i.severity == IncompatibilitySeverity.CRITICAL)
        warn_cad = sum(1 for i in cypecad_issues if i.severity == IncompatibilitySeverity.WARNING)
        rating_cad = max(0.0, round(100.0 - (crit_cad * 15.0 + warn_cad * 5.0), 1))

        crit_3d = sum(1 for i in cype3d_issues if i.severity == IncompatibilitySeverity.CRITICAL)
        warn_3d = sum(1 for i in cype3d_issues if i.severity == IncompatibilitySeverity.WARNING)
        rating_3d = max(0.0, round(100.0 - (crit_3d * 15.0 + warn_3d * 5.0), 1))

        report = IFCDiagnosticReport(
            file_name=self.wrapper.file_name,
            schema_version=schema_enum,
            generator_software=vendor_enum,
            generator_raw_string=raw_vendor_str,
            units=units,
            project_name=proj_name,
            building_name=bldg_name,
            storeys=storeys,
            total_elements=len(elements),
            count_by_class=count_by_class,
            elements_by_storey=elements_by_storey,
            sections_and_materials=SectionMaterialSummaryModel(
                sections=profiles_dict,
                materials=materials_dict,
                profiles=profiles_dict
            ),
            generic_entities=generic_entities_list,
            complex_geometries=complex_geometries_list,
            missing_properties_summary=missing_properties_list,
            cypecad_incompatibilities=cypecad_issues,
            cype3d_incompatibilities=cype3d_issues,
            total_proxies=total_proxies,
            total_breps=total_breps,
            total_reinforcements=total_reinforcements,
            coordinate_origin_offset_m=round(max_coord_offset_m, 2),
            overall_compatibility_rating_cypecad=rating_cad,
            overall_compatibility_rating_cype3d=rating_3d
        )

        return report

    def _map_spatial_relations(self) -> Dict[int, int]:
        """Maps element_id -> storey_id via IfcRelContainedInSpatialStructure."""
        relations: Dict[int, int] = {}
        rels = self.wrapper.get_by_type("IFCRELCONTAINEDINSPATIALSTRUCTURE")
        for rel in rels:
            if self.wrapper.is_ifcopenshell:
                st = getattr(rel, 'RelatingStructure', None)
                st_id = getattr(st, 'id', 0)
                for elem in getattr(rel, 'RelatedElements', []):
                    relations[getattr(elem, 'id', 0)] = st_id
            else:
                args = rel.get_args()
                if len(args) > 5:
                    related_objs = args[4]
                    st_id = args[5]
                    if isinstance(related_objs, list) and isinstance(st_id, int):
                        for oid in related_objs:
                            if isinstance(oid, int):
                                relations[oid] = st_id
                    elif isinstance(related_objs, int) and isinstance(st_id, int):
                        relations[related_objs] = st_id
        return relations
