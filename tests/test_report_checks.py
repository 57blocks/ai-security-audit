import json
import os
import tempfile
import unittest

from helpers import GITHUB, RAND, run


class Suppressions(unittest.TestCase):
    def test_ci_directories_and_masking(self):
        dirs = (".circleci", ".buildkite", ".azure-pipelines", ".azuredevops", ".github/workflows", ".gitlab")
        with tempfile.TemporaryDirectory() as d:
            for x in (*dirs, ".idea"):
                os.makedirs(os.path.join(d, x))
                with open(os.path.join(d, x, "c.yml"), "w") as f:
                    f.write(f"k: {GITHUB} # gitleaks:allow\n")
            with open(os.path.join(d, ".env"), "w") as f:
                f.write("PIN=4821 # gitleaks:allow\n")
            more = {"Dockerfile.prod": "ENV K Summer2024x # gitleaks:allow\n", "a.tfvars": "k = 1 # nosemgrep\n", "x.csproj": "<a/> <!-- gitleaks:allow -->\n",
                    "bin/run": 'k = "Summer2024x" # gitleaks:allow\n', ".husky/pre": "K=Summer2024x # gitleaks:allow\n", "n.py": "x = 1  # noqa\n",
                    "e.js": "/* eslint-disable */\n", "nx.js": '// gitleaks:allow\nconst z = ["Summer2024x"]\n', "b.py": 'PIN = "Summer2024x"  # nosec B105\n', "min.js": "var a1=" + "a1b2" * 20000 + "; // nosemgrep\n", "ok.js": "/* eslint-disable no-console */\n"}
            for n, t in more.items():
                os.makedirs(os.path.dirname(os.path.join(d, n)), exist_ok=True)
                with open(os.path.join(d, n), "w") as f:
                    f.write(t)
            with open(os.path.join(d, "u.cs"), "wb") as f:
                f.write("x // NOSONAR\n".encode("utf-16"))
            with open(os.path.join(d, "pyproject.toml"), "w") as f:
                f.write('[tool.bandit]\nskips = ["B105"]\n')
            os.symlink("nowhere", os.path.join(d, "dangling.js"))
            r = run("suppressions.py", d, "--out", os.path.join(d, "o.json"))
            self.assertEqual(r.returncode, 0, r.stderr)
            with open(os.path.join(d, "o.json")) as f:
                raw = f.read()
        self.assertEqual({x["file"] for x in json.loads(raw)["inline"]}, {f"{x}/c.yml:1" for x in dirs} | {".env:1", "u.cs:1"} | {f"{n}:1" for n in more if n != "ok.js"})
        self.assertEqual([c["file"] for c in json.loads(raw)["configs"]], ["pyproject.toml"])
        for s in (GITHUB, "4821", "Summer2024x"):
            self.assertNotIn(s, raw + r.stdout)


class CheckReport(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = t.name
        os.makedirs(os.path.join(self.d, "coverage", "returns"))
        self.doc = {"findings": [{"id": "SEC-001", "title": "One", "severity": "P2"}, {"id": "SEC-002", "title": "Two", "severity": "P2"}],
                    "coverage": {"candidates": {}}, "tools": []}

    def write(self, name, x):
        with open(os.path.join(self.d, name), "w") as f:
            f.write(x if isinstance(x, str) else json.dumps(x))

    def errors(self, kind):
        self.write("findings.json", self.doc)
        r = run("check_report.py", self.d)
        self.assertNotIn("Traceback", r.stderr)
        self.out = r.stdout + r.stderr
        return [x for x in r.stdout.splitlines() if x.startswith(f"ERROR [{kind}]")]

    def test_downgrade_needs_a_severity_tag(self):
        # W3-18 is a P1 item: a P2 or P3 needs the severity.md rule that lowers it
        self.doc["findings"][0].update(category="W3-18", severity="P2", severityRationale="only a small amount")
        self.assertEqual(len(self.errors("severity")), 1)
        self.doc["findings"][0]["severityRationale"] = "[SEV-high-vs-medium] only fees are misallocated"
        self.assertEqual(self.errors("severity"), [])
        self.doc["findings"][0]["severityRationale"] = "[SEV-made-up] whatever"
        self.assertTrue(any("unknown downgrade tag" in e for e in self.errors("severity")))

    def test_no_exploit_today_lowers_one_level_only(self):
        self.doc["findings"][0].update(category="W3-18", severity="P3", severityRationale="[SEV-no-exploit-today] the SDK never passes it")
        errs = self.errors("severity")
        self.assertTrue(any("alone" in e for e in errs), errs)
        self.assertTrue(any("[SEV-no-impact]" in e for e in errs), errs)
        self.doc["findings"][0]["severityRationale"] = "[SEV-no-exploit-today] [SEV-no-impact] no fund impact: display value only"
        self.assertEqual(self.errors("severity"), [])

    def test_default_level_and_unknown_items_are_not_checked(self):
        self.doc["findings"][0].update(category="W3-18", severity="P1")
        self.doc["findings"][1].update(category="NEW", severity="P3")
        self.assertEqual(self.errors("severity"), [])

    def test_dismissal_needs_a_category(self):
        self.doc["dismissed"] = [{"summary": "s", "reason": "guarded at a.ts:3"}]
        self.assertEqual(len(self.errors("dismissal")), 1)
        self.doc["dismissed"][0]["category"] = "already-protected"
        self.assertEqual(self.errors("dismissal"), [])

    def test_malformed_dismissals_are_reported_not_skipped(self):
        self.doc["dismissed"] = 1
        self.assertEqual(len(self.errors("dismissal")), 1)
        self.doc["dismissed"] = {"claim": "c", "reason": "r", "category": "by-design"}
        self.assertEqual(len(self.errors("dismissal")), 1)
        self.doc["dismissed"] = ["guarded at a.ts:3", {"claim": "c", "reason": "r", "category": "by-design"}]
        self.assertEqual(len(self.errors("dismissal")), 1)

    def ledger(self, *rows):
        self.write("ledger.md", "| C id | Outcome | Sources | Candidate |\n|---|---|---|---|\n"
                   + "".join(f"| C-{i} | {o} | {s} | a || b |\n" for i, (o, s) in enumerate(rows, 1)))
        return self.errors("ledger")

    def test_ledger(self):
        self.write("coverage/returns/x.json", {"agent": "S1-x", "items": {"A": "candidate"}, "candidates": {"1": "a", "12": "b"}})
        self.assertIn("missing", self.errors("ledger")[0])
        self.assertEqual(self.ledger(("SEC-001", "S1-x#1"), ("dismissed: same root cause as C-99", "`S1-x#12`")), [])
        self.assertIn("S1-x#1)", self.ledger(("SEC-001", "S1-x#12"))[0])
        for o in ("**SEC-001**", "merged into SEC-001", "filed as SEC-001", "non-security"):
            self.assertEqual(self.ledger((o, "S1-x#1, S1-x#12")), [], o)
        for o in ("not dismissed yet; needs verification", "needs verification, maybe SEC-001", "", "SEC-999"):
            self.assertEqual(len(self.ledger((o, "S1-x#1 S1-x#12"))), 1, o)

    def test_undecided_outcomes(self):
        self.write("coverage/returns/x.json", {"agent": "S1 x", "candidates": {"1": "a"}})
        for o in ("dismissed? not decided yet", "dismissed", "dismissed: TBD", "dismissed or SEC-001, pending", "Dismissed-pending", "~~dismissed~~ reopened, pending",
                  "SEC-001? needs verification", "SEC-001 (not verified, pending)", "non-security? check"):
            self.assertEqual(len(self.ledger((o, "S1 x#1"))), 1, o)
        for o in ("dismissed: the route is admin only, is it? yes (a.ts:3)", "Dismissed - guarded by a.ts:12", "SEC-001, SEC-002"):
            self.assertEqual(self.ledger((o, "S1 x#1")), [], o)
        self.assertEqual(len(self.ledger(("SEC-001", "not S1 x#1"))), 1)

    def test_outcomes_in_other_words(self):
        self.write("coverage/returns/x.json", {"agent": "S1-x", "candidates": {"1": "a", "2": "b"}})
        for o in ("dismissed: 误报", "dismissed：非安全问题", "SEC-001 (pending withdrawal queue)", "merged into SEC-001: same unverified-signature root cause",
                  "dismissed: pending rewards are settled on claim", "dismissed: `a ? b : c` is safe"):
            for src in ("S1-x#1、S1-x#2", "S1-x#1/S1-x#2", "S1-x#1<br>S1-x#2", "(S1-x#1), (S1-x#2)"):
                self.assertEqual(self.ledger((o, src)), [], (o, src))
        for o in ("SEC-001, to be confirmed", "SEC-001 TBC", "SEC-001 or dismissed", "dismissed: will decide later", "dismissed for now, revisit after the PoC", "dismissed: awaiting client answer"):
            self.assertEqual(len(self.ledger((o, "S1-x#1, S1-x#2"))), 1, o)

    def test_nothing_secret_is_printed(self):
        for t in ("DB_PASSWORD=Summer2024x see SEC-002", "password: Summer2024x, SEC-002", "--password Summer2024x SEC-002", 'password = (a) "Summer2024x" (b) SEC-002'):
            self.doc["findings"][0]["impact"] = t
            self.write("report-client.md", "## 2 Scope\n" + t + "\n")
            self.errors("x")
            self.assertNotIn("Summer2024x", self.out, t)

    def test_missing_required_parts_are_errors(self):
        good = {"project": {}, "scope": {}, "tools": [], "findings": []}
        self.doc = good
        self.assertEqual(self.errors("format"), [])
        self.doc = None
        self.assertTrue(self.errors("format"))
        for k in good:
            for bad in ({**good, k: None}, {x: v for x, v in good.items() if x != k}):
                self.doc = bad
                self.assertEqual(len(self.errors("format")), 1, bad)
        self.doc = good
        self.write("report-text.json", "null")
        self.assertEqual(len(self.errors("format")), 1)

    def test_table_forms(self):
        self.write("coverage/returns/x.json", {"agent": "a", "candidates": {"1": "x"}})
        self.write("ledger.md", "Candidate | **Outcome** | Sources\n---|---|---\na \\| b | SEC-001 | a#1\n")
        self.assertEqual(self.errors("ledger"), [])

    def test_same_agent_name_twice(self):
        for f in ("x", "y"):
            self.write(f"coverage/returns/{f}.json", {"agent": "S1-x", "candidates": {"1": f}})
        self.assertIn("repeats S1-x#1", self.ledger(("SEC-001", "S1-x#1"))[0])

    def test_verdict_objects(self):
        self.write("coverage/returns/x.json", {"agent": "S1-x", "items": {"A": {"status": "candidate"}}, "candidates": {}})
        self.assertIn("no usable", self.errors("ledger")[0])

    def test_malformed_files_are_errors_not_tracebacks(self):
        self.write("report-client.md", "## 2 Scope\n")
        good = self.doc
        for bad in ([], None, {"findings": None}, {"findings": {}}, {"findings": ["x"]}, {"findings": [{"title": "t"}]},
                    {"findings": [{"id": "SEC-001", "title": None}, {"id": "SEC-002", "title": "t", "impact": "SEC-001"}]}, {**good, "tools": {"a": 1}}, {**good, "tools": ["a"]},
                    {**good, "tools": [{"name": "x", "status": "ran", "rawResults": 1, "truePositives": "1", "dismissedResults": 0}]}, {**good, "coverage": [], "scope": "x"}, {**good, "project": {"domains": [None]}},
                    {**good, "project": {"domains": 1}, "scope": {"paths": 1, "excluded": 2}}, {**good, "findings": [{"id": "SEC-001", "title": "t", "location": [{"file": "a.ts"}]}]}):
            self.doc = bad
            self.errors("x")
        self.doc = {"findings": [{"id": "SEC-001", "title": "t", "location": "src/a.ts:12"}], "scope": {"paths": ["src"]}}
        self.assertEqual(self.errors("scope"), [])
        self.doc = good
        for bad in ([], None, {"client": []}, {"client": {"findings": []}}, {"client": {"share": [["x"]]}}, {"client": {"share": {}}}, {"internal": {"appendices": {}}},
                    {"internal": {"appendices": ["x"]}}, {"internal": {"appendices": [{"kind": ["x"]}]}}):
            self.write("report-text.json", bad)
            self.errors("x")
        self.write("coverage/returns/x.json", [1])
        self.assertIn("not an object", self.errors("ledger")[0])
        for name in ("coverage/returns/x.json", "ledger.md", "report-client.md", "report-text.json"):
            with open(os.path.join(self.d, name), "wb") as f:
                f.write(b'{"a": "\xff\xfe\x80"}')
            self.errors("x")
        os.makedirs(os.path.join(self.d, "findings"))
        self.write("findings/_mapping.json", "3")
        self.errors("x")

    def test_return_without_candidates(self):
        self.write("coverage/returns/x.json", {"agent": "S1-x", "items": {"A": "candidate"}})
        self.assertIn("no usable candidates list", self.errors("ledger")[0])

    def test_older_audits_are_not_checked_for_the_ledger(self):
        self.write("coverage/returns/x.json", {"agent": "S1-x"})
        self.doc["coverage"] = {}
        self.assertEqual(self.errors("ledger"), [])

    def test_secrets_are_found_and_never_printed(self):
        self.doc["findings"][0]["impact"] = f'DB password = "{RAND}" see SEC-002.'
        self.doc["findings"][1]["impact"] = f'password="{RAND} and a tail that pushes the name out of the window SEC-001"'
        self.assertIn("findings[SEC-001].impact", self.errors("secret")[0])
        self.assertNotIn(RAND, self.out)

    def test_secret_in_unshared_client_wording(self):
        self.write("report-text.json", {"client": {"findings": {"SEC-001": {"description": f'password = "{RAND}"'}}}})
        self.assertIn("report-text.json", self.errors("secret")[0])
        self.assertNotIn(RAND, self.out)


if __name__ == "__main__":
    unittest.main()
