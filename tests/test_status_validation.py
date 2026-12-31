"""A finding cannot leave the report through a wrong or unexplained status (SEC-013 regression)."""
import json
import os
import tempfile
import unittest

from helpers import run

BASE = {"title": "SQL injection", "severity": "P0", "category": "WEB-20", "confidence": "likely",
        "location": ["src/db.py:42"], "description": "d", "impact": "i", "recommendation": "r"}
BAD = {"unknown value": {"status": "closed"}, "wrong case": {"status": "Fixed"}, "null": {"status": None},
       "fixed by this audit": {"status": "fixed", "verification": "done"},
       "fixed with a previousId naming no record": {"status": "fixed", "verification": "done", "previousId": "SEC-999"},
       "accepted without owner": {"status": "accepted-risk", "acceptedReason": "x"},
       "accepted without reason": {"status": "accepted-risk", "acceptedBy": "Jane Doe", "acceptedReason": " "},
       "false positive without reason": {"status": "false-positive"}}
GOOD = {"open": {"status": "open"}, "no status": {},
        "accepted": {"status": "accepted-risk", "acceptedBy": "Jane Doe", "acceptedReason": "internal tool"},
        "false positive": {"status": "false-positive", "verification": "input is a constant"}}


class StatusValidation(unittest.TestCase):
    def assemble(self, extra):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "findings"))
            with open(os.path.join(d, "findings", "_meta.json"), "w") as f:
                json.dump({"project": {"name": "Demo"}, "scope": {"paths": ["src"]}}, f)
            with open(os.path.join(d, "findings", "C-1.json"), "w") as f:
                json.dump({**BASE, "id": "C-1", **extra}, f)
            return run("assemble_findings.py", d)

    def check(self, extra):
        with tempfile.TemporaryDirectory() as d:
            doc = {"project": {"name": "Demo", "language": "en"}, "tools": [],
                   "scope": {"paths": ["src"], "commit": "abc", "date": "2026-12-31"},
                   "findings": [{**BASE, "id": "SEC-001", **extra}]}
            with open(os.path.join(d, "findings.json"), "w") as f:
                json.dump(doc, f)
            r = run("check_report.py", d, "--no-gitleaks")
            return [x for x in r.stdout.splitlines() if x.startswith("ERROR [status]")]

    def test_assembly_rejects_bad_statuses(self):
        for name, extra in BAD.items():
            with self.subTest(name):
                r = self.assemble(extra)
                self.assertNotEqual(r.returncode, 0, name)

    def test_assembly_accepts_good_statuses(self):
        for name, extra in GOOD.items():
            with self.subTest(name):
                r = self.assemble(extra)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_check_flags_bad_statuses(self):
        for name, extra in BAD.items():
            if name.startswith("fixed"):
                extra = {"status": "fixed"}  # in findings.json a fix needs its verification or commit
            with self.subTest(name):
                self.assertTrue(self.check(extra), name)

    def test_check_accepts_good_statuses(self):
        for name, extra in {**GOOD, "fixed": {"status": "fixed", "verification": "PoC now fails"}}.items():
            with self.subTest(name):
                self.assertEqual(self.check(extra), [], name)


if __name__ == "__main__":
    unittest.main()
