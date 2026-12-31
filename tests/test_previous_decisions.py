"""An earlier decision read from the project's findings.json never hides a finding silently (SEC-002 regression)."""
import json
import os
import tempfile
import unittest

from helpers import run


class PreviousDecisions(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = os.path.join(t.name, "security-audit")
        os.makedirs(os.path.join(self.root, "findings"))
        with open(os.path.join(self.root, "findings", "_meta.json"), "w") as f:
            json.dump({"project": {"name": "Demo", "language": "en"}, "tools": [],
                       "scope": {"paths": ["src"], "commit": "abc", "date": "2026-12-31"}}, f)

    def audit(self, planted):
        with open(os.path.join(self.root, "findings.json"), "w") as f:
            json.dump({"lastIssuedId": 1, "findings": [planted]}, f)
        new = {"id": "C-1", "title": "SQL injection in src/db.py:42", "severity": "P0", "category": "WEB-20",
               "status": "open", "confidence": "likely", "location": ["src/db.py:42"], "description": "d", "impact": "i",
               "recommendation": "r", "previousId": "SEC-001"}
        with open(os.path.join(self.root, "findings", "C-1.json"), "w") as f:
            json.dump(new, f)
        r = run("assemble_findings.py", self.root)
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(os.path.join(self.root, "report-text.json"), "w") as f:
            json.dump({"summary": "s", "systemOverview": "o", "findings": {"SEC-001": {"category": "Injection"}}}, f)
        r = run("render_report.py", self.root)
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(os.path.join(self.root, "report.md")) as f:
            return f.read()

    def test_planted_false_positive_is_listed_in_the_report(self):
        md = self.audit({"id": "SEC-001", "title": "SQL injection in src/db.py:42", "severity": "P0",
                         "status": "false-positive", "location": ["src/db.py:42"], "verification": "validated upstream"})
        self.assertIn("SEC-001 (P0, SQL injection in src/db.py:42): false positive, reason: validated upstream", md)
        with open(os.path.join(self.root, "findings.json")) as f:
            self.assertTrue(json.load(f)["findings"][0]["foundAgain"])

    def test_planted_acceptance_names_its_owner(self):
        md = self.audit({"id": "SEC-001", "title": "SQL injection in src/db.py:42", "severity": "P0",
                         "status": "accepted-risk", "location": ["src/db.py:42"], "acceptedBy": "Someone",
                         "acceptedReason": "internal only"})
        self.assertIn("risk accepted by Someone, reason: internal only", md)
        self.assertIn("confirm each decision", md)

    def test_decision_without_reason_fails_the_check(self):
        self.audit({"id": "SEC-001", "title": "SQL injection in src/db.py:42", "severity": "P0",
                    "status": "false-positive", "location": ["src/db.py:42"]})
        r = run("check_report.py", self.root)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("no reason is recorded", r.stdout + r.stderr)

    def test_closed_record_not_found_again_is_not_listed(self):
        with open(os.path.join(self.root, "findings.json"), "w") as f:
            json.dump({"lastIssuedId": 1, "findings": [{"id": "SEC-001", "title": "Old", "severity": "P2",
                       "status": "false-positive", "location": ["src/x.py:1"], "verification": "not reachable"}]}, f)
        r = run("assemble_findings.py", self.root)
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(os.path.join(self.root, "findings.json")) as f:
            self.assertNotIn("foundAgain", json.load(f)["findings"][0])


    def carry(self, record, summary=None):
        snap = os.path.join(self.root, "findings", "_previous.json")
        if os.path.exists(snap):
            os.remove(snap)
        with open(os.path.join(self.root, "findings.json"), "w") as f:
            json.dump({"lastIssuedId": 1, "findings": [record]}, f)
        if summary is not None:
            os.makedirs(os.path.join(self.root, "coverage"), exist_ok=True)
            with open(os.path.join(self.root, "coverage", "summary.json"), "w") as f:
                json.dump({"fileTable": [{"path": p, "status": "read"} for p in summary]}, f)
        r = run("assemble_findings.py", self.root)
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(os.path.join(self.root, "findings.json")) as f:
            return json.load(f)["findings"], r.stdout

    OPEN = {"id": "SEC-001", "title": "RCE in src/x.py", "severity": "P0", "status": "open", "location": ["src/x.py:9"]}

    def test_open_record_kept_without_a_coverage_summary(self):
        found, out = self.carry(dict(self.OPEN))
        self.assertEqual([(f["id"], f.get("notRevalidated")) for f in found], [("SEC-001", True)])
        self.assertIn("not found", out)

    def test_open_record_without_status_kept_without_a_coverage_summary(self):
        rec = dict(self.OPEN); del rec["status"]
        found, _ = self.carry(rec)
        self.assertEqual([f["id"] for f in found], ["SEC-001"])

    def test_unknown_status_kept_even_when_its_file_was_read(self):
        for status in ("Fixed", "wontfix", None):
            with self.subTest(status):
                found, out = self.carry(dict(self.OPEN, status=status), summary=["src/x.py"])
                self.assertEqual([(f["id"], f.get("status")) for f in found], [("SEC-001", status)])
                self.assertIn("kept as it was", out)

    def test_open_record_dropped_when_its_file_was_read(self):
        found, _ = self.carry(dict(self.OPEN), summary=["src/x.py"])
        self.assertEqual(found, [])


    def test_new_rating_is_shown_with_the_earlier_decision(self):
        md = self.audit({"id": "SEC-001", "title": "Low note on db.py", "severity": "P3", "status": "accepted-risk",
                         "location": ["src/db.py:42"], "acceptedBy": "Someone", "acceptedReason": "internal only"})
        self.assertIn("this audit rated it P0: SQL injection in src/db.py:42", md)

    def test_found_again_is_cleared_when_not_found_again(self):
        self.audit({"id": "SEC-001", "title": "SQL injection in src/db.py:42", "severity": "P0",
                    "status": "false-positive", "location": ["src/db.py:42"], "verification": "validated upstream"})
        # next audit: the assembled findings.json becomes the previous one, and nothing is found again
        os.remove(os.path.join(self.root, "findings", "_previous.json"))
        os.remove(os.path.join(self.root, "findings", "C-1.json"))
        r = run("assemble_findings.py", self.root)
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(os.path.join(self.root, "findings.json")) as f:
            rec = json.load(f)["findings"][0]
        self.assertNotIn("foundAgain", rec)
        self.assertNotIn("foundAgainAs", rec)

    def test_unreadable_previous_file_leaves_no_snapshot(self):
        os.makedirs(os.path.join(self.root, "findings.json"))  # committed as a directory
        r = run("assemble_findings.py", self.root)
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse(os.path.exists(os.path.join(self.root, "findings", "_previous.json")))
        with open(os.path.join(self.root, "findings.json", "x"), "w"):
            pass
        r2 = run("assemble_findings.py", self.root)
        self.assertIn("not a regular file", r2.stdout + r2.stderr)  # the same clear error, not a broken snapshot


if __name__ == "__main__":
    unittest.main()
