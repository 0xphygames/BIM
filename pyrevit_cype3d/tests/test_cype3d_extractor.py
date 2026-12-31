#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Testes do extrator CYPE 3D -> JSON (cype3d_extractor.py v2).

Fixtures IFC4 sintéticas, geradas aqui, com coordenadas conhecidas.
Os testes checam valores exatos de coordenadas, perfil e motivos de descarte.
Um teste opcional usa um IFC real (variável de ambiente BIM_REAL_IFC).
"""

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from cype3d_extractor import Cype3DExtractor  # noqa: E402


def _fixture(mm: bool = False, with_units: bool = True) -> str:
    """Modelo sintético: storey em z=3 m; pilar em (1,2); viga V1 em (0,0)->(0,5); viga V2 em (0,1)->(0,6)."""
    k = 1000.0 if mm else 1.0
    pre = ".MILLI." if mm else "$"
    units = "#1=IFCSIUNIT(*,.LENGTHUNIT.,%s,.METRE.);" % pre if with_units else ""

    def n(v):
        return ("%g" % (v * k))

    lines = [
        units,
        "#2=IFCCARTESIANPOINT((%s,%s,%s));" % (n(0), n(0), n(3)),
        "#3=IFCDIRECTION((0.,0.,1.));",
        "#4=IFCDIRECTION((1.,0.,0.));",
        "#5=IFCAXIS2PLACEMENT3D(#2,#3,#4);",
        "#6=IFCLOCALPLACEMENT($,#5);",
        # Pilar P1 em (1,2) relativo ao pavimento, extrusão de 3,5 m na vertical
        "#7=IFCCARTESIANPOINT((%s,%s,%s));" % (n(1), n(2), n(0)),
        "#8=IFCAXIS2PLACEMENT3D(#7,#3,#4);",
        "#9=IFCLOCALPLACEMENT(#6,#8);",
        "#10=IFCRECTANGLEPROFILEDEF(.AREA.,$,$,%s,%s);" % (n(0.2), n(0.4)),
        "#11=IFCCARTESIANPOINT((%s,%s,%s));" % (n(0), n(0), n(0)),
        "#12=IFCDIRECTION((0.,0.,1.));",
        "#13=IFCAXIS2PLACEMENT3D(#11,$,$);",
        "#14=IFCEXTRUDEDAREASOLID(#10,#13,#12,%s);" % n(3.5),
        "#15=IFCSHAPEREPRESENTATION($,'Body','SweptSolid',(#14));",
        "#16=IFCPRODUCTDEFINITIONSHAPE($,$,(#15));",
        "#17=IFCCOLUMN('COL000000000000000001',$,'P1',$,'Pilar R20x40',#9,#16,$);",
        # Viga V1: origem (0,0), eixo local X = (0,1,0), extrusão 5 m ao longo de X
        "#20=IFCCARTESIANPOINT((%s,%s,%s));" % (n(0), n(0), n(0)),
        "#21=IFCDIRECTION((0.,1.,0.));",
        "#22=IFCAXIS2PLACEMENT3D(#20,#3,#21);",
        "#23=IFCLOCALPLACEMENT(#6,#22);",
        "#24=IFCDIRECTION((1.,0.,0.));",
        "#25=IFCISHAPEPROFILEDEF(.AREA.,'W 250 x 38.5',$,%s,%s,%s,%s,%s);"
        % (n(0.147), n(0.262), n(0.0066), n(0.0112), n(0.0098)),
        "#26=IFCEXTRUDEDAREASOLID(#25,#13,#24,%s);" % n(5),
        "#27=IFCSHAPEREPRESENTATION($,'Body','SweptSolid',(#26));",
        "#28=IFCPRODUCTDEFINITIONSHAPE($,$,(#27));",
        "#29=IFCBEAM('BEAM0000000000000001',$,'Viga V1',$,'V20x40',#23,#28,$,.BEAM.);",
        # Viga V2: origem (0,1), sem ObjectType -> perfil vem da entidade IfcIShapeProfileDef
        "#30=IFCCARTESIANPOINT((%s,%s,%s));" % (n(0), n(1), n(0)),
        "#31=IFCAXIS2PLACEMENT3D(#30,#3,#21);",
        "#32=IFCLOCALPLACEMENT(#6,#31);",
        "#33=IFCEXTRUDEDAREASOLID(#25,#13,#24,%s);" % n(5),
        "#34=IFCSHAPEREPRESENTATION($,'Body','SweptSolid',(#33));",
        "#35=IFCPRODUCTDEFINITIONSHAPE($,$,(#34));",
        "#36=IFCBEAM('BEAM0000000000000002',$,'Viga V2',$,$,#32,#35,$,.BEAM.);",
        # Viga sem posicionamento: deve ser descartada com motivo, nunca com coordenada padrão
        "#40=IFCBEAM('BEAM0000000000000003',$,'Viga sem local',$,$,$,#28,$,.BEAM.);",
        # Parede: fora das classes-alvo, não deve aparecer
        "#41=IFCWALL('WALL0000000000000001',$,'Parede',$,$,$,$,$);",
    ]
    body = "\n".join(l for l in lines if l)
    return (
        "ISO-10303-21;\nHEADER;\n"
        "FILE_DESCRIPTION(('Teste'),'2;1');\n"
        "FILE_NAME('teste.ifc','2026-12-31T00:00:00',(''),(''),'teste','teste','');\n"
        "FILE_SCHEMA(('IFC4'));\nENDSEC;\nDATA;\n"
        + body
        + "\nENDSEC;\nEND-ISO-10303-21;\n"
    )


def _mini_ifc(profile: str) -> str:
    """Viga 'Viga deslocada' com placement identidade, extrusão de 5 m em Z, perfil informado."""
    return (
        "ISO-10303-21;\nHEADER;\nFILE_SCHEMA(('IFC4'));\nENDSEC;\nDATA;\n"
        "#1=IFCSIUNIT(*,.LENGTHUNIT.,$,.METRE.);\n"
        "#2=IFCCARTESIANPOINT((0.,0.,0.));\n#3=IFCDIRECTION((0.,0.,1.));\n#4=IFCDIRECTION((1.,0.,0.));\n"
        "#5=IFCAXIS2PLACEMENT3D(#2,#3,#4);\n#6=IFCLOCALPLACEMENT($,#5);\n"
        "#11=IFCCARTESIANPOINT((0.,0.,0.));\n#12=IFCDIRECTION((0.,0.,1.));\n#13=IFCAXIS2PLACEMENT3D(#11,$,$);\n"
        "#14=IFCEXTRUDEDAREASOLID(#10,#13,#12,5.);\n"
        "#15=IFCSHAPEREPRESENTATION($,'Body','SweptSolid',(#14));\n"
        "#16=IFCPRODUCTDEFINITIONSHAPE($,$,(#15));\n"
        "#17=IFCBEAM('BEAMDEF000000000000001',$,'Viga deslocada',$,'V',#6,#16,$,.BEAM.);\n"
        + profile
        + "\nENDSEC;\nEND-ISO-10303-21;\n"
    )


class TestCype3DExtractor(unittest.TestCase):

    def _run(self, text: str):
        fd, path = tempfile.mkstemp(suffix=".ifc")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        self.addCleanup(os.remove, path)
        return Cype3DExtractor(path).extract()

    def _by_name(self, data, name):
        found = [e for e in data["elements"] if e["name"] == name]
        self.assertEqual(len(found), 1, "elemento %r não encontrado" % name)
        return found[0]

    def assertPoint(self, p, x, y, z):
        self.assertAlmostEqual(p["x"], x, places=6)
        self.assertAlmostEqual(p["y"], y, places=6)
        self.assertAlmostEqual(p["z"], z, places=6)

    # --- geometria --------------------------------------------------------

    def test_column_coordinates_exact(self):
        data = self._run(_fixture())
        col = self._by_name(data, "P1")
        self.assertEqual(col["ifc_type"], "IFCCOLUMN")
        self.assertEqual(col["category"], "StructuralColumns")
        self.assertPoint(col["start_point"], 1.0, 2.0, 3.0)
        self.assertPoint(col["end_point"], 1.0, 2.0, 6.5)
        self.assertAlmostEqual(col["length_m"], 3.5, places=6)

    def test_beam_coordinates_exact_with_rotation(self):
        data = self._run(_fixture())
        beam = self._by_name(data, "Viga V1")
        self.assertEqual(beam["category"], "StructuralFraming")
        self.assertPoint(beam["start_point"], 0.0, 0.0, 3.0)
        self.assertPoint(beam["end_point"], 0.0, 5.0, 3.0)
        self.assertAlmostEqual(beam["length_m"], 5.0, places=6)

    def test_beam_offset_placement(self):
        data = self._run(_fixture())
        beam = self._by_name(data, "Viga V2")
        self.assertPoint(beam["start_point"], 0.0, 1.0, 3.0)
        self.assertPoint(beam["end_point"], 0.0, 6.0, 3.0)

    # --- perfil -----------------------------------------------------------

    def test_profile_from_object_type_has_priority(self):
        data = self._run(_fixture())
        beam = self._by_name(data, "Viga V1")
        # ObjectType 'V20x40' vence o perfil 'W 250 x 38.5' da entidade
        self.assertEqual(beam["profile_name"], "V20x40")
        self.assertEqual(beam["profile_source"], "OBJECT_TYPE")

    def test_profile_falls_back_to_profile_entity_not_element_name(self):
        data = self._run(_fixture())
        beam = self._by_name(data, "Viga V2")
        self.assertEqual(beam["profile_name"], "W 250 x 38.5")
        self.assertEqual(beam["profile_source"], "PROFILE_ENTITY")
        self.assertEqual(beam["profile_kind"], "ISHAPE")
        self.assertNotEqual(beam["profile_name"], beam["name"])

    # --- descartes e negativos -------------------------------------------

    def test_missing_placement_is_skipped_not_defaulted(self):
        data = self._run(_fixture())
        names = [e["name"] for e in data["elements"]]
        self.assertNotIn("Viga sem local", names)
        reasons = [s["reason"] for s in data["skipped"]]
        self.assertIn("SEM_PLACEMENT", reasons)

    def test_non_target_class_is_ignored(self):
        data = self._run(_fixture())
        names = [e["name"] for e in data["elements"]] + [s.get("name", "") for s in data["skipped"]]
        self.assertNotIn("Parede", names)

    # --- unidades ---------------------------------------------------------

    def test_millimetre_units_are_converted_to_metres(self):
        data = self._run(_fixture(mm=True))
        col = self._by_name(data, "P1")
        self.assertPoint(col["start_point"], 1.0, 2.0, 3.0)
        self.assertPoint(col["end_point"], 1.0, 2.0, 6.5)
        self.assertEqual(data["metadata"]["unit_source"], "IFCSIUNIT_LENGTHUNIT_MILLI")

    def test_no_length_unit_is_skipped_not_assumed(self):
        # PROJECT_DIRECTIVES §5: sem unidade declarada não se assume metro nem milímetro
        data = self._run(_fixture(with_units=False))
        self.assertEqual(data["elements"], [])
        self.assertEqual(len(data["skipped"]), 4)
        self.assertTrue(all(s["reason"] == "UNIDADE_NAO_DECLARADA" for s in data["skipped"]))
        self.assertEqual(data["metadata"]["unit_source"], "NOT_DECLARED")
        self.assertEqual(data["metadata"]["units"], "UNKNOWN")

    def test_native_creation_flag_is_false(self):
        data = self._run(_fixture())
        self.assertIs(data["metadata"]["native_element_creation_verified"], False)

    # --- centro da seção (eixo não deslocado) -------------------------------

    def test_profile_position_offsets_axis(self):
        ifc = _mini_ifc(
            profile="#10=IFCRECTANGLEPROFILEDEF(.AREA.,'R',#50,0.2,0.4);"
            "#50=IFCAXIS2PLACEMENT2D(#51,$);#51=IFCCARTESIANPOINT((0.5,0.2));"
        )
        data = self._run(ifc)
        beam = self._by_name(data, "Viga deslocada")
        self.assertPoint(beam["start_point"], 0.5, 0.2, 0.0)
        self.assertPoint(beam["end_point"], 0.5, 0.2, 5.0)
        self.assertEqual(beam["profile_offset_source"], "PROFILE_POSITION")
        self.assertEqual(beam["geometry_confidence"], "HIGH")

    def test_arbitrary_profile_uses_polygon_centroid(self):
        ifc = _mini_ifc(
            profile="#10=IFCARBITRARYCLOSEDPROFILEDEF(.AREA.,'Q',#60);"
            "#60=IFCPOLYLINE((#61,#62,#63,#64,#61));"
            "#61=IFCCARTESIANPOINT((0.,0.));#62=IFCCARTESIANPOINT((0.4,0.));"
            "#63=IFCCARTESIANPOINT((0.4,0.2));#64=IFCCARTESIANPOINT((0.,0.2));"
        )
        data = self._run(ifc)
        beam = self._by_name(data, "Viga deslocada")
        self.assertPoint(beam["start_point"], 0.2, 0.1, 0.0)
        self.assertEqual(beam["profile_offset_source"], "POLYGON_CENTROID")

    def test_composite_profile_is_computed_when_subprofiles_are_arbitrary(self):
        ifc = _mini_ifc(
            profile="#10=IFCCOMPOSITEPROFILEDEF(.AREA.,'2C',(#70,#71),$);"
            "#70=IFCARBITRARYCLOSEDPROFILEDEF(.AREA.,'C1',#72);"
            "#72=IFCPOLYLINE((#61,#62,#63,#64,#61));"
            "#71=IFCARBITRARYCLOSEDPROFILEDEF(.AREA.,'C2',#73);"
            "#73=IFCPOLYLINE((#74,#75,#76,#77,#74));"
            "#61=IFCCARTESIANPOINT((0.,0.));#62=IFCCARTESIANPOINT((0.4,0.));"
            "#63=IFCCARTESIANPOINT((0.4,0.2));#64=IFCCARTESIANPOINT((0.,0.2));"
            "#74=IFCCARTESIANPOINT((0.,1.));#75=IFCCARTESIANPOINT((0.4,1.));"
            "#76=IFCCARTESIANPOINT((0.4,1.2));#77=IFCCARTESIANPOINT((0.,1.2));"
        )
        data = self._run(ifc)
        beam = self._by_name(data, "Viga deslocada")
        self.assertPoint(beam["start_point"], 0.2, 0.6, 0.0)
        self.assertEqual(beam["profile_offset_source"], "COMPOSITE_AREA_CENTROID")
        self.assertEqual(beam["geometry_confidence"], "HIGH")

    def test_unsupported_profile_marks_low_confidence(self):
        ifc = _mini_ifc(
            profile="#10=IFCTRAPEZIUMPROFILEDEF(.AREA.,'T',$,0.2,0.3,0.1,0.1,0.4);"
        )
        data = self._run(ifc)
        beam = self._by_name(data, "Viga deslocada")
        self.assertEqual(beam["profile_offset_source"], "NOT_COMPUTED")
        self.assertEqual(beam["geometry_confidence"], "LOW")

    # --- saída ------------------------------------------------------------

    def test_json_output_structure(self):
        fd, path = tempfile.mkstemp(suffix=".ifc")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(_fixture())
        self.addCleanup(os.remove, path)
        out_fd, out_path = tempfile.mkstemp(suffix=".json")
        os.close(out_fd)
        self.addCleanup(os.remove, out_path)
        Cype3DExtractor(path).save_json(out_path)
        with open(out_path, "r", encoding="utf-8") as f:
            content = json.load(f)
        self.assertIn("metadata", content)
        self.assertIn("elements", content)
        self.assertIn("skipped", content)
        self.assertEqual(content["metadata"]["total_elements"], 3)
        self.assertEqual(content["metadata"]["total_skipped"], 1)
        for key in ("global_id", "start_point", "end_point", "category", "profile_name"):
            self.assertIn(key, content["elements"][0])

    # --- regressão com arquivo real (opcional) ----------------------------

    @unittest.skipUnless(os.environ.get("BIM_REAL_IFC"), "defina BIM_REAL_IFC para rodar")
    def test_real_file_counts(self):
        data = Cype3DExtractor(os.environ["BIM_REAL_IFC"]).extract()
        # Estrutura.ifc: 151 IFCBEAM + 39 IFCCOLUMN (contagem verificada por leitura)
        self.assertEqual(len(data["elements"]) + len(data["skipped"]), 190)


if __name__ == "__main__":
    unittest.main()
