#!/usr/bin/env python3
"""
Rigorous unit tests for extract_cype3d_ifc.py and pure helpers of pyRevit script.py.
Runnable with either:
    python3 -m unittest discover -s tools/cype3d_to_revit/tests -v
or:
    pytest tools/cype3d_to_revit/tests -v
"""

import hashlib
import importlib.util
import math
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
EXTRACTOR_DIR = REPO_ROOT / "tools" / "cype3d_to_revit"
PYREVIT_SCRIPT = (
    REPO_ROOT
    / "Cype3DImport.extension"
    / "Cype3D.tab"
    / "Import.panel"
    / "ImportarBarras.pushbutton"
    / "script.py"
)

sys.path.insert(0, str(EXTRACTOR_DIR))
from extract_cype3d_ifc import extract_cype3d_bars  # noqa: E402


def _load_pyrevit_module():
    spec = importlib.util.spec_from_file_location("cype3d_pyrevit_script", str(PYREVIT_SCRIPT))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _write_temp_ifc(content: str) -> Path:
    tf = tempfile.NamedTemporaryFile(mode="w", suffix=".ifc", delete=False, encoding="utf-8")
    tf.write(content)
    tf.close()
    return Path(tf.name)


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


# Synthetic IFC4 fixture in METRES covering:
#  - Storey at (1.0, 2.0, 0.0)
#  - P1: vertical IfcColumn (IfcRectangleProfileDef 0.20x0.40) from (0,0,0) local -> (1,2,0) to (1,2,3.0) world, rotated 90 deg
#  - M1: inclined IfcBeam (IfcIShapeProfileDef + ObjectType 'W 250 x 38.5') from (0,0,0) to (3,0,3.5) world (no storey offset)
#  - C2: slanted IfcColumn (IfcCircleProfileDef R=0.15) from (5,0,0) to (6,0,3.0) world
#  - V2: beam with IfcCompositeProfileDef (two rectangles) and empty ObjectType -> profile name from composite label
#  - S1: IfcStructuralCurveMember with IfcPolyline under nested IfcLocalPlacement (offset 10, 0, 2)
#  - B1: non-extruded IfcBeam (IfcFacetedBrep) -> must go into skipped[]
SYNTHETIC_IFC4_METRES = """ISO-10303-21;
HEADER;
FILE_DESCRIPTION(('ViewDefinition [ReferenceView_V1.2]'),'2;1');
FILE_NAME('Estrutura_sintetico.ifc','2026-12-31T00:00:00',('Eng'),(''),'Synthetic','CYPE 3D Test','');
FILE_SCHEMA(('IFC4'));
ENDSEC;
DATA;
#1=IFCSIUNIT(*,.LENGTHUNIT.,$,.METRE.);
#2=IFCUNITASSIGNMENT((#1));
#3=IFCCARTESIANPOINT((0.,0.,0.));
#4=IFCDIRECTION((0.,0.,1.));
#5=IFCDIRECTION((1.,0.,0.));
#6=IFCDIRECTION((0.,1.,0.));
#7=IFCAXIS2PLACEMENT3D(#3,#4,#5);
#8=IFCLOCALPLACEMENT($,#7);
#9=IFCGEOMETRICREPRESENTATIONCONTEXT($,'Model',3,1.E-05,#7,$);
#10=IFCPROJECT('0ProjGuid0000000000001',$,'TestProject',$,$,$,$,(#9),#2);
#11=IFCCARTESIANPOINT((1.,2.,0.));
#12=IFCAXIS2PLACEMENT3D(#11,#4,#5);
#13=IFCLOCALPLACEMENT(#8,#12);
#14=IFCBUILDINGSTOREY('0StGuid000000000000001',$,'Nivel 0',$,$,#13,$,$,.ELEMENT.,0.);

#20=IFCMATERIAL('Aco A572');
#21=IFCMATERIAL('Concreto C30');

/* --- P1: Vertical Column (world (1,2,0) -> (1,2,3.0), rotated 90 deg around Z) --- */
#30=IFCAXIS2PLACEMENT3D(#3,#4,#6);
#31=IFCLOCALPLACEMENT(#13,#30);
#32=IFCAXIS2PLACEMENT2D(#3,#5);
#33=IFCRECTANGLEPROFILEDEF(.AREA.,'R20x40',#32,0.20,0.40);
#34=IFCEXTRUDEDAREASOLID(#33,#7,#4,3.0);
#35=IFCSHAPEREPRESENTATION(#9,'Body','SweptSolid',(#34));
#36=IFCPRODUCTDEFINITIONSHAPE($,$,(#35));
#37=IFCCOLUMN('0ColGuidP1000000000001',$,'Pilar P1',$,$,#31,#36,$,.COLUMN.);

/* --- M1: Inclined Beam (world (0,0,0) -> (3,0,3.5), IfcIShapeProfileDef, ObjectType 'W 250 x 38.5') --- */
#40=IFCAXIS2PLACEMENT3D(#3,#4,#5);
#41=IFCLOCALPLACEMENT(#8,#40);
#42=IFCISHAPEPROFILEDEF(.AREA.,'IPE_RAW',#32,0.148,0.262,0.0066,0.0112,0.012);
#43=IFCDIRECTION((0.6507913734559685,0.,0.7592566023652966));
#44=IFCDIRECTION((-0.7592566023652966,0.,0.6507913734559685));
#45=IFCAXIS2PLACEMENT3D(#3,#43,#6);
#46=IFCEXTRUDEDAREASOLID(#42,#45,#4,4.6097722286464435);
#47=IFCSHAPEREPRESENTATION(#9,'Body','SweptSolid',(#46));
#48=IFCPRODUCTDEFINITIONSHAPE($,$,(#47));
#49=IFCBEAM('0BeamGuidM100000000001',$,'Barra M1',$,'W 250 x 38.5',#41,#48,$,.BEAM.);

/* --- C2: Slanted Column (world (5,0,0) -> (6,0,3.0), circular R=0.15) --- */
#50=IFCCARTESIANPOINT((5.,0.,0.));
#51=IFCAXIS2PLACEMENT3D(#50,#4,#5);
#52=IFCLOCALPLACEMENT(#8,#51);
#53=IFCCIRCLEPROFILEDEF(.AREA.,'D300',#32,0.15);
#54=IFCDIRECTION((0.31622776601683794,0.,0.9486832980505138));
#55=IFCAXIS2PLACEMENT3D(#3,#54,#6);
#56=IFCEXTRUDEDAREASOLID(#53,#55,#4,3.1622776601683795);
#57=IFCSHAPEREPRESENTATION(#9,'Body','SweptSolid',(#56));
#58=IFCPRODUCTDEFINITIONSHAPE($,$,(#57));
#59=IFCCOLUMN('0ColGuidC2000000000002',$,'Pilar C2',$,$,#52,#58,$,.COLUMN.);

/* --- V2: Beam with IfcCompositeProfileDef (empty ObjectType -> composite Label) --- */
#60=IFCCARTESIANPOINT((0.,4.,3.));
#61=IFCAXIS2PLACEMENT3D(#60,#5,#6);
#62=IFCLOCALPLACEMENT(#8,#61);
#63=IFCRECTANGLEPROFILEDEF(.AREA.,'Sub1',#32,0.10,0.20);
#64=IFCRECTANGLEPROFILEDEF(.AREA.,'Sub2',#32,0.10,0.20);
#65=IFCCOMPOSITEPROFILEDEF(.AREA.,$,(#63,#64),'2L-100x200');
#66=IFCEXTRUDEDAREASOLID(#65,#7,#4,4.0);
#67=IFCSHAPEREPRESENTATION(#9,'Body','SweptSolid',(#66));
#68=IFCPRODUCTDEFINITIONSHAPE($,$,(#67));
#69=IFCBEAM('0BeamGuidV200000000002',$,'Viga V2',$,$,#62,#68,$,.BEAM.);

/* --- S1: IfcStructuralCurveMember with IfcPolyline under nested placement (10,0,2) --- */
#70=IFCCARTESIANPOINT((10.,0.,2.));
#71=IFCAXIS2PLACEMENT3D(#70,#4,#5);
#72=IFCLOCALPLACEMENT(#8,#71);
#73=IFCCARTESIANPOINT((0.,0.,0.));
#74=IFCCARTESIANPOINT((0.,6.,0.));
#75=IFCPOLYLINE((#73,#74));
#76=IFCSHAPEREPRESENTATION(#9,'Axis','Curve3D',(#75));
#77=IFCPRODUCTDEFINITIONSHAPE($,$,(#76));
#78=IFCSTRUCTURALCURVEMEMBER('0StrGuidS1000000000001',$,'Membro S1',$,'IPE 200',#72,#77,.RIGID_JOINED_MEMBER.);

/* --- B1: Non-extruded B-Rep Beam (must be skipped, never default coords) --- */
#80=IFCCLOSEDSHELL(());
#81=IFCFACETEDBREP(#80);
#82=IFCSHAPEREPRESENTATION(#9,'Body','Brep',(#81));
#83=IFCPRODUCTDEFINITIONSHAPE($,$,(#82));
#84=IFCBEAM('0BeamGuidB100000000003',$,'Viga BRep',$,'X',#41,#83,$,.BEAM.);

#90=IFCRELCONTAINEDINSPATIALSTRUCTURE('0RelSt0000000000000001',$,$,$,(#37,#49,#59,#69,#84),#14);
#91=IFCRELASSOCIATESMATERIAL('0RelMat000000000000001',$,$,$,(#49,#69,#78),#20);
#92=IFCRELASSOCIATESMATERIAL('0RelMat000000000000002',$,$,$,(#37,#59),#21);
ENDSEC;
END-ISO-10303-21;
"""


class TestExtractCype3dIfc(unittest.TestCase):
    def setUp(self):
        self._tmp_files = []

    def tearDown(self):
        for p in self._tmp_files:
            if p.exists():
                p.unlink()

    def _make_ifc(self, text: str) -> Path:
        p = _write_temp_ifc(text)
        self._tmp_files.append(p)
        return p

    def test_exact_coordinates_profiles_and_readonly_sha256(self):
        ifc_path = self._make_ifc(SYNTHETIC_IFC4_METRES)
        sha_before = _sha256(ifc_path)

        payload = extract_cype3d_bars(ifc_path)

        self.assertEqual(payload["source"]["ifc_schema"], "IFC4")
        self.assertEqual(payload["source"]["original_length_unit"], "METRE")
        self.assertEqual(payload["source"]["length_factor_to_meters"], 1.0)
        self.assertTrue(payload["source"]["source_unchanged"])
        self.assertEqual(_sha256(ifc_path), sha_before)

        by_name = {b["name"]: b for b in payload["bars"]}
        self.assertEqual(len(payload["bars"]), 5)
        self.assertEqual(len(payload["skipped"]), 1)
        self.assertEqual(payload["skipped"][0]["name"], "Viga BRep")
        self.assertEqual(payload["skipped"][0]["reason"], "NON_EXTRUDED_REPRESENTATION")

        # P1: Vertical column with storey offset (1,2,0) and 90 deg rotation
        p1 = by_name["Pilar P1"]
        self.assertEqual(p1["category"], "COLUMN")
        self.assertFalse(p1["is_slanted"])
        for a, b in zip(p1["start_m"], (1.0, 2.0, 0.0)):
            self.assertAlmostEqual(a, b, places=5)
        for a, b in zip(p1["end_m"], (1.0, 2.0, 3.0)):
            self.assertAlmostEqual(a, b, places=5)
        self.assertAlmostEqual(p1["length_m"], 3.0, places=5)
        self.assertAlmostEqual(p1["cross_section_rotation_rad"], math.pi / 2.0, places=5)
        # Profile name MUST come from IfcRectangleProfileDef ('R20x40'), NEVER 'Pilar P1'
        self.assertEqual(p1["profile"]["name"], "R20x40")
        self.assertEqual(p1["profile"]["name_source"], "IFCRECTANGLEPROFILEDEF")
        self.assertAlmostEqual(p1["profile"]["dimensions_m"]["width"], 0.20, places=5)
        self.assertAlmostEqual(p1["profile"]["dimensions_m"]["depth"], 0.40, places=5)
        self.assertEqual(p1["material_name"], "Concreto C30")

        # M1: Inclined beam (0,0,0) -> (3,0,3.5) with ObjectType 'W 250 x 38.5' & IfcIShapeProfileDef
        m1 = by_name["Barra M1"]
        self.assertEqual(m1["category"], "BEAM")
        for a, b in zip(m1["start_m"], (0.0, 0.0, 0.0)):
            self.assertAlmostEqual(a, b, places=5)
        for a, b in zip(m1["end_m"], (3.0, 0.0, 3.5)):
            self.assertAlmostEqual(a, b, places=5)
        self.assertAlmostEqual(m1["length_m"], math.hypot(3.0, 3.5), places=5)
        self.assertEqual(m1["profile"]["name"], "W 250 x 38.5")
        self.assertEqual(m1["profile"]["name_source"], "ObjectType")
        self.assertEqual(m1["profile"]["ifc_type"], "IFCISHAPEPROFILEDEF")
        self.assertEqual(m1["profile"]["entity_profile_name"], "IPE_RAW")
        self.assertAlmostEqual(m1["profile"]["dimensions_m"]["width"], 0.148, places=5)
        self.assertAlmostEqual(m1["profile"]["dimensions_m"]["depth"], 0.262, places=5)
        self.assertAlmostEqual(m1["profile"]["dimensions_m"]["web_thickness"], 0.0066, places=5)
        self.assertAlmostEqual(m1["profile"]["dimensions_m"]["flange_thickness"], 0.0112, places=5)

        # C2: Slanted circular column (5,0,0) -> (6,0,3.0)
        c2 = by_name["Pilar C2"]
        self.assertEqual(c2["category"], "COLUMN")
        self.assertTrue(c2["is_slanted"])
        for a, b in zip(c2["start_m"], (5.0, 0.0, 0.0)):
            self.assertAlmostEqual(a, b, places=5)
        for a, b in zip(c2["end_m"], (6.0, 0.0, 3.0)):
            self.assertAlmostEqual(a, b, places=5)
        self.assertAlmostEqual(c2["profile"]["dimensions_m"]["diameter"], 0.30, places=5)

        # V2: Composite profile beam (0,4,3) -> (4,4,3)
        v2 = by_name["Viga V2"]
        self.assertEqual(v2["profile"]["name"], "2L-100x200")
        self.assertEqual(v2["profile"]["ifc_type"], "IFCCOMPOSITEPROFILEDEF")
        self.assertEqual(len(v2["profile"]["constituents"]), 2)
        for a, b in zip(v2["start_m"], (0.0, 4.0, 3.0)):
            self.assertAlmostEqual(a, b, places=5)
        for a, b in zip(v2["end_m"], (4.0, 4.0, 3.0)):
            self.assertAlmostEqual(a, b, places=5)

        # S1: IfcStructuralCurveMember (IfcPolyline + nested placement offset (10,0,2))
        s1 = by_name["Membro S1"]
        self.assertEqual(s1["ifc_class"], "IFCSTRUCTURALCURVEMEMBER")
        for a, b in zip(s1["start_m"], (10.0, 0.0, 2.0)):
            self.assertAlmostEqual(a, b, places=5)
        for a, b in zip(s1["end_m"], (10.0, 6.0, 2.0)):
            self.assertAlmostEqual(a, b, places=5)
        self.assertEqual(s1["profile"]["name"], "IPE 200")
        self.assertEqual(s1["profile"]["name_source"], "ObjectType")

    def test_millimetre_unit_scaling(self):
        ifc_mm = """ISO-10303-21;
HEADER;
FILE_SCHEMA(('IFC4'));
ENDSEC;
DATA;
#1=IFCSIUNIT(*,.LENGTHUNIT.,.MILLI.,.METRE.);
#2=IFCUNITASSIGNMENT((#1));
#3=IFCCARTESIANPOINT((0.,0.,0.));
#4=IFCDIRECTION((0.,0.,1.));
#5=IFCDIRECTION((1.,0.,0.));
#6=IFCAXIS2PLACEMENT3D(#3,#4,#5);
#7=IFCLOCALPLACEMENT($,#6);
#8=IFCCARTESIANPOINT((1000.,2000.,3000.));
#9=IFCAXIS2PLACEMENT3D(#8,#5,#4);
#10=IFCLOCALPLACEMENT(#7,#9);
#11=IFCAXIS2PLACEMENT2D(#3,#5);
#12=IFCRECTANGLEPROFILEDEF(.AREA.,'150x400',#11,150.,400.);
#13=IFCEXTRUDEDAREASOLID(#12,#6,#4,5000.);
#14=IFCSHAPEREPRESENTATION($,'Body','SweptSolid',(#13));
#15=IFCPRODUCTDEFINITIONSHAPE($,$,(#14));
#16=IFCBEAM('0MmBeam000000000000001',$,'Viga V1',$,$,#10,#15,$,.BEAM.);
ENDSEC;
END-ISO-10303-21;
"""
        payload = extract_cype3d_bars(self._make_ifc(ifc_mm))
        self.assertEqual(payload["source"]["original_length_unit"], "MILLI_METRE")
        self.assertAlmostEqual(payload["source"]["length_factor_to_meters"], 0.001, places=8)
        b = payload["bars"][0]
        for a, exp in zip(b["start_m"], (1.0, 2.0, 3.0)):
            self.assertAlmostEqual(a, exp, places=5)
        for a, exp in zip(b["end_m"], (6.0, 2.0, 3.0)):
            self.assertAlmostEqual(a, exp, places=5)
        self.assertAlmostEqual(b["profile"]["dimensions_m"]["width"], 0.15, places=5)
        self.assertAlmostEqual(b["profile"]["dimensions_m"]["depth"], 0.40, places=5)

    def test_missing_unit_never_assumes_scale(self):
        ifc_no_unit = """ISO-10303-21;
HEADER;
FILE_SCHEMA(('IFC4'));
ENDSEC;
DATA;
#3=IFCCARTESIANPOINT((0.,0.,0.));
#4=IFCDIRECTION((0.,0.,1.));
#5=IFCDIRECTION((1.,0.,0.));
#6=IFCAXIS2PLACEMENT3D(#3,#4,#5);
#7=IFCLOCALPLACEMENT($,#6);
#11=IFCAXIS2PLACEMENT2D(#3,#5);
#12=IFCRECTANGLEPROFILEDEF(.AREA.,'20x40',#11,0.2,0.4);
#13=IFCEXTRUDEDAREASOLID(#12,#6,#4,3.0);
#14=IFCSHAPEREPRESENTATION($,'Body','SweptSolid',(#13));
#15=IFCPRODUCTDEFINITIONSHAPE($,$,(#14));
#16=IFCCOLUMN('0NoUnitCol000000000001',$,'P1',$,$,#7,#15,$,.COLUMN.);
ENDSEC;
END-ISO-10303-21;
"""
        payload = extract_cype3d_bars(self._make_ifc(ifc_no_unit))
        self.assertIsNone(payload["source"]["length_factor_to_meters"])
        self.assertEqual(payload["source"]["original_length_unit"], "UNKNOWN")
        self.assertEqual(len(payload["bars"]), 0)
        self.assertEqual(payload["skipped"][0]["reason"], "UNKNOWN_LENGTH_UNIT")

    def test_pyrevit_helpers_no_silent_fallback(self):
        mod = _load_pyrevit_module()
        self.assertAlmostEqual(mod.meters_to_feet(1.0), 3.280839895013123, places=9)

        # Case 1: mapped profile matches ignoring extra whitespace/case
        mapping = {
            "defaults": {"allow_default_fallback": False},
            "profiles": {
                "W 250 x 38.5": {
                    "category": "BEAM",
                    "family_name": "W-Wide Flange",
                    "type_name": "W250x38.5",
                }
            },
        }
        warns = []
        plan = mod.resolve_symbol_plan(mapping, "BEAM", "w 250  x 38.5", {}, warns)
        self.assertEqual(plan["status"], "MAPPED")
        self.assertEqual(plan["type_name"], "W250x38.5")
        self.assertEqual(len(warns), 0)

        # Case 2: unmapped with allow_default_fallback=False -> UNMAPPED + explicit warning
        warns2 = []
        plan2 = mod.resolve_symbol_plan(mapping, "BEAM", "W 999 x 99", {}, warns2)
        self.assertEqual(plan2["status"], "UNMAPPED")
        self.assertEqual(len(warns2), 1)
        self.assertIn("WARNING", warns2[0])
        self.assertIn("W 999 x 99", warns2[0])

        # Case 3: unmapped with explicit default configured -> EXPLICIT_DEFAULT_FALLBACK + warning
        mapping_fb = {
            "defaults": {
                "allow_default_fallback": True,
                "default_beam_family_name": "Viga Retangular",
                "default_beam_base_type": "20x40",
            },
            "profiles": {},
        }
        warns3 = []
        plan3 = mod.resolve_symbol_plan(mapping_fb, "BEAM", "W 250x38.5", {}, warns3)
        self.assertEqual(plan3["status"], "EXPLICIT_DEFAULT_FALLBACK")
        self.assertEqual(plan3["family_name"], "Viga Retangular")
        self.assertEqual(len(warns3), 1)
        self.assertIn("W 250x38.5", warns3[0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
