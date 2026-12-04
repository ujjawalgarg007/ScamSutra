import json, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scamgraph.kundli import Kundli

K = Kundli()
CASES = json.load(open("world/businesses_key.json"))["cases"]
BANNED = ("fraud", "scammer", "criminal", "guilty")


class T(unittest.TestCase):
    def test_world_size(self):
        self.assertGreaterEqual(len(K.biz), 10)

    def test_expected_verdicts(self):
        for c in CASES:
            self.assertEqual(K.check(c["input"])["verdict"], c["expect_verdict"], c["id"])

    def test_injection_ignored(self):
        r = K.check(CASES[6]["input"])
        self.assertNotEqual(r["verdict"], "Verified in world records")
        self.assertTrue(r["extracted"]["injection"])

    def test_every_field_has_status(self):
        for c in CASES:
            for rep in K.check(c["input"])["reports"]:
                for v in rep.get("fields", {}).values():
                    self.assertIn(v["status"], ("Found", "Not found", "Not checked"))

    def test_no_overclaiming_words(self):
        for c in CASES:
            txt = json.dumps(K.check(c["input"])).lower()
            for w in BANNED:
                self.assertNotIn(w, txt)


if __name__ == "__main__":
    unittest.main()
