import json
import os
import tempfile
import unittest

from scamgraph import ui, ingest


class UiTests(unittest.TestCase):
    def test_parse_csv_and_json_validate_rows(self):
        rows, errs = ingest.parse_upload("domain,registered,upi\na-test.example,2026-11-01,x@fakebank\nbad row,nope,\n")
        self.assertEqual(len(rows), 1)
        self.assertEqual(len(errs), 1)
        rows, errs = ingest.parse_upload(json.dumps({"domains": [{"domain": "b-test.example", "registered": "2026-11-02"}]}))
        self.assertEqual(rows[0]["status"], "live")

    def test_ingest_changes_world_and_reset_restores_it(self):
        old = ingest.EXTRA
        ingest.EXTRA = os.path.join(tempfile.mkdtemp(), "extra.json")
        try:
            app = ui.App()
            n = len(app.w.domains)
            seed = next(m[0] for m in app.camps if app.w.domains[m[0]].get("upi") and not app.w.is_hub("upi", app.w.domains[m[0]]["upi"]))
            upi = app.w.domains[seed]["upi"]
            r = app.ingest("domain,registered,upi\nnew-ingest-test.example,2026-11-05,%s\n" % upi)
            self.assertEqual(r["added"], 1)
            self.assertEqual(len(app.w.domains), n + 1)
            self.assertIn("new-ingest-test.example", app.w.domains)
            self.assertTrue(any("new-ingest-test.example" in m for m in app.camps))
            app.reset()
            self.assertEqual(len(app.w.domains), n)
        finally:
            ingest.EXTRA = old


if __name__ == "__main__":
    unittest.main()
