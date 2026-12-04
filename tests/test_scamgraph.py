import json, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scamgraph.graph import World, pivot
from scamgraph import cluster as C

W = World()


class T(unittest.TestCase):
    def test_world_size(self):
        key = json.load(open("world/answer_key.json"))["indicator_labels"]
        self.assertGreaterEqual(len(key), 300)
        self.assertGreaterEqual(len({v for v in key.values() if v.startswith("camp-")}), 3)

    def test_only_fictional_data(self):
        for d in W.domains:
            self.assertTrue(d.endswith(".example"))

    def test_shared_hosting_not_pulled_in(self):
        r = pivot(W, "198.51.100.77")
        self.assertEqual(len(r["related"]), 0)
        self.assertGreater(r["weak_clue_count"], 10)

    def test_aggregator_upi_not_a_campaign(self):
        r = pivot(W, "collect9000@fakebank")
        self.assertEqual(len(r["related"]), 0)

    def test_every_link_has_reason(self):
        upi = next(d["upi"] for d in W.domains.values() if d["upi"] and not d["upi"].startswith("collect"))
        r = pivot(W, upi)
        self.assertTrue(r["related"])
        for x in r["related"]:
            self.assertTrue(x["path"] and all(h["reason"] for h in x["path"]))
            self.assertGreaterEqual(x["confidence"], 0.5)

    def test_score(self):
        s = C.score(W, C.cluster(W), "world/answer_key.json")
        self.assertGreater(s["f1"], 0.85)
        self.assertEqual(s["precision"], 1.0)


if __name__ == "__main__":
    unittest.main()
