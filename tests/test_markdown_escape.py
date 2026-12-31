"""Report and ticket Markdown must not let text copied from an audited repository become HTML or links (SEC-012)."""
import json
import os
import re
import tempfile
import unittest

from helpers import run
from render_report import md_inline

PAYLOADS = ["see `<img src=x onerror=alert(1)>`` here", "``<img src=x onerror=alert(1)>`",
            "![p][t]\n\n[t]: https://evil.example/p.png", "[x][1]\n\n[1]: javascript:alert(1)",
            "[a](javascript:alert(1))", "<script>alert(1)</script>", "a`b`c` <b>d</b>"]

try:
    from markdown_it import MarkdownIt
except ImportError:  # CI has no Markdown renderer; the structural checks below still run
    MarkdownIt = None


def unsafe(html):
    return any(x in html for x in ("<img", "<script", "<b>", "javascript:alert(1)\"", "href=\"javascript", "src=\"https://evil"))


class MarkdownEscape(unittest.TestCase):
    def test_stray_backticks_and_brackets_are_escaped(self):
        out = md_inline("see `<img src=x>`` here")
        self.assertIn("`<img src=x>`\\`", out)
        self.assertNotIn("[t]:", md_inline("[t]: https://x"))
        self.assertIn("\\[a\\]", md_inline("[a](javascript:x)"))

    def test_legitimate_markup_kept(self):
        self.assertEqual(md_inline("call `f(x)` with **care**; STRIPE_SECRET_KEY"), "call `f(x)` with **care**; STRIPE_SECRET_KEY")

    @unittest.skipUnless(MarkdownIt, "markdown-it-py not installed")
    def test_commonmark_renders_no_html_or_links(self):
        md = MarkdownIt("commonmark")
        for p in PAYLOADS:
            with self.subTest(p):
                self.assertFalse(unsafe(md.render(md_inline(p))), md.render(md_inline(p)))

    def test_tickets_escape_titles_locations_and_facts(self):
        with tempfile.TemporaryDirectory() as d:
            f = {"id": "SEC-001", "title": PAYLOADS[0], "severity": "P1", "status": "open", "confidence": "needs-verification",
                 "location": ["src/a`<img src=x>`.py:1"], "description": "d", "impact": "i", "recommendation": "r"}
            with open(os.path.join(d, "findings.json"), "w") as fh:
                json.dump({"project": {"name": "[x][1]"}, "findings": [f]}, fh)
            with open(os.path.join(d, "report-text.json"), "w") as fh:
                json.dump({"verify": {"SEC-001": PAYLOADS[3]}}, fh)
            r = run("export_tickets.py", d)
            self.assertEqual(r.returncode, 0, r.stderr)
            with open(os.path.join(d, "tickets.md")) as fh:
                text = fh.read()
            prose = re.sub(r"(?<!\\)`[^`\n]+`", "", text)  # code spans show their content as literal text
            self.assertNotIn("<img", prose)
            self.assertNotIn("[1]: javascript", text)
            if MarkdownIt:
                self.assertFalse(unsafe(MarkdownIt("commonmark").enable("table").render(text)))


if __name__ == "__main__":
    unittest.main()
