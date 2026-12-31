import unittest
import os
from ifc_analyzer.parsers.step_reader import parse_step_params, NativeSTEPParser
from ifc_analyzer.parsers.ifc_wrapper import IFCModelWrapper

class TestSTEPParser(unittest.TestCase):
    def test_parse_step_params(self):
        raw = "'V149', 149, .T., (#10, #20), IFCLENGTHMEASURE(40.)"
        params = parse_step_params(raw)
        self.assertEqual(params[0], "V149")
        self.assertEqual(params[1], 149)
        self.assertEqual(params[2], True)
        self.assertEqual(params[3], [10, 20])
        self.assertEqual(params[4], 40.0)

    def test_real_file_parser(self):
        real_path = "/workspace/knowledge/642B-EST-EPR-IFC-R02.txt"
        if os.path.exists(real_path):
            wrapper = IFCModelWrapper(real_path)
            self.assertEqual(wrapper.schema, "IFC2X3")
            beams = wrapper.get_by_type("IFCBEAM")
            self.assertGreater(len(beams), 0)

if __name__ == "__main__":
    unittest.main()
