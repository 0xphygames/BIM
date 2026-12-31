import unittest
from ifc_analyzer.models import BIMElementModel, GeometryInfoModel, GeometryRepresentationType, IncompatibilitySeverity
from ifc_analyzer.validators import validate_cypecad_compatibility, validate_cype3d_compatibility

class TestValidators(unittest.TestCase):
    def test_cypecad_brep_validation(self):
        geom = GeometryInfoModel(
            representation_type=GeometryRepresentationType.BREP,
            ifc_shape_entity="IfcFacetedBrep",
            is_brep=True
        )
        elem = BIMElementModel(
            global_id="GID_123",
            express_id=123,
            ifc_class="IFCCOLUMN",
            name="P1",
            geometry=geom
        )
        issues = validate_cypecad_compatibility([elem], coordinate_offset_m=0.0)
        self.assertTrue(any(i.issue_code == "CYPECAD_BREP_GEOMETRY" for i in issues))
        self.assertEqual(issues[0].severity, IncompatibilitySeverity.CRITICAL)

    def test_cype3d_missing_analytical_validation(self):
        elem = BIMElementModel(
            global_id="GID_456",
            express_id=456,
            ifc_class="IFCBEAM",
            name="V1",
            is_analytical=False
        )
        issues = validate_cype3d_compatibility([elem])
        self.assertTrue(any(i.issue_code == "CYPE3D_NO_ANALYTICAL_MODEL" for i in issues))

if __name__ == "__main__":
    unittest.main()
