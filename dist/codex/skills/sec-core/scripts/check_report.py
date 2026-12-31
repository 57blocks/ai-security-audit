#!/usr/bin/env python3
"""Check the written audit reports against findings.json before delivery.

Usage: python3 check_report.py [security-audit-dir] [--no-gitleaks]

Reads <dir>/findings.json, <dir>/report-text.json, the report <dir>/report.md and the
audit trail <dir>/audit-trail/appendices.md (each is checked when it exists). Errors, each
with file and line:
  assembly   finding files in findings/ that findings.json does not hold (the assembly
             step did not run, failed, or missed them)
  ids        a SEC id cited in findings.json, the report or the audit trail that names no
             finding; a temporary C id left in any of them (the audit trail may show one
             beside its SEC id, or in a table row); a finding missing from the report; every
             citation in findings.json and in the report wording of report-text.json is
             listed with the cited title
  internal   text in the report that belongs to the audit process: checklist
             item ids (WEB-12, EVM-07) and the NEW category, invariant tags such as
             "(I6)", the "(a) ... (b) ..." description scaffold, sub-agent ids (S3-A,
             BF2-r1) and the names in coverage/returns (S2-access-control), and
             review-history notes ("re-review adds", "本次复核补充", "候选台账")
  location   a Location cell in a report table that holds more than one location
  appendix   report-text.json lacks an audit-trail appendix the audit must produce (by
             kind, templates/report-text.md), names an unknown kind, or has one with
             neither blocks nor a notApplicable reason
  detail     report wording of a P0/P1 field (description, impact, exploit, poc,
             recommendation, severityRationale) much shorter than the findings.json
             text it replaces: P0/P1 are given in full, reworded but not cut
  proof      a P0/P1 marked confirmed without a passing PoC test or live check
             (pocKind unit-test or live), or with an empty poc field
  ledger     ledger.md is missing, a candidate a sub-agent's coverage return lists is in no
             ledger row, or a row has no outcome (a filed finding, or dismissed); checked
             for audits whose coverage.py recorded the candidates
  secret     a secret-looking value in findings.json, report-text.json or a report
  format     a file does not have the shape of its schema (the rest of it is still checked)
  scope      a finding located outside scope.paths, or under scope.excluded, that the
             report's section 2 (Scope and limitations) does not name
Then prints every place where one finding's text cites another, with the cited
finding's title, so each reference can be read against what it points at; the
script cannot judge whether the cited finding is the one meant.
Exits 1 when there is any error.
"""

import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from redact import find_secrets, gitleaks_hits, mask_hits, redact  # noqa: E402
from report_common import C_REF, SEC_REF, TEXT_FIELDS, TRAIL, status_problems, candidate_refs, norm_cid, outside_scope, text_parts  # noqa: E402

SEC_ID = SEC_REF  # ASCII-edged, so ids next to CJK text are found (report_common)
C_ID = C_REF
# Checklist item prefixes of the knowledge packs (sec-web, sec-web3-*, sec-ai-llm, sec-mobile, sec-wallet-dapp)
# ASCII-only edges, so "按WEB-12检查" is caught (\b sees no boundary next to CJK text)
ITEM_ID = re.compile(r"(?<![A-Za-z0-9_])(?:WEB|W3|EVM|SOR|SOL|MOV|TON|AI|WAL|MOB|PHPX|NEXT|PY|JLEG|GO|NODE|RAILS|"
                     r"PHP|NET|JAVA|AND|RN|IOS|FLT)-\d{2,3}(?![0-9])")
INTERNAL = [
    (re.compile(r"[(（]I\d+[)）]"), "invariant tag; say the rule in words"),
    (re.compile(r"[(（]a[)）].*[(（]b[)）]"), "(a)/(b)/(c) description scaffold; write it as plain prose"),
    (re.compile(r"(?<![A-Za-z0-9_])(?:S\d+[a-z]?-(?:[A-Z]+|tracer)|BF\d+-r\d+)(?![A-Za-z0-9_])"), "sub-agent id"),
    # audit phrases only: bare 候选 / 台账 are ordinary business words (候选验证者, 资金台账)
    (re.compile(r"re-?review(?:ed)? adds|review addendum|本次复核|复核补充|候选台账|候选问题|candidate ledger", re.I),
     "review-history note; merge what it adds into the text"),
    (re.compile(r"\|\s*NEW\s*\|"), "NEW category; give the category in words"),
]
LOCATION_HEAD = re.compile(r"^\s*(location|位置)\s*$", re.I)
MANY_LOCATIONS = re.compile(r"等\s*\d+\s*处|\+\s*\d+|\d+\s+more\b|\band\s+\d+\s+other", re.I)
PATH_LINE = re.compile(r"[\w./-]+\.\w+:\d")


ALWAYS = ["authz-matrix", "sibling-diff", "write-table", "design-assumptions", "read-groups", "file-coverage",
          "entry-coverage", "item-assignment", "candidate-ledger", "dismissal-review",
          "lifecycle-walk", "coverage-critic", "wildcard-hunt", "medium-sweep", "chain-synthesis", "centralization"]
OPTIONAL = ["page-patterns", "live-environment", "extra-hunt"]


def required_appendices(doc):
    domains = (doc.get("project") or {}).get("domains") or []
    cov = doc.get("coverage") or {}
    need = list(ALWAYS)
    if "ai-llm" in domains:
        need += ["ai-capability", "ai-sinks"]
    if (doc.get("scope") or {}).get("sharded"):
        need += ["shard-plan", "key-flow-tracer"]  # one shard: no tracer, the critic checks the key flows
    if cov.get("backfillRounds"):
        need.append("backfill")
    if any(f.get("severity") in ("P0", "P1") for f in doc.get("findings") or []):
        need += ["poc-review", "variant-search"]
    if any(d.startswith("web3-") for d in domains):
        need += ["guard-matrix", "invariants-fuzzing", "build-artifacts"]
    if (doc.get("scope") or {}).get("changes"):
        need.append("change-map")  # change audit: sec-audit refs/change-mode.md
    return need


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError, RecursionError) as e:  # ValueError: invalid JSON or UTF-8
        sys.exit(f"check_report: cannot read {path}: {e}")


def read_text(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        return fh.read()


def shaped(x, kind, where, err, required=False):
    """x when it has the JSON type the schema gives it, else an empty one and an error. A missing or null value is
    an error when the schema requires it (an audit with nothing to check must not pass), else just empty."""
    if isinstance(x, kind):
        return x
    if x is not None or required:
        err("format", where, f"must be {'an object' if kind is dict else 'a list'}, is {'missing or null' if x is None else type(x).__name__}")
    return kind()


def normalize(doc, err):
    """findings.json with the types the checks below rely on; every deviation is an error, none a traceback."""
    doc = dict(shaped(doc, dict, "findings.json", err, required=True))
    findings = []
    for i, f in enumerate(shaped(doc.get("findings"), list, "findings.json findings", err, required=True)):
        if not isinstance(f, dict) or not isinstance(f.get("id"), str):
            err("format", f"findings.json findings[{i}]", "must be an object with a string id; not checked further")
            continue
        f = dict(f)
        if not isinstance(f.get("title"), str):
            err("format", f"findings.json {f['id']}", "title is missing")
            f["title"] = ""
        loc = f.get("location")
        if loc is not None and not isinstance(loc, list):
            err("format", f"findings.json {f['id']}", "location must be a list")
            f["location"] = loc = [loc]
        if any(not isinstance(x, str) for x in loc or []):
            err("format", f"findings.json {f['id']}", 'each location must be a string such as "src/a.ts:12"')
            f["location"] = [f"{x.get('file') or x.get('path')}:{x.get('line', 1)}" if isinstance(x, dict) else str(x) for x in loc]
        for problem in status_problems(f):
            err("status", f"findings.json {f['id']}", problem)
        findings.append(f)
    doc["findings"] = findings
    doc["tools"] = [t for t in shaped(doc.get("tools"), list, "findings.json tools", err, required=True) if shaped(t, dict, "findings.json tools[]", err, required=True)]
    for k in ("project", "scope", "coverage"):
        doc[k] = dict(shaped(doc.get(k), dict, f"findings.json {k}", err, required=k != "coverage"))
    for part, k in (("project", "domains"), ("scope", "paths"), ("scope", "excluded")):
        v = doc[part].get(k)
        doc[part][k] = [str(x) for x in (shaped([v] if isinstance(v, str) else v, list, f"findings.json {part}.{k}", err))]
    ch = doc["scope"].get("changes")
    if ch is not None:
        if not isinstance(ch, dict):
            err("format", "findings.json scope.changes", "must be an object with base, head and files")
            doc["scope"].pop("changes")
        else:
            for k in ("base", "head"):
                if not isinstance(ch.get(k), str) or not ch[k].strip():
                    err("format", "findings.json scope.changes", f"{k} must be a non-empty string (a commit or the patch file name)")
            fl = ch.get("files", [])
            if not isinstance(fl, list) or not all(isinstance(x, str) for x in fl):
                err("format", "findings.json scope.changes", "files must be a list of paths")
                fl = []
            doc["scope"]["changes"] = {**ch, "files": fl}
    return doc


# An outcome that says in the same breath that it is none
UNDECIDED = re.compile(r"^[\s)*_`]*\?|^[\s\-(:,;]*pending\b(?=\s*(?:$|[,.;:)]))|[,;(]\s*pending\s*(?:$|[,.;)])|~~|待定|待确认|未决|\bor (?:dismissed|SEC-\d)|"
                       r"\b(?:tb[cd]|todo|undecided|unresolved|reopened|maybe|perhaps|to be (?:confirmed|decided|checked|verified)|will (?:decide|check|confirm)|for now|revisit|"
                       r"awaiting|not (?:yet |been )?(?:decided|verified|settled|confirmed|checked)|needs[ -](?:verification|check|review))\b", re.I)


def undecided(rest):
    """Whether the words after an outcome take it back. Only the opening is read, without quoted code: a reason may
    speak of a pending withdrawal or hold a ternary."""
    return bool(UNDECIDED.search(re.sub(r"`[^`]*`", "code", rest)[:70]))


def weight(reason):
    """Length of a reason; a CJK character says about as much as four letters."""
    return sum(4 if ord(c) > 0x2E7F else 1 for c in re.sub(r"[\W_]+", " ", reason).strip())


def ledger_errors(root, doc, filed):
    """Every candidate a sub-agent reported ends in a ledger row with an outcome. `filed` holds the SEC ids in
    findings.json and the C ids assembled into it."""
    paths = sorted(glob.glob(os.path.join(root, "coverage", "returns", "*.json")))
    # Audits written before coverage.py recorded candidates, and checkouts without the returns, cannot be checked
    if "candidates" not in (doc.get("coverage") or {}) or not paths:
        return
    reported = []
    for p in paths:
        ret = load(p)
        if not isinstance(ret, dict):
            yield f"coverage/returns/{os.path.basename(p)}", "is not an object"
            continue
        agent = ret.get("agent") or os.path.splitext(os.path.basename(p))[0]
        refs = candidate_refs(agent, ret)
        if refs is None:
            yield f"coverage/returns/{os.path.basename(p)}", ("no usable candidates list; number every candidate in the "
                                                              "sub-agent's report ({} when it reported none)")
        else:
            twice = sorted(set(refs) & set(reported))
            if twice:  # one ledger row would settle two different candidates
                yield f"coverage/returns/{os.path.basename(p)}", (f"repeats {', '.join(twice[:5])} of another return; give each sub-agent "
                                                                  "its own agent name, in the return and in the ledger")
            reported += refs
    ledger = os.path.join(root, "ledger.md")
    if not os.path.exists(ledger):
        yield "ledger.md", (f"missing; {len(reported)} candidates were reported and none has a recorded outcome. Write it from "
                            "the sub-agents' reports, and settle every candidate that was neither filed nor dismissed")
        return
    lines = read_text(ledger).splitlines()
    cited, cols = set(), None
    for n, line in enumerate(lines, 1):
        if "|" not in line:
            cols = None
            continue
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", re.sub(r"^\s*\||\|\s*$", "", line))]
        heads = [c.lower().strip("*_` ") for c in cells]
        if "outcome" in heads and "sources" in heads:
            cols = heads.index("outcome"), heads.index("sources")
            continue
        if cols is None or set("".join(cells)) <= set("-: "):
            continue
        outcome, sources = (cells[i] if i < len(cells) else "" for i in cols)
        cited |= {r for r in reported if re.search(r"(?<![A-Za-z0-9_#\-])" + re.escape(r) + r"(?![\w\-])", sources)} - {
            r for r in reported if re.search(r"\bnot\s+`?" + re.escape(r) + r"(?![\w\-])", sources)}
        ids = set(SEC_ID.findall(outcome)) | {f"C-{int(x)}" for x in C_ID.findall(outcome)}
        # The outcome opens the cell: "not dismissed yet" or "needs verification, maybe SEC-003" is none
        dis = re.match(r"[\W_]*(dismissed|non-security)\b[\W_]*(.*)", outcome, re.I | re.S)
        if dis:  # its reason may cite other dismissed candidates
            # a reason may mention a "?" or "todo" in code; only its opening words can take the decision back
            if dis.group(1).lower() == "dismissed" and weight(dis.group(2)) < 8 or undecided(outcome[dis.end(1):]) or "~~" in outcome[:dis.start(1)]:
                yield f"ledger.md:{n}", f"dismissed without a decision or a reason ({redact(outcome, 'prose')[:60]!r}); write dismissed: <reason>"
            continue
        settled = re.match(r"[\W_]*(?:(?:merged into|filed as)\b[\W_]*)?(?:SEC|C)-\d+", outcome, re.I)
        if ids - filed:
            yield f"ledger.md:{n}", f"outcome names {', '.join(sorted(ids - filed))}, which is not a filed finding"
        elif not ids or not settled or undecided(outcome[settled.end():]):
            yield f"ledger.md:{n}", (f"no outcome ({redact(outcome, 'prose')[:40]!r}); open the cell with the finding's id, "
                                     "merged into <id>, or dismissed: <reason>")
    missing = [r for r in reported if r not in cited]
    if missing:
        yield "ledger.md", (f"{len(missing)} of {len(reported)} reported candidates are in no row's Sources "
                            f"({', '.join(missing[:12])}{' ...' if len(missing) > 12 else ''}); go back to each one in the "
                            "sub-agent's report and file or dismiss it")


SEV_TAG = re.compile(r"\[(SEV-[a-z0-9-]+)\]")
DETAIL_FIELDS = ("description", "impact", "exploit", "poc", "recommendation", "severityRationale")
SEV_TAGS = {"SEV-item-variant", "SEV-exploitability", "SEV-trust-model", "SEV-no-exploit-today", "SEV-high-vs-medium",
            "SEV-griefing", "SEV-liveness", "SEV-cvss-ceiling", "SEV-web-idor", "SEV-web-local-tool",
            "SEV-web-privileged-role", "SEV-web-needs-secret", "SEV-web-nondefault-config", "SEV-p2-no-victim",
            "SEV-no-impact", "SEV-unwritable-path", "SEV-deploy-race"}
P3_TAGS = {"SEV-no-impact", "SEV-trust-model", "SEV-p2-no-victim"}
DISMISS_CATEGORIES = ("already-protected", "trusted-role", "unreachable", "not-realistic", "defense-in-depth",
                      "by-design", "false-positive", "duplicate", "out-of-scope")
ITEM_HEAD = re.compile(r"^###\s+([A-Z][A-Z0-9]*-\d+)\b[^\n]*?·\s*default\s+(P[0-3])", re.M)


def item_defaults():
    """Default level of every checklist item, read from the knowledge packs next to sec-core
    (`### W3-18 Title · default P1`). Empty when the packs are not there."""
    skills = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    found = {}
    for path in glob.glob(os.path.join(skills, "*", "SKILL.md")) + glob.glob(os.path.join(skills, "*", "refs", "*.md")):
        try:
            for m in ITEM_HEAD.finditer(read_text(path)):
                found.setdefault(m.group(1), m.group(2))
        except OSError:
            continue
    return found


def severity_errors(findings, defaults):
    """A finding below its item's default level names the severity.md rule that lowers it."""
    out = []
    for f in findings:
        if f.get("status") in ("fixed", "false-positive"):
            continue
        sev, default = str(f.get("severity") or ""), defaults.get(str(f.get("category") or "").strip())
        if not default or sev not in ("P0", "P1", "P2", "P3"):
            continue
        drop = int(sev[1]) - int(default[1])
        if drop <= 0:
            continue
        tags = set(SEV_TAG.findall(str(f.get("severityRationale") or "")))
        where = f"findings.json {f.get('id')}"
        for t in sorted(tags - SEV_TAGS):
            out.append((where, f"unknown downgrade tag [{t}]; use a tag from severity.md \"Downgrade tags\""))
        tags &= SEV_TAGS
        if not tags:
            out.append((where, f"{sev} is below the {default} default of {f.get('category')} but severityRationale names no "
                        "rule: add the severity.md downgrade tag that applies, or return to the default level"))
        elif drop >= 2 and tags == {"SEV-no-exploit-today"}:
            out.append((where, f"{sev} is {drop} levels below the {default} default of {f.get('category')} on "
                        "[SEV-no-exploit-today] alone, which lowers at most one level"))
        if sev == "P3" and tags and not tags & P3_TAGS:
            out.append((where, f"P3 below the {default} default of {f.get('category')}: say why there is no fund or functional "
                        "impact with [SEV-no-impact] (or [SEV-trust-model] / [SEV-p2-no-victim] when that rule applies)"))
    return out


def dismissal_errors(doc):
    """Every dismissal names its kind, so the dismissal review can take the weak kinds whatever their level."""
    out = []
    dismissed = doc.get("dismissed")
    if dismissed is None:
        return out
    if not isinstance(dismissed, list):
        return [("findings.json dismissed", f"must be a list of objects, got {type(dismissed).__name__}")]
    for i, d in enumerate(dismissed, 1):
        if not isinstance(d, dict):
            out.append((f"findings.json dismissed[{i}]", f"must be an object with claim, reason and category, got {type(d).__name__}"))
            continue
        cat = d.get("category")
        if cat not in DISMISS_CATEGORIES:
            out.append((f"findings.json dismissed[{i}]", f"category {cat!r}; use one of {', '.join(DISMISS_CATEGORIES)}"))
    return out


def scope_section(lines):
    """Lines of the report's section 2 (Scope and limitations)."""
    start = next((i for i, l in enumerate(lines) if re.match(r"^##\s*2\b", l)), None)
    if start is None:
        return ""
    end = next((i for i in range(start + 1, len(lines)) if re.match(r"^##\s", lines[i])), len(lines))
    return "\n".join(lines[start:end])


def prose_lines(lines):
    """(line number, line) outside fenced code blocks: a fix diff or PoC output is code, which no wording in
    report-text.json can change, so the wording checks skip it."""
    fence = None
    for n, line in enumerate(lines, 1):
        m = re.match(r"^\s*(`{3,}|~{3,})(.*)$", line)
        if fence is None and m:
            fence = m.group(1)
        elif fence is not None:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not m.group(2).strip():
                fence = None
        else:
            yield n, line


def table_cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def main():
    sys.stdout.reconfigure(errors="backslashreplace")
    args = sys.argv[1:]
    # gitleaks finds many token formats the built-in patterns do not; without it the secret check is incomplete, so it
    # fails unless the user chose to run without it (then say so under Limitations)
    no_gitleaks = "--no-gitleaks" in args
    args = [x for x in args if x != "--no-gitleaks"]
    root = args[0] if args else "security-audit"
    errors, leaks = [], []

    def err(kind, where, msg):
        errors.append(mask_hits(redact(f"ERROR [{kind}] {where}: {msg}", "prose"), leaks))  # a diagnostic must not print a secret either

    raw_doc = load(os.path.join(root, "findings.json"))
    doc = normalize(raw_doc, err)
    findings = doc["findings"]
    by_id = {f["id"]: f for f in findings}

    # An earlier decision that closed a finding found again is listed in the report with its reason (render_report.py
    # auto_limitations); one without a reason or owner cannot be confirmed by the client
    for f in findings:
        if not f.get("foundAgain"):
            continue
        if f.get("status") == "false-positive" and not str(f.get("verification") or "").strip():
            err("decision", f"findings.json {f['id']}", "found again and kept as a false positive, but no reason is recorded in verification")
        if f.get("status") == "accepted-risk" and not (str(f.get("acceptedBy") or "").strip() and str(f.get("acceptedReason") or "").strip()):
            err("decision", f"findings.json {f['id']}", "found again and kept as accepted risk, but acceptedBy or acceptedReason is empty")

    # ids inside findings.json
    for f in findings:
        for k in TEXT_FIELDS:
            text = f.get(k)
            if not isinstance(text, str):
                continue
            for ref in sorted(set(SEC_ID.findall(text)) - set(by_id)):
                err("ids", f"findings.json {f['id']}.{k}", f"cites {ref}, which is not a finding")
            for ref in sorted(set(C_ID.findall(text))):
                err("ids", f"findings.json {f['id']}.{k}", f"temporary id {ref} left in text")

    # Every per-finding file must have been assembled: _mapping.json lists the ids assembled
    parts = os.path.join(root, "findings")
    assembled = set()
    if os.path.isdir(parts):
        files = [n for n in os.listdir(parts) if re.fullmatch(r"C-?\d+\.json", n)]
        mapping = load(os.path.join(parts, "_mapping.json")) if os.path.exists(os.path.join(parts, "_mapping.json")) else {}
        mapping = shaped(mapping, dict, "findings/_mapping.json", err)
        assembled = {norm_cid(k) for k in mapping}
        missing = sorted(n for n in files if norm_cid(n[:-5]) not in assembled)
        if missing:
            err("assembly", "findings/", f"{len(missing)} of {len(files)} finding files are not in findings.json "
                f"({', '.join(missing[:6])}{' ...' if len(missing) > 6 else ''}); run assemble_findings.py and render again")

    for where, msg in ledger_errors(root, doc, set(by_id) | assembled):
        err("ledger", where, msg)

    # A P0/P1 is confirmed only by a PoC test or a live check, and always says what was tried
    for f in findings:
        if f.get("severity") not in ("P0", "P1") or f.get("status") in ("fixed", "false-positive"):
            continue
        if f.get("confidence") == "confirmed" and f.get("pocKind") not in ("unit-test", "live"):
            err("proof", f"findings.json {f['id']}", f"confirmed with pocKind {f.get('pocKind')!r}; a P0/P1 without a "
                "passing PoC test or live check is at most likely")
        if not str(f.get("poc") or "").strip():
            err("proof", f"findings.json {f['id']}", "no poc: name the PoC test and its result, or why none could be written")

    for where, msg in severity_errors(findings, item_defaults()):
        err("severity", where, msg)
    for where, msg in dismissal_errors(doc):
        err("dismissal", where, msg)

    # Every raw scanner result ends as a finding (or part of one) or a dismissal: none may drop out
    # silently (field audit: a gitleaks hit on a connection string never reached the findings)
    for t in doc.get("tools") or []:
        raw = t.get("rawResults")
        if t.get("status") != "ran" or not isinstance(raw, int) or raw == 0:
            continue
        tp, dr = t.get("truePositives"), t.get("dismissedResults")
        if tp is not None and not isinstance(tp, int):
            err("triage", f"findings.json tools[{t.get('name')}]", "truePositives must be a number")
        elif not isinstance(dr, int):
            err("triage", f"findings.json tools[{t.get('name')}]", f"{raw} raw results but no dismissedResults; "
                "record how many were dismissed (truePositives + dismissedResults = rawResults)")
        elif (tp or 0) + dr != raw:
            err("triage", f"findings.json tools[{t.get('name')}]", f"{raw} raw results, {tp or 0} true and {dr} dismissed: "
                f"{raw - (tp or 0) - dr} have no outcome; triage them")

    text_path = os.path.join(root, "report-text.json")
    raw_text = load(text_path) if os.path.exists(text_path) else {}
    shaped(raw_text, dict, "report-text.json", err, required=True)
    if isinstance(raw_text, dict):
        for k in ("trail", "client", "internal"):  # "client" and "internal": report-text.json from before the single report
            shaped(raw_text.get(k), dict, f"report-text.json {k}", err)
    report_words, trail_words = text_parts(raw_text)
    report_wording = shaped(report_words.get("findings"), dict, "report-text.json findings", err)
    # P0/P1 are given in full: wording may replace audit-internal phrasing, not drop detail
    for fid, c in report_wording.items():
        f = by_id.get(fid)
        if not isinstance(c, dict) or not f or f.get("severity") not in ("P0", "P1") or f.get("status") == "false-positive":
            continue
        for k in DETAIL_FIELDS:
            new, old = c.get(k), f.get(k)
            if isinstance(old, str):  # weigh only what the reader gets: tags, item ids and labels are dropped on purpose
                old = re.sub(r"[(（](?:[a-h]|I\d+)[)）]", " ", ITEM_ID.sub(" ", SEV_TAG.sub(" ", old)))
            if isinstance(new, str) and isinstance(old, str) and weight(new) < 0.7 * weight(old):
                err("detail", f"report-text.json findings.{fid}.{k}",
                    f"{weight(new)} against {weight(old)} in findings.json; a P0/P1 is given in full: reword the "
                    "internal phrasing and keep every detail (entry points, conditions, amounts, steps), or leave the field out")
    # The sub-agents' own names (S2-access-control, fresh-eyes), from their coverage returns
    agent_names = set()
    for rp in glob.glob(os.path.join(root, "coverage", "returns", "*.json")):
        try:
            name = str(json.loads(read_text(rp)).get("agent") or "")
        except (OSError, ValueError, AttributeError, RecursionError):
            continue
        if "-" in name and len(name) > 4:
            agent_names.add(name)
    agent_rx = (re.compile(r"(?<![A-Za-z0-9_-])(?:" + "|".join(map(re.escape, sorted(agent_names, key=len, reverse=True)))
                           + r")(?![A-Za-z0-9_-])") if agent_names else None)
    if os.path.exists(text_path):
        apps = shaped(trail_words.get("appendices"), list, "report-text.json trail.appendices", err)
        need = required_appendices(doc)
        known_kinds = set(need) | set(ALWAYS) | set(OPTIONAL) | {
            "ai-capability", "ai-sinks", "shard-plan", "key-flow-tracer", "backfill", "poc-review", "variant-search",
            "guard-matrix", "invariants-fuzzing", "build-artifacts", "non-security", "change-map"}
        have = set()
        for i, a in enumerate(apps, 1):
            if not shaped(a, dict, f"report-text.json trail.appendices[{i}]", err, required=True):
                continue
            kind = str(a.get("kind"))
            if kind not in known_kinds:
                err("appendix", f"report-text.json trail.appendices[{i}]", f"unknown kind {kind!r} ({a.get('title', '')!r})")
                continue
            if not a.get("blocks") and not str(a.get("notApplicable") or "").strip():
                err("appendix", f"report-text.json trail.appendices[{i}]", f"{kind} has neither blocks nor notApplicable")
            have.add(kind)
        for kind in need:
            if kind not in have:
                err("appendix", "report-text.json", f"missing appendix {kind}; write it, or list it with notApplicable and the reason")
    else:
        err("appendix", "report-text.json", "missing; the reports are rendered from it")

    reports = {name: os.path.join(root, name) for name in ("report.md", TRAIL)}
    report_lines = None
    for name, path in reports.items():
        if not os.path.exists(path):
            continue
        lines = read_text(path).splitlines()
        if name == "report.md":
            report_lines = lines
        for n, line in enumerate(lines, 1):
            for ref in sorted(set(SEC_ID.findall(line)) - set(by_id)):
                err("ids", f"{name}:{n}", f"cites {ref}, which is not a finding")
        for n, line in prose_lines(lines):
            # The audit trail may show C ids in table rows (the candidate ledger, where a
            # dismissed candidate has no SEC id) and beside a SEC id; prose must cite SEC ids
            if name == "report.md" or not (SEC_ID.search(line) or line.lstrip().startswith("|")):
                for ref in sorted(set(C_ID.findall(line))):
                    err("ids", f"{name}:{n}", f"temporary id {ref}; cite the SEC id")

    if report_lines is not None:
        name = "report.md"
        text = "\n".join(report_lines)
        # Each finding has its entry: a section heading for P0-P2, a row of the Low table for P3 (a mere mention,
        # in the fix-first list or another finding's text, is not one)
        headed, rows, section = set(), set(), ""
        for _, line in prose_lines(report_lines):
            if line.startswith("## "):
                section = line
            m = re.match(r"^###\s+(SEC-\d+)\b", line)
            if m:
                headed.add(m.group(1))
            m = re.match(r"^\|\s*(SEC-\d+)\s*\|", line)
            if m and re.match(r"^##\s*6\b", section):  # the Low table, not a row of another table
                rows.add(m.group(1))
        for f in findings:  # false positives are left out of the report
            if f.get("status") == "false-positive":
                continue
            low = f.get("severity") == "P3"
            if f.get("id") not in (rows if low else headed):
                err("ids", name, f"{f['id']} ({f.get('severity')}) has no {'row in the Low table' if low else 'section'} in the report")
        loc_col = None
        for n, line in prose_lines(report_lines):
            for m in ITEM_ID.finditer(line):
                err("internal", f"{name}:{n}", f"checklist item id {m.group(0)}; give the category in words")
            for rx, why in INTERNAL:
                m = rx.search(line)
                if m:
                    err("internal", f"{name}:{n}", f"{why}: {m.group(0)!r}" if not m.group(0).startswith("(a") and not m.group(0).startswith("（a") else why)
            m = agent_rx.search(line) if agent_rx else None
            if m:
                err("internal", f"{name}:{n}", f"sub-agent name {m.group(0)!r}; describe the review in words")
            # Location cells: the header row sets the column, data rows below it are checked
            if line.lstrip().startswith("|"):
                cells = table_cells(line)
                heads = [i for i, c in enumerate(cells) if LOCATION_HEAD.match(c)]
                if heads:
                    loc_col = heads[0]
                elif loc_col is not None and loc_col < len(cells) and not set(cells[loc_col]) <= set("-: "):
                    cell = cells[loc_col]
                    if len(PATH_LINE.findall(cell)) > 1 or MANY_LOCATIONS.search(cell) or cell.count("`") > 2:
                        err("location", f"{name}:{n}", f"more than one location in the cell: {redact(cell, 'prose')[:80]!r}; "
                            "keep the main one and list the rest under the description")
            else:
                loc_col = None

        section = scope_section(report_lines)
        for fid, outside in outside_scope(findings, doc.get("scope")).items():
            if fid not in section:
                err("scope", name, f"{fid} is located outside the stated scope ({', '.join(outside[:4])}"
                    + (" ..." if len(outside) > 4 else "") + "); name it under Limitations or add the path to the scope")

    # Every citation, in findings.json and in the report wording of report-text.json, is
    # listed with the cited title so a person can confirm it points at the finding meant
    sources = [(f["id"], f"{f['id']}.{k}", f.get(k)) for f in findings for k in TEXT_FIELDS]
    sources += [(fid, f"report-text findings.{fid}.{k}", v) for fid, c in report_wording.items()
                if isinstance(c, dict) for k, v in c.items()]
    refs = []
    for own, where, text in sources:
        if not isinstance(text, str):
            continue
        # Mask the whole text before cutting the context out of it: a cut value has lost its key name.
        # When masking took an id with it, the references are listed without their context
        safe, ids = redact(text, "prose"), SEC_ID.findall(text)
        shown = list(SEC_ID.finditer(safe))
        aligned = [m.group(0) for m in shown] == ids
        for i, ref in enumerate(ids):
            if ref != own and ref in by_id:
                ctx = (safe[max(0, shown[i].start() - 60):shown[i].end() + 30].replace("\n", " ") if aligned
                       else "context left out: it holds a secret-looking value")
                refs.append(f"  {where} -> {ref} «{redact(by_id[ref]['title'], 'prose')[:60]}»: …{ctx}…")

    # No secret value may reach findings, report text or a rendered report: name the secret by type,
    # location and the masked form redact.py prints, never by value
    # Scan the decoded strings, not serialized JSON: json.dumps escapes quotes, which hides a quoted
    # assignment, and wording the report leaves out (a Medium's full description) is never rendered to be scanned there
    def strings(obj):
        if isinstance(obj, str):
            yield obj
        elif isinstance(obj, dict):
            for k, v in obj.items():
                yield str(k)
                yield from strings(v)
        elif isinstance(obj, list):
            for v in obj:
                yield from strings(v)

    # Where each hit is, so one sentence gets fixed instead of a bulk replacement over the whole report
    # (bench web-9: a regex run to satisfy this check garbled a finding's description)
    def places(obj, path=""):
        if isinstance(obj, str):
            return [path] if find_secrets(obj) or any(secret in obj for _, secret in leaks) else []
        if isinstance(obj, dict):
            return [p for k, v in obj.items() for p in places(v, f"{path}.{k}".lstrip("."))]
        if isinstance(obj, list):
            return [p for i, v in enumerate(obj)
                    for p in places(v, f"{path}[{v['id'] if isinstance(v, dict) and v.get('id') else i}]")]
        return []

    secret_sources = [("findings.json", "\n".join(strings(raw_doc)))]
    if os.path.exists(text_path):
        secret_sources.append(("report-text.json", "\n".join(strings(raw_text))))
    for name, path in reports.items():
        if os.path.exists(path):
            secret_sources.append((name, read_text(path)))
    # gitleaks knows many more token formats. Its generic-api-key rule is left out: it takes ordinary prose for keys
    found = gitleaks_hits("\n".join(text for _, text in secret_sources))
    if found is None and no_gitleaks:
        print("check_report: --no-gitleaks: reports were checked with the built-in patterns only; state this under "
              "Limitations", file=sys.stderr)
    elif found is None:
        err("secret", "gitleaks", "did not run (missing, older than 8.19, failed or timed out), so the secret check is "
            "incomplete; install or fix gitleaks and run again, or pass --no-gitleaks and state it under Limitations")
    leaks += [h for h in found or [] if h[0] != "generic-api-key"]
    errors[:] = [mask_hits(e, leaks) for e in errors]
    refs = [mask_hits(r, leaks) for r in refs]
    for name, text in secret_sources:
        hits = find_secrets(text) + [f"{rule} (gitleaks)" for rule, secret in leaks if secret in text]
        if hits:
            at = places({"findings.json": raw_doc, "report-text.json": raw_text}.get(name))
            err("secret", name, f"{len(hits)} secret-looking values ({', '.join(sorted(set(hits))[:5])}); "
                "replace each with the masked form from redact.py"
                + (f"; at {', '.join(at[:8])}{' ...' if len(at) > 8 else ''}" if at else ""))

    for e in errors:
        print(e)
    if refs:
        print(f"{len(refs)} cross-references; read each against the cited title:")
        print("\n".join(refs))
    print(f"{len(errors)} errors" if errors else "no errors")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    try:
        main()
    except RecursionError:
        sys.exit("check_report: a file is nested too deeply to check")
