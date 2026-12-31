"""Secret redaction must stay fast on hostile lines from an audited repository (SEC-005 regression)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

from helpers import SCRIPTS

HOSTILE = {
    "unclosed single-quoted literal of escaped double quotes": "password = '" + '\\"' * 64,
    "closed double-quoted literal of escaped double quotes": 'password = "' + '\\"' * 4000 + '"',
    "64k escaped quotes on one line": 'password = "' + '\\"' * 64000 + '"',
    "backtick literal of escaped quotes": "secret = `" + "\\'" * 64,
    "escaped-quote delimiter": 'apiKey = \\"' + "\\'" * 64,
    "secret XML element followed by spaces and no closing tag": "<password>" + " " * 3990 + "x",
    "CDATA opened and followed by spaces": "<password><![CDATA[" + " " * 3990 + "x",
    "many such XML blocks": ("<password>" + " " * 3990 + "x\n") * 50,
}
LIMIT = 10  # seconds; each case takes milliseconds now and hours before the fix


def run_py(code, stdin=""):
    return subprocess.run([sys.executable, "-c", code], input=stdin, capture_output=True, text=True, timeout=LIMIT,
                          cwd=SCRIPTS)


class RegexTime(unittest.TestCase):
    def test_redact_and_find_secrets(self):
        for name, line in HOSTILE.items():
            with self.subTest(name):
                r = run_py("import sys; from redact import redact, find_secrets; t = sys.stdin.read(); "
                           "redact(t, 'a.py'); find_secrets(t); print('ok')", line)
                self.assertEqual(r.stdout.strip(), "ok", r.stderr)

    def test_redact_cli_and_suppressions(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "a.py")
            with open(src, "w") as f:
                f.write("\n".join(line + "  # nosec" for line in HOSTILE.values()) + "\n")
            for args in ([os.path.join(SCRIPTS, "redact.py"), src],
                         [os.path.join(SCRIPTS, "suppressions.py"), d, "--out", os.path.join(d, "out", "raw", "s.json")]):
                r = subprocess.run([sys.executable, *args], capture_output=True, text=True, timeout=LIMIT)
                self.assertNotIn("Traceback", r.stderr)

    def test_suppression_markers_on_long_lines(self):
        lines = ["eslint-disable x " * 4000, "tools:ignore x " * 4000, "#noqa: x " * 4000, "swiftlint:disable x " * 4000]
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "min.js"), "w") as f:
                f.write("\n".join(lines) + "\n// eslint-disable-next-line no-eval\n")
            out = os.path.join(d, "out", "raw", "s.json")
            r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "suppressions.py"), d, "--out", out],
                               capture_output=True, text=True, timeout=LIMIT)
            self.assertNotIn("Traceback", r.stderr)
            with open(out) as f:
                self.assertTrue(any(x["tool"] == "eslint (security rule)" and "no-eval" in x["text"]
                                    for x in json.load(f)["inline"]))

    def test_values_still_masked(self):
        r = run_py("from redact import redact; "
                   "print(redact('password = \"abc\\\\\"def\"', 'a.py')); print(redact('pwd = \"C:\\\\\\\\dir\\\\\\\\\"', 'a.py'))")
        self.assertNotIn("abc", r.stdout)
        self.assertNotIn("def", r.stdout)
        self.assertNotIn("dir", r.stdout)

    def test_xml_values_still_masked(self):
        r = run_py("from redact import redact; "
                   "print(redact('<password>  hunter2xyz  </password><secret><![CDATA[s3cr]et9]]></secret>', 'a.xml'))")
        self.assertNotIn("hunter2xyz", r.stdout)
        self.assertNotIn("s3cr", r.stdout)
        self.assertIn("</password>", r.stdout)
        r = run_py("from redact import redact; print(redact('<dbPassword><![CDATA[ Xk9pLm2qRt7v ]]></dbPassword>', 'settings.xml'))")
        self.assertNotIn("Xk9pLm2qRt7v", r.stdout)


if __name__ == "__main__":
    unittest.main()
