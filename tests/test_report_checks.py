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
        # the error for gitleaks being absent (CI) is tested on its own, in SecretGate
        return [x for x in r.stdout.splitlines() if x.startswith(f"ERROR [{kind}]") and "] gitleaks:" not in x]

    def test_downgrade_needs_a_severity_tag(self):
        # W3-18 is a P1 item: a P2 or P3 needs the severity.md rule that lowers it
        self.doc["findings"][0].update(category="W3-18", severity="P2", severityRationale="only a small amount")
        self.assertEqual(len(self.errors("severity")), 1)
        self.doc["findings"][0]["severityRationale"] = "[SEV-high-vs-medium] only fees are misallocated"
        self.assertEqual(self.errors("severity"), [])
        self.doc["findings"][0]["severityRationale"] = "[SEV-deploy-race] the team's own initialize fails visibly"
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
            self.write("report.md", "## 2 Scope\n" + t + "\n")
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
        self.write("report.md", "## 2 Scope\n")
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
                    {"internal": {"appendices": ["x"]}}, {"internal": {"appendices": [{"kind": ["x"]}]}}, {"trail": []}, {"findings": []},
                    {"trail": {"appendices": {}}}, {"trail": {"appendices": [None]}}, {"findings": {"SEC-001": "x"}}):
            self.write("report-text.json", bad)
            self.errors("x")
        self.write("coverage/returns/x.json", [1])
        self.assertIn("not an object", self.errors("ledger")[0])
        for name in ("coverage/returns/x.json", "ledger.md", "report.md", "report-text.json"):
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


LONG = ("The vault credits the deposit before the transfer settles, so a failed transfer leaves the credit in place. "
        "Anyone can repeat it until the vault is empty. The check in `deposit` reads the balance after the credit. "
        "It also skips the fee. ") * 3


def audit(findings, words=None, **extra):
    doc = {"project": {"name": "Demo", "language": "en"}, "scope": {"paths": ["src"], "commit": "abc", "date": "2026-12-28"},
           "tools": [], "findings": findings, **extra}
    return doc, {"summary": "One vault was assessed.", "systemOverview": "A vault.", "findings": words or {}}


class RenderReport(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = t.name

    def render(self, doc, text, old=()):
        for name, x in (("findings.json", doc), ("report-text.json", text)):
            with open(os.path.join(self.d, name), "w") as f:
                json.dump(x, f)
        for name in old:
            open(os.path.join(self.d, name), "w").close()
        r = run("render_report.py", self.d)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(os.path.join(self.d, "report.md")) as f:
            md = f.read()
        with open(os.path.join(self.d, "audit-trail", "appendices.md")) as f:
            trail = f.read()
        return md, trail

    def section(self, md, head):
        part = md.split(f"## {head}", 1)[1]
        return part.split("\n## ", 1)[0]

    def test_one_report_sized_by_level(self):
        doc, text = audit([
            {"id": "SEC-001", "title": "Deposit credited twice", "severity": "P1", "category": "W3-18", "location": ["src/v.rs:10"],
             "description": LONG, "impact": "Funds lost.", "exploit": "Deposit, fail, repeat.", "recommendation": "Settle first.",
             "fixDiff": "- a\n+ b", "poc": "tests/poc.rs passes", "pocKind": "unit-test", "confidence": "confirmed",
             "severityRationale": "default"},
            {"id": "SEC-002", "title": "Fee skipped", "severity": "P2", "category": "W3-40", "location": ["src/v.rs:30", "src/w.rs:4"],
             "description": LONG, "recommendation": "Charge the fee. Also log it. And add a test for every path through the fee code."},
            {"id": "SEC-003", "title": "No event", "severity": "P3", "location": ["src/v.rs:50"], "recommendation": "Emit an event."},
            {"id": "SEC-004", "title": "Not real", "severity": "P2", "status": "false-positive"},
        ], {"SEC-001": {"category": "Accounting"}, "SEC-002": {"category": "Fees", "brief": "Deposits skip the fee."},
            "SEC-004": {"category": "Fees"}})
        doc["dismissed"] = [{"summary": "Reentrancy in withdraw", "reason": "guarded", "category": "already-protected"}]
        md, trail = self.render(doc, text, old=("report-client.md", "report-internal.html"))
        # older reports stay as they were (a summary client report may limit what a client sees) and are named
        self.assertTrue(os.path.exists(os.path.join(self.d, "report-client.md")))
        self.assertIn("left in place", run("render_report.py", self.d).stdout)
        self.assertTrue(os.path.exists(os.path.join(self.d, "report.html")))
        high = self.section(md, "4. ")
        for x in ("SEC-001", "Funds lost.", "Deposit, fail, repeat.", "tests/poc.rs passes", "+ b", LONG.strip()[:200]):
            self.assertIn(x, high)
        medium = self.section(md, "5. ")
        self.assertIn("Deposits skip the fee.", medium)
        self.assertNotIn("credits the deposit", medium)
        self.assertIn("`src/v.rs:30` · Fees · Open", medium)
        self.assertIn("Charge the fee. Also log it.", medium)
        self.assertIn("| SEC-003 | No event | `src/v.rs:50` | Emit an event. | Open |", self.section(md, "6. "))
        self.assertNotIn("SEC-004", md)
        self.assertNotIn("W3-18", md)
        self.assertNotIn("Reentrancy in withdraw", md)
        for x in ("Reentrancy in withdraw", "W3-18", "SEC-004", "Finding records"):
            self.assertIn(x, trail)
        r = run("check_report.py", self.d)
        self.assertEqual([x for x in r.stdout.splitlines() if x.startswith(("ERROR [ids]", "ERROR [internal]"))], [], r.stdout)

    def test_critical_and_high_keep_their_detail(self):
        f = {"id": "SEC-001", "title": "Deposit credited twice", "severity": "P1", "description": LONG, "impact": "Funds lost.",
             "severityRationale": "[SEV-high-vs-medium] Needs a failed transfer, which any user can cause."}
        doc, text = audit([f], {"SEC-001": {"category": "Accounting"}})
        md, _ = self.render(doc, text)
        high = self.section(md, "4. ")
        self.assertIn(LONG.strip()[-60:], high)
        self.assertIn("#### Why this severity\n\nNeeds a failed transfer", high)
        self.assertNotIn("SEV-", md)
        text["findings"]["SEC-001"]["description"] = "The vault credits deposits early."
        md, _ = self.render(doc, text)
        r = run("check_report.py", self.d)
        self.assertIn("ERROR [detail] report-text.json findings.SEC-001.description", r.stdout)
        text["findings"]["SEC-001"]["description"] = LONG.replace("Anyone", "Any user")
        self.render(doc, text)
        self.assertNotIn("ERROR [detail]", run("check_report.py", self.d).stdout)

    def test_critical_and_high_fields_are_laid_out(self):
        f = {"id": "SEC-001", "title": "T", "severity": "P0",
             "description": "(a) Rule broken: one launch per token. (b) The check reads only `wMap` (a.ts:5). (c) Every launch reaches it.",
             "exploit": "Preconditions: token A launched. 1) Send Launch with A's content. 2) Buy A's real token. Result: 776M taken for 9 TON.",
             "poc": "Test x.spec.ts. Success criterion: real tokens leave. Result: passed.",
             "recommendation": "Track every address:\n- in one set\n- checked at launch", "fixDiff": "+ set"}
        doc, text = audit([f], {"SEC-001": {"category": "Token identity"}})
        md, _ = self.render(doc, text)
        high = self.section(md, "4. ")
        self.assertIn("#### Description\n\n- **Rule broken:** one launch per token.\n- The check reads only `wMap` (a.ts:5).\n- Every launch reaches it.", high)
        self.assertIn("**Preconditions:** token A launched.\n\n1. Send Launch with A's content.\n2. Buy A's real token.\n\n**Result:** 776M taken for 9 TON.", high)
        self.assertIn("**Success criterion:** real tokens leave.", high)
        self.assertIn("Track every address:\n\n- in one set\n- checked at launch\n\n```diff\n+ set\n```", high)
        with open(os.path.join(self.d, "report.html")) as fh:
            page = fh.read()
        self.assertIn('<div class="field"><h4>Exploit scenario</h4><div class="body">', page)
        self.assertIn("<ol><li>Send Launch", page)
        self.assertNotIn("ERROR [internal]", run("check_report.py", self.d).stdout)
        f["description"] = "(a) Rule: one launch per token. (b) Three writers break it. First, reuse of a real content. Second, reuse of a content. (c) Done."
        self.render(doc, text)
        with open(os.path.join(self.d, "report.html")) as fh:
            self.assertIn("<li><p>Three writers break it.</p><ol><li>reuse of a real content.</li><li>reuse of a content.</li></ol></li>", fh.read())

    def test_prose_is_not_taken_for_lists_or_labels(self):
        f = {"id": "SEC-001", "title": "T", "severity": "P1",
             "description": "The admin sets the fee to 1. Then the user sets it to 2. Then call `swap`. Option (a) is cheap; option (b) is safer.",
             "impact": "See https://example.com/x for the spec. At 10:00 UTC the keeper runs.",
             "poc": "Run: forge test --mt testExploit\n[PASS] testExploit() (gas: 1234)\nLogs:\n  attacker balance after: 100",
             "exploit": "Preconditions: a pool exists.\nThe attacker deposits.\nThe attacker withdraws twice.",
             "fixDiff": "- uint out = f(a) * g(b);\n+ uint out = safe(f(a)) * g(b); // C-1"}
        doc, text = audit([f], {"SEC-001": {"category": "Fees"}})
        md, _ = self.render(doc, text)
        high = self.section(md, "4. ")
        self.assertIn("The admin sets the fee to 1. Then the user sets it to 2. Then call `swap`. Option (a) is cheap; option (b) is safer.", high)
        self.assertIn("See https://example.com/x for the spec. At 10:00 UTC the keeper runs.", high)
        self.assertIn("```\nRun: forge test --mt testExploit\n[PASS] testExploit() (gas: 1234)\nLogs:\n  attacker balance after: 100\n```", high)
        self.assertIn("**Preconditions:** a pool exists.  \nThe attacker deposits.  \nThe attacker withdraws twice.", high)
        out = run("check_report.py", self.d).stdout
        # only the prose sentence with "(a) … (b)" is flagged, not the fix diff's f(a) * g(b) or its C-1
        self.assertEqual(len([x for x in out.splitlines() if x.startswith("ERROR [internal]")]), 1, out)
        self.assertNotIn("temporary id C-1", out)

    def test_carried_over_findings_say_so_at_every_level(self):
        doc, text = audit([{"id": "SEC-001", "title": "M", "severity": "P2", "notRevalidated": True},
                           {"id": "SEC-002", "title": "L", "severity": "P3", "notRevalidated": True}], {"SEC-001": {"category": "Fees"}})
        md, trail = self.render(doc, text)
        self.assertIn("not re-checked", self.section(md, "5. "))
        self.assertIn("Open (carried over, not re-checked)", self.section(md, "6. "))
        self.assertEqual(trail.count("carried over, not re-checked"), 2)

    def test_dropped_tags_do_not_count_as_lost_detail(self):
        f = {"id": "SEC-001", "title": "T", "severity": "P1", "severityRationale": "[SEV-trust-model] [SEV-web-privileged-role] Admin only; WEB-12 applies."}
        doc, text = audit([f], {"SEC-001": {"category": "Access", "severityRationale": "Only an administrator can trigger it."}})
        self.render(doc, text)
        self.assertNotIn("ERROR [detail]", run("check_report.py", self.d).stdout)

    def test_older_client_language_is_kept(self):
        doc, _ = audit([])
        doc["project"]["language"] = "zh"
        md, trail = self.render(doc, {"client": {"language": "en", "summary": "S."}})
        self.assertIn("# Security Audit Report", md)
        self.assertIn("# 审计过程记录", trail)

    def test_mixed_lines_fences_and_inline_code(self):
        f = {"id": "SEC-001", "title": "T", "severity": "P1",
             "description": "Steps:\n- deposit\n  then wait one block\n- withdraw\nThe vault pays twice.",
             "poc": "```solidity\nfunction t() {\n\n  x();\n}\n```",
             "impact": "Set the header to `a  b` and the proxy  forwards it."}
        doc, text = audit([f], {"SEC-001": {"category": "Accounting"}})
        high = self.section(self.render(doc, text)[0], "4. ")
        self.assertIn("Steps:\n\n- deposit then wait one block\n- withdraw\n\nThe vault pays twice.", high)
        self.assertIn("```solidity\nfunction t() {\n\n  x();\n}\n```", high)
        self.assertIn("`a  b` and the proxy forwards it.", high)

    def test_open_finding_shows_the_last_fix_attempt_and_language_is_checked(self):
        doc, text = audit([{"id": "SEC-001", "title": "T", "severity": "P2", "verification": "Re-test still fails on `withdraw`."}],
                          {"SEC-001": {"category": "Fees"}})
        text["language"] = 'en"><script>'
        md, _ = self.render(doc, text)
        self.assertIn("Open. Last fix attempt: Re-test still fails", md)
        with open(os.path.join(self.d, "report.html")) as fh:
            self.assertIn('<html lang="en">', fh.read())

    def test_category_must_be_words(self):
        for bad in (None, 3, " ", "NEW", "WEB-12"):
            doc, text = audit([{"id": "SEC-001", "title": "T", "severity": "P2"}], {"SEC-001": {"category": bad}})
            for name, x in (("findings.json", doc), ("report-text.json", text)):
                with open(os.path.join(self.d, name), "w") as fh:
                    json.dump(x, fh)
            r = run("render_report.py", self.d)
            self.assertEqual(r.returncode, 1, bad)
            self.assertNotIn("Traceback", r.stderr)

    def test_a_mention_is_not_an_entry(self):
        doc, text = audit([{"id": "SEC-001", "title": "T", "severity": "P1", "description": "See SEC-002."},
                           {"id": "SEC-002", "title": "U", "severity": "P2"}], {"SEC-001": {"category": "A"}, "SEC-002": {"category": "B"}})
        self.render(doc, text)
        path = os.path.join(self.d, "report.md")
        with open(path) as fh:
            md = fh.read()
        with open(path, "w") as fh:
            fh.write(md.replace("### SEC-002", "### Removed"))
        self.assertIn("SEC-002 (P2) has no section", run("check_report.py", self.d).stdout)

    def test_inline_code_and_long_fences_are_kept(self):
        f = {"id": "SEC-001", "title": "T", "severity": "P1",
             "description": "The state is `Stage: 1) Ready; 2) Done` and never changes. It is read by `a. B`.",
             "poc": "`````\nout\n````\nmore\n`````", "fixDiff": "+ a\n````\n+ b"}
        doc, text = audit([f], {"SEC-001": {"category": "State"}})
        high = self.section(self.render(doc, text)[0], "4. ")
        self.assertIn("The state is `Stage: 1) Ready; 2) Done` and never changes. It is read by `a. B`.", high)
        self.assertIn("`````\nout\n````\nmore\n`````", high)
        self.assertIn("`````diff\n+ a\n````\n+ b\n`````", high)

    def test_low_rows_count_only_in_the_low_table(self):
        doc, text = audit([{"id": "SEC-001", "title": "L", "severity": "P3", "recommendation": "Fix."}])
        text["invariantTests"] = [{"table": {"columns": ["ID", "Property"], "rows": [["SEC-001", "holds"]]}}]
        md, _ = self.render(doc, text)
        path = os.path.join(self.d, "report.md")
        with open(path, "w") as fh:
            fh.write(md.replace("| SEC-001 | L |", "| x | L |"))
        self.assertIn("SEC-001 (P3) has no row in the Low table", run("check_report.py", self.d).stdout)

    def test_trail_shows_false_positives_and_language_scope(self):
        doc, text = audit([{"id": "SEC-001", "title": "T", "severity": "P2", "status": "false-positive", "verification": "Guarded at a.ts:3."}])
        del doc["project"]["language"]
        text["language"] = "zh"
        md, trail = self.render(doc, text)
        self.assertIn("# 安全审计报告", md)
        self.assertIn("# Audit trail", trail)
        self.assertIn("False positive", trail)
        self.assertIn("Guarded at a.ts:3.", trail)

    def test_change_audit_names_the_range_and_needs_its_map(self):
        doc, text = audit([])
        doc["scope"]["changes"] = {"base": "aaa111", "head": "bbb222", "files": ["src/a.rs", "src/b.rs"]}
        md, _ = self.render(doc, text)
        self.assertIn("Change reviewed: `aaa111..bbb222` (2 changed files)", md)
        out = run("check_report.py", self.d).stdout
        self.assertIn("missing appendix change-map", out)
        text["trail"] = {"appendices": [{"kind": "change-map", "title": "Change map", "blocks": [{"text": "x"}]}]}
        self.render(doc, text)
        self.assertNotIn("missing appendix change-map", run("check_report.py", self.d).stdout)

    def test_malformed_change_range_is_a_format_error_not_a_crash(self):
        doc, text = audit([])
        doc["scope"]["changes"] = {"head": "bbb222", "files": 3}
        self.render(doc, text)
        out = run("check_report.py", self.d).stdout
        self.assertIn("base must be a non-empty string", out)
        self.assertIn("files must be a list of paths", out)
        self.assertNotIn("Traceback", out)

    def test_medium_brief_falls_back_to_the_opening_sentences(self):
        doc, text = audit([{"id": "SEC-001", "title": "Fee", "severity": "P2", "description": LONG}], {"SEC-001": {"category": "Fees"}})
        medium = self.section(self.render(doc, text)[0], "5. ")
        self.assertIn("The vault credits the deposit before the transfer settles", medium)
        self.assertLess(len(medium), len(LONG))

    def test_audit_internals_in_a_medium_are_caught(self):
        doc, text = audit([{"id": "SEC-001", "title": "Fee", "severity": "P2", "description": "Per WEB-12 the fee is skipped."}],
                          {"SEC-001": {"category": "Fees"}})
        self.render(doc, text)
        r = run("check_report.py", self.d)
        self.assertIn("checklist item id WEB-12", r.stdout)

    def test_category_is_required_down_to_medium(self):
        doc, text = audit([{"id": "SEC-001", "title": "Fee", "severity": "P2"}, {"id": "SEC-002", "title": "Event", "severity": "P3"}])
        for name in (("findings.json", doc), ("report-text.json", text)):
            with open(os.path.join(self.d, name[0]), "w") as f:
                json.dump(name[1], f)
        r = run("render_report.py", self.d)
        self.assertEqual(r.returncode, 1)
        self.assertIn("SEC-001", r.stdout)
        self.assertNotIn("SEC-002", r.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.d, "report.md")))

    def test_report_text_from_before_the_single_report(self):
        doc, _ = audit([{"id": "SEC-001", "title": "Fee", "severity": "P1", "confidence": "needs-verification"}])
        old = {"client": {"summary": "Old summary.", "findings": {"SEC-001": {"category": "Fees", "description": "Plain words."}}},
               "internal": {"verify": {"SEC-001": "Check the token decimals."},
                            "appendices": [{"kind": "authz-matrix", "title": "Authorization matrix", "notApplicable": "no routes"}]}}
        md, trail = self.render(doc, old)
        for x in ("Old summary.", "Plain words.", "Check the token decimals."):
            self.assertIn(x, md)
        self.assertIn("Authorization matrix", trail)


if __name__ == "__main__":
    unittest.main()
