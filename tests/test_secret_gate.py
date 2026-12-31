"""check_report's secret check must not pass silently when gitleaks did not run (SEC-004 regression)."""
import json
import os
import shutil
import sys
import tempfile
import unittest

from helpers import run
from redact import find_secrets


def path_without_gitleaks(tmp):
    """A PATH holding python3 only, so gitleaks cannot be found."""
    os.symlink(sys.executable, os.path.join(tmp, "python3"))
    return tmp


class SecretGate(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = os.path.join(t.name, "audit")
        os.makedirs(self.d)
        self.bin = os.path.join(t.name, "bin")
        os.makedirs(self.bin)
        doc = {"project": {"name": "Demo", "language": "en"}, "scope": {"paths": ["src"], "commit": "abc", "date": "2026-12-31"},
               "tools": [], "findings": [{"id": "SEC-001", "title": "t", "severity": "P3", "status": "open",
                                          "location": ["src/a.py:1"], "description": "d", "impact": "i", "recommendation": "r"}]}
        with open(os.path.join(self.d, "findings.json"), "w") as f:
            json.dump(doc, f)

    def check(self, *flags):
        env = dict(os.environ, PATH=path_without_gitleaks(self.bin))
        return run("check_report.py", self.d, *flags, env=env)

    def test_missing_gitleaks_is_an_error(self):
        r = self.check()
        self.assertIn("ERROR [secret] gitleaks: did not run", r.stdout)
        self.assertNotEqual(r.returncode, 0)

    def test_no_gitleaks_flag_is_explicit(self):
        r = self.check("--no-gitleaks")
        self.assertNotIn("gitleaks: did not run", r.stdout)
        self.assertIn("--no-gitleaks", r.stderr)

    @unittest.skipUnless(shutil.which("gitleaks"), "gitleaks not installed")
    def test_present_gitleaks_adds_no_error(self):
        r = run("check_report.py", self.d)
        self.assertNotIn("gitleaks: did not run", r.stdout)

    def test_builtin_patterns_cover_formats_gitleaks_used_to_catch_alone(self):
        samples = ["https://hooks.slack.com/services/" + "T0123ABCD/B0123ABCD/" + "aB3dE5gH7jK9mN1pQ3sTuV5x",
                   "SK" + "0123456789abcdef" * 2, "AGE-SECRET-KEY-1" + "QPZRY9X8GF2TVDW0S3JN54KHCE6MUA7L" + "QPZRY9X8GF2TVDW0S3JN54KHCE",
                   "shpat_" + "0123456789abcdef" * 2]
        for s in samples:
            self.assertTrue(find_secrets(f"value: {s}"), s[:20])


if __name__ == "__main__":
    unittest.main()
