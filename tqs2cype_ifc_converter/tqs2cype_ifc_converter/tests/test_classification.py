from types import SimpleNamespace

from tqs2cype.classification import classify_product


def product(ifc_class, name=None, object_type=None, gid="0AAAAAAAAAAAAAAAAAAAAA"):
    obj = SimpleNamespace(GlobalId=gid, Name=name, Description=None, ObjectType=object_type, Tag=None)
    obj.is_a = lambda *args: ifc_class if not args else ifc_class == args[0]
    return obj


def test_explicit_ifc_column_is_preserved():
    result = classify_product(product("IfcColumn", "C12"))
    assert result.target_ifc_class == "IfcColumn"
    assert result.confidence == 1.0


def test_proxy_named_pilar_maps_to_column():
    result = classify_product(product("IfcBuildingElementProxy", "Pilar P12"))
    assert result.target_ifc_class == "IfcColumn"
    assert result.confidence >= 0.90


def test_ambiguous_short_tag_does_not_auto_map():
    result = classify_product(product("IfcBuildingElementProxy", "P12"))
    assert result.target_ifc_class is None
    assert "ambígua" in " ".join(result.reasons)


def test_manual_override_maps_proxy():
    gid = "0AAAAAAAAAAAAAAAAAAAAA"
    result = classify_product(
        product("IfcBuildingElementProxy", "P12", gid=gid),
        {gid: {"target_ifc_class": "IfcColumn"}},
    )
    assert result.target_ifc_class == "IfcColumn"
    assert result.is_manual is True


def test_project_rule_can_map_tqs_proxy_tag_after_user_confirmation():
    gid = "0AAAAAAAAAAAAAAAAAAAAA"
    result = classify_product(
        product("IfcBuildingElementProxy", "P12", gid=gid),
        rules=[{
            "ifc_class": "IfcBuildingElementProxy",
            "regex": r"\bP\d+\b",
            "target_ifc_class": "IfcColumn",
            "confidence": 0.98,
            "reason": "Convenção P## foi confirmada como pilar neste projeto.",
        }],
    )
    assert result.target_ifc_class == "IfcColumn"
    assert result.confidence == 0.98


def test_foundation_beam_is_mapped_to_footing_beam():
    result = classify_product(product("IfcBeam", "Viga de Fundação V01"))
    assert result.target_ifc_class == "IfcFooting"
    assert result.predefined_type == "FOOTING_BEAM"


def test_custom_rules_file_is_valid_json():
    import json
    from pathlib import Path
    data = json.loads((Path(__file__).parents[1] / "config" / "mapping.example.json").read_text(encoding="utf-8"))
    assert len(data["rules"]) >= 3
