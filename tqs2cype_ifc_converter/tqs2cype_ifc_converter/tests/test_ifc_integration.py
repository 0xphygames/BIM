"""Integration tests; skipped when IfcOpenShell is unavailable."""
import pytest

ifcopenshell = pytest.importorskip("ifcopenshell")

from tqs2cype.converter import TQS2CYPEConverter


def _make_proxy_ifc(path):
    import ifcopenshell.api
    model = ifcopenshell.api.run("project.create_file", version="IFC2X3")
    # IFC2X3 exige usuário e aplicação para criar OwnerHistory.
    person = model.create_entity("IfcPerson", FamilyName="Teste")
    org = model.create_entity("IfcOrganization", Name="Teste")
    model.create_entity("IfcPersonAndOrganization", ThePerson=person, TheOrganization=org)
    app_org = model.create_entity("IfcOrganization", Name="Teste")
    model.create_entity(
        "IfcApplication", ApplicationDeveloper=app_org, Version="0.1",
        ApplicationFullName="pytest", ApplicationIdentifier="pytest",
    )
    project = ifcopenshell.api.run("root.create_entity", model, ifc_class="IfcProject", name="Projeto TQS Teste")
    ifcopenshell.api.run("unit.assign_unit", model)
    site = ifcopenshell.api.run("root.create_entity", model, ifc_class="IfcSite", name="Terreno")
    building = ifcopenshell.api.run("root.create_entity", model, ifc_class="IfcBuilding", name="Edifício")
    storey = ifcopenshell.api.run("root.create_entity", model, ifc_class="IfcBuildingStorey", name="Térreo")
    storey.Elevation = 0.0
    ifcopenshell.api.run("aggregate.assign_object", model, relating_object=project, products=[site])
    ifcopenshell.api.run("aggregate.assign_object", model, relating_object=site, products=[building])
    ifcopenshell.api.run("aggregate.assign_object", model, relating_object=building, products=[storey])
    proxy = ifcopenshell.api.run(
        "root.create_entity", model,
        ifc_class="IfcBuildingElementProxy", name="Pilar P12"
    )
    ifcopenshell.api.run("spatial.assign_container", model, relating_structure=storey, products=[proxy])
    model.write(str(path))
    return proxy.GlobalId


def test_converter_reclassifies_explicit_proxy_and_preserves_source(tmp_path):
    source = tmp_path / "tqs_source.ifc"
    output = tmp_path / "cype_target.ifc"
    gid = _make_proxy_ifc(source)

    report = TQS2CYPEConverter(
        source, output, reconstruct_columns=False
    ).run()

    assert output.exists()
    assert report.source_modified is False
    original = ifcopenshell.open(str(source))
    converted = ifcopenshell.open(str(output))
    assert len(original.by_type("IfcBuildingElementProxy")) == 1
    target = converted.by_guid(gid)
    assert target.is_a("IfcColumn")
    assert target.GlobalId == gid
    assert any(p.Name == "Pset_TQS2CYPE_Conversion" for rel in target.IsDefinedBy for p in [rel.RelatingPropertyDefinition])
