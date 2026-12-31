"""Outputs under security-audit/ must not follow symlinks the audited repository committed (SEC-001 regression)."""
import json
import os
import tempfile
import unittest

from helpers import run

FINDING = {"id": "SEC-001", "title": "Example", "severity": "P2", "category": "WEB-02", "status": "open",
           "confidence": "likely", "location": ["src/a.py:1"], "description": "d", "impact": "i", "recommendation": "r"}


class OutputSymlinks(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.base = t.name
        self.victim = os.path.join(self.base, "victim.txt")
        with open(self.victim, "w") as f:
            f.write("ORIGINAL\n")
        self.elsewhere = os.path.join(self.base, "elsewhere")
        os.makedirs(self.elsewhere)
        self.repo = os.path.join(self.base, "repo")
        self.audit = os.path.join(self.repo, "security-audit")
        os.makedirs(self.audit)

    def write_audit(self, audit=None):
        audit = audit or self.audit
        doc = {"project": {"name": "Demo", "language": "en"}, "lastIssuedId": 1,
               "scope": {"paths": ["src"], "commit": "abc", "date": "2026-12-31"}, "tools": [], "findings": [FINDING]}
        for name, x in (("findings.json", doc), ("report-text.json",
                        {"summary": "s", "systemOverview": "o", "findings": {"SEC-001": {"category": "Access control"}}})):
            with open(os.path.join(audit, name), "w") as f:
                json.dump(x, f)

    def victim_intact(self):
        with open(self.victim) as f:
            return f.read() == "ORIGINAL\n"

    def test_render_refuses_a_symlinked_report_file(self):
        self.write_audit()
        for name in ("report.md", "report.html"):
            os.symlink(self.victim, os.path.join(self.audit, name))
            r = run("render_report.py", self.audit)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("symlink", r.stderr)
            self.assertIn("symlink", r.stderr)
            self.assertTrue(self.victim_intact())
            self.assertFalse(os.path.exists(os.path.join(self.audit, "report.md")) and name == "report.html"
                             and not os.path.islink(os.path.join(self.audit, "report.md")),
                             "nothing is written when any output is refused")
            os.remove(os.path.join(self.audit, name))

    def test_render_refuses_a_symlinked_trail_directory(self):
        self.write_audit()
        os.symlink(self.elsewhere, os.path.join(self.audit, "audit-trail"))
        r = run("render_report.py", self.audit)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("symlink", r.stderr)
        self.assertEqual(os.listdir(self.elsewhere), [])

    def test_render_refuses_a_symlinked_audit_directory(self):
        os.rmdir(self.audit)
        os.symlink(self.elsewhere, self.audit)
        self.write_audit(self.elsewhere)
        r = run("render_report.py", self.audit)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("symlink", r.stderr)
        self.assertNotIn("report.md", os.listdir(self.elsewhere))

    def test_tickets_refuse_symlinks(self):
        self.write_audit()
        for name in ("tickets.csv", "tickets.md"):
            os.symlink(self.victim, os.path.join(self.audit, name))
            r = run("export_tickets.py", self.audit)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("symlink", r.stderr)
            self.assertTrue(self.victim_intact())
            os.remove(os.path.join(self.audit, name))

    def test_assemble_refuses_a_symlinked_findings_json(self):
        os.makedirs(os.path.join(self.audit, "findings"))
        with open(os.path.join(self.audit, "findings", "_meta.json"), "w") as f:
            json.dump({"project": {"name": "Demo"}, "scope": {"paths": ["src"]}}, f)
        os.symlink(self.victim, os.path.join(self.audit, "findings.json"))
        r = run("assemble_findings.py", self.audit)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("symlink", r.stderr)
        self.assertTrue(self.victim_intact())

    def test_scanner_outputs_refuse_a_symlinked_raw_directory(self):
        os.symlink(self.elsewhere, os.path.join(self.audit, "raw"))
        os.makedirs(os.path.join(self.repo, "src"))
        for script, out in (("suppressions.py", "suppressions.json"), ("deps_manifest.py", "deps-manifest.json")):
            args = [self.repo, "--out", os.path.join(self.audit, "raw", out)] + (["--offline"] if script == "deps_manifest.py" else [])
            r = run(script, *args, cwd=self.repo)
            self.assertNotEqual(r.returncode, 0, script + r.stdout + r.stderr)
            self.assertIn("symlink", r.stderr)
        self.assertEqual(os.listdir(self.elsewhere), [])

    def test_coverage_refuses_a_symlinked_output(self):
        os.makedirs(os.path.join(self.repo, "src"))
        with open(os.path.join(self.repo, "src", "a.py"), "w") as f:
            f.write("x = 1\n")
        os.symlink(self.elsewhere, os.path.join(self.audit, "coverage"))
        r = run("coverage.py", "inventory", self.repo, "--out", os.path.join(self.audit, "coverage"), cwd=self.repo)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("symlink", r.stderr)
        self.assertEqual(os.listdir(self.elsewhere), [])

    def test_inventory_refuses_any_link_in_the_audit_directory(self):
        os.makedirs(os.path.join(self.repo, "src"))
        with open(os.path.join(self.repo, "src", "a.py"), "w") as f:
            f.write("x = 1\n")
        os.symlink(self.victim, os.path.join(self.audit, "report-text.json"))  # a file only the agent writes
        r = run("coverage.py", "inventory", self.repo, "--out", os.path.join(self.audit, "coverage"), cwd=self.repo)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("symlink", r.stderr)
        self.assertTrue(self.victim_intact())

    def test_regular_outputs_still_written(self):
        self.write_audit()
        r = run("render_report.py", self.audit)
        self.assertEqual(r.returncode, 0, r.stderr)
        r = run("export_tickets.py", self.audit)
        self.assertEqual(r.returncode, 0, r.stderr)
        for name in ("report.md", "report.html", os.path.join("audit-trail", "appendices.md"), "tickets.csv", "tickets.md"):
            self.assertTrue(os.path.isfile(os.path.join(self.audit, name)), name)


if __name__ == "__main__":
    unittest.main()
