import json
import unittest

from scamgraph import ingest
from scamgraph.graph import World


class IngestTests(unittest.TestCase):
    def test_csv_rows_are_validated(self):
        rows, errs = ingest.parse_upload("domain,registered,upi\na-test.example,2026-11-01,x@fakebank\nbad row,nope,\n")
        self.assertEqual(len(rows), 1)
        self.assertEqual(len(errs), 1)
        self.assertEqual(rows[0]["status"], "live")

    def test_json_formats(self):
        rec = {"domain": "b-test.example", "registered": "2026-11-02"}
        self.assertEqual(len(ingest.parse_upload(json.dumps({"domains": [rec]}))[0]), 1)
        self.assertEqual(len(ingest.parse_upload(json.dumps([rec]))[0]), 1)

    def test_bad_date_is_skipped(self):
        rows, errs = ingest.parse_upload("domain,registered\nc-test.example,31/12/2026\n")
        self.assertEqual(rows, [])
        self.assertEqual(len(errs), 1)

    def test_world_extra_adds_domains_without_changing_files(self):
        base = World()
        rows, _ = ingest.parse_upload("domain,registered,upi\nd-test.example,2026-11-03,x@fakebank\n")
        w = World(extra=rows)
        self.assertEqual(len(w.domains), len(base.domains) + 1)
        self.assertEqual(w.degree("upi", "x@fakebank"), 1)
        self.assertNotIn("d-test.example", World().domains)


if __name__ == "__main__":
    unittest.main()
