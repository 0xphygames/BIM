import unittest
from ifc_analyzer.classifiers.entity_classifier import classify_entity
from ifc_analyzer.models.geometry import GeometryInfoModel, GeometryRepresentationType

class TestEntityClassifier(unittest.TestCase):
    def test_native_column_classification(self):
        geom = GeometryInfoModel(
            representation_type=GeometryRepresentationType.SWEPT_SOLID,
            is_extruded=True
        )
        cls_type, is_proxy, is_analytical, is_reinf, conf = classify_entity(
            "IFCCOLUMN", "P101", "Pilar", geom, {}
        )
        self.assertEqual(cls_type, "COLUMN")
        self.assertFalse(is_proxy)
        self.assertEqual(conf, 1.0)

    def test_proxy_reclassification(self):
        geom = GeometryInfoModel(
            representation_type=GeometryRepresentationType.BREP,
            is_brep=True
        )
        psets = {"Pset_TQS_Padrao": {"Tipo": "Vigas"}}
        cls_type, is_proxy, is_analytical, is_reinf, conf = classify_entity(
            "IFCBUILDINGELEMENTPROXY", "Viga Generica", "Proxy", geom, psets
        )
        self.assertEqual(cls_type, "BEAM")
        self.assertTrue(is_proxy)
        self.assertGreater(conf, 0.5)

    def test_reinforcement_classification(self):
        geom = GeometryInfoModel()
        cls_type, is_proxy, is_analytical, is_reinf, conf = classify_entity(
            "IFCREINFORCINGBAR", "N1 ø10.0", "Rebar", geom, {}
        )
        self.assertEqual(cls_type, "REINFORCEMENT")
        self.assertTrue(is_reinf)
        self.assertEqual(conf, 1.0)

if __name__ == "__main__":
    unittest.main()
