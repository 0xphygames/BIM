import hashlib
import json

import ifcopenshell
import ifcopenshell.api

from tqs2cype.converter import TQS2CYPEConverter


def _make_source_ifc(path, gid_holder):
    model = ifcopenshell.file(schema="IFC4")
    project = ifcopenshell.api.run("root.create_entity", model, ifc_class="IfcProject", name="Teste")
    ifcopenshell.api.run("unit.assign_unit", model)
    proxy = ifcopenshell.api.run(
        "root.create_entity", model, ifc_class="IfcBuildingElementProxy", name="Pilar P12"
    )
    gid_holder["gid"] = proxy.GlobalId
    model.write(str(path))
    return project


def _sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_run_applies_explicit_override_and_keeps_source(tmp_path):
    source = tmp_path / "source.ifc"
    output = tmp_path / "out" / "converted.ifc"
    holder = {}
    _make_source_ifc(source, holder)
    mapping = tmp_path / "mapping.json"
    mapping.write_text(
        json.dumps({"element_overrides": {holder["gid"]: {"target_ifc_class": "IfcColumn"}}}),
        encoding="utf-8",
    )
    before = _sha256(source)

    report = TQS2CYPEConverter(
        source, output, mapping_path=mapping, reconstruct_columns=False
    ).run()

    assert output.exists()
    assert report.source_modified is False
    assert _sha256(source) == before
    assert report.target_schema == "IFC4"
    converted = ifcopenshell.open(str(output)).by_guid(holder["gid"])
    assert converted.is_a() == "IfcColumn"


def test_run_applies_project_rule_from_mapping(tmp_path):
    source = tmp_path / "source.ifc"
    output = tmp_path / "converted.ifc"
    holder = {}
    _make_source_ifc(source, holder)
    mapping = tmp_path / "mapping.json"
    mapping.write_text(
        json.dumps({
            "rules": [{
                "ifc_class": "IfcBuildingElementProxy",
                "regex": r"\bPILAR\b",
                "target_ifc_class": "IfcColumn",
                "confidence": 0.98,
                "reason": "Convenção confirmada no teste.",
            }]
        }),
        encoding="utf-8",
    )

    TQS2CYPEConverter(
        source, output, mapping_path=mapping, reconstruct_columns=False
    ).run()

    converted = ifcopenshell.open(str(output)).by_guid(holder["gid"])
    assert converted.is_a() == "IfcColumn"


def test_mapping_with_unknown_key_is_rejected(tmp_path):
    source = tmp_path / "source.ifc"
    holder = {}
    _make_source_ifc(source, holder)
    mapping = tmp_path / "mapping.json"
    mapping.write_text(json.dumps({"element_overides": {}}), encoding="utf-8")

    try:
        TQS2CYPEConverter(
            source, tmp_path / "out.ifc", mapping_path=mapping, reconstruct_columns=False
        ).run()
    except ValueError as exc:
        assert "element_overides" in str(exc)
    else:
        raise AssertionError("Chave desconhecida deveria ser rejeitada")
