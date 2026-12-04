import os
import unittest

from scamgraph import explain, ui


class ExplainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old = ui.I.EXTRA
        ui.I.EXTRA = os.path.join(os.path.dirname(__file__), "no_such_extra.json")
        cls.app = ui.App()

    @classmethod
    def tearDownClass(cls):
        ui.I.EXTRA = cls.old

    def setUp(self):
        os.environ.pop("GEMINI_API_KEY", None)

    def test_link_explained_offline(self):
        seed = self.app.camps[0][0]
        upi = self.app.w.domains[seed]["upi"]
        r = explain.explain(self.app, {"kind": ["link"], "seed": [seed], "target": [upi]})
        self.assertEqual(r["source"], "offline")
        self.assertIn("confidence", r["text"])
        self.assertIn("No AI key", r["note"])

    def test_campaign_explained_offline(self):
        r = explain.explain(self.app, {"kind": ["campaign"], "id": ["0"]})
        self.assertEqual(r["source"], "offline")
        self.assertIn("Cluster 0", r["text"])

    def test_bad_input_is_an_error_not_a_crash(self):
        self.assertIn("error", explain.explain(self.app, {"kind": ["link"], "seed": ["nope"], "target": ["x"]}))
        self.assertIn("error", explain.explain(self.app, {"kind": ["campaign"], "id": ["99"]}))

    def test_bad_key_falls_back_to_offline(self):
        os.environ["GEMINI_API_KEY"] = "invalid-test-key"
        try:
            r = explain.explain(self.app, {"kind": ["campaign"], "id": ["0"]})
            self.assertEqual(r["source"], "offline")
            self.assertTrue(r["note"])
        finally:
            os.environ.pop("GEMINI_API_KEY", None)


if __name__ == "__main__":
    unittest.main()
