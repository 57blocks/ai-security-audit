#!/usr/bin/env python3
"""Check the written audit reports against findings.json before delivery.

Usage: python3 check_report.py [security-audit-dir]

Reads <dir>/findings.json, <dir>/report-client.md and <dir>/report-internal.md (each
report is checked when it exists). Errors, each with file and line:
  assembly   finding files in findings/ that findings.json does not hold (the assembly
             step did not run, failed, or missed them)
  ids        a SEC id cited in findings.json or a report that names no finding; a
             temporary C id left in either (the internal report may show one beside its
             SEC id); a finding missing from the client report; every citation in
             findings.json and in the client wording of report-text.json is listed
             with the cited title
  internal   text in the client report that belongs to the audit process: checklist
             item ids (WEB-12, EVM-07) and the NEW category, invariant tags such as
             "(I6)", the "(a) ... (b) ..." description scaffold, sub-agent ids (S3-A,
             BF2-r1) and the names in coverage/returns (S2-access-control), and
             review-history notes ("re-review adds", "本次复核补充", "候选台账")
  location   a Location cell in a client-report table that holds more than one location
  appendix   report-text.json lacks an internal appendix the audit must produce (by
             kind, templates/report-text.md), names an unknown kind, or has one with
             neither blocks nor a notApplicable reason
  proof      a P0/P1 marked confirmed without a passing PoC test or live check
             (pocKind unit-test or live), or with an empty poc field
  ledger     ledger.md is missing, a candidate a sub-agent's coverage return lists is in no
             ledger row, or a row has no outcome (a filed finding, or dismissed); checked
             for audits whose coverage.py recorded the candidates
  secret     a secret-looking value in findings.json, report-text.json or a report
  scope      a finding located outside scope.paths, or under scope.excluded, that the
             client report's Scope section (section 2, which holds Limitations) does
             not name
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
from redact import find_secrets, redact  # noqa: E402
from report_common import C_REF, SEC_REF, TEXT_FIELDS, candidate_refs, norm_cid, outside_scope  # noqa: E402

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
    return need


def load(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        sys.exit(f"check_report: cannot read {path}: {e}")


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
        agent = ret.get("agent") or os.path.splitext(os.path.basename(p))[0]
        refs = candidate_refs(agent, ret)
        if refs is None:
            yield f"coverage/returns/{os.path.basename(p)}", ("no usable candidates list; number every candidate in the "
                                                              "sub-agent's report ({} when it reported none)")
        else:
            reported += refs
    ledger = os.path.join(root, "ledger.md")
    if not os.path.exists(ledger):
        yield "ledger.md", (f"missing; {len(reported)} candidates were reported and none has a recorded outcome. Write it from "
                            "the sub-agents' reports, and settle every candidate that was neither filed nor dismissed")
        return
    with open(ledger, encoding="utf-8") as fh:
        lines = fh.read().splitlines()
    cited, cols = set(), None
    for n, line in enumerate(lines, 1):
        if not line.lstrip().startswith("|"):
            cols = None
            continue
        cells = table_cells(line)
        heads = [c.lower() for c in cells]
        if "outcome" in heads and "sources" in heads:
            cols = heads.index("outcome"), heads.index("sources")
            continue
        if cols is None or set("".join(cells)) <= set("-: "):
            continue
        outcome, sources = (cells[i] if i < len(cells) else "" for i in cols)
        cited |= set(re.findall(r"[^\s,;`|]+#[^\s,;`|]+", sources))
        ids = set(SEC_ID.findall(outcome)) | {f"C-{int(x)}" for x in C_ID.findall(outcome)}
        # The outcome opens the cell: "not dismissed yet" or "needs verification, maybe SEC-003" is none
        if re.match(r"[\W_]*(?:dismissed|non-security)\b", outcome, re.I):
            continue  # its reason may cite other dismissed candidates
        settled = re.match(r"[\W_]*(?:(?:merged into|filed as)\b[\W_]*)?(?:SEC|C)-\d", outcome, re.I)
        if ids - filed:
            yield f"ledger.md:{n}", f"outcome names {', '.join(sorted(ids - filed))}, which is not a filed finding"
        elif not ids or not settled:
            yield f"ledger.md:{n}", (f"no outcome ({redact(outcome)[:40]!r}); open the cell with the finding's id, "
                                     "merged into <id>, or dismissed: <reason>")
    missing = [r for r in reported if r not in cited]
    if missing:
        yield "ledger.md", (f"{len(missing)} of {len(reported)} reported candidates are in no row's Sources "
                            f"({', '.join(missing[:12])}{' ...' if len(missing) > 12 else ''}); go back to each one in the "
                            "sub-agent's report and file or dismiss it")


def scope_section(lines):
    """Lines of the client report's section 2 (Scope and its Limitations)."""
    start = next((i for i, l in enumerate(lines) if re.match(r"^##\s*2\b", l)), None)
    if start is None:
        return ""
    end = next((i for i in range(start + 1, len(lines)) if re.match(r"^##\s", lines[i])), len(lines))
    return "\n".join(lines[start:end])


def table_cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "security-audit"
    doc = load(os.path.join(root, "findings.json"))
    findings = doc.get("findings", [])
    by_id = {f.get("id"): f for f in findings}
    errors = []

    def err(kind, where, msg):
        errors.append(redact(f"ERROR [{kind}] {where}: {msg}"))  # a diagnostic must not print a secret either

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

    # Every raw scanner result ends as a finding (or part of one) or a dismissal: none may drop out
    # silently (field audit: a gitleaks hit on a connection string never reached the findings)
    for t in doc.get("tools") or []:
        raw = t.get("rawResults")
        if t.get("status") != "ran" or not isinstance(raw, int) or raw == 0:
            continue
        tp, dr = t.get("truePositives"), t.get("dismissedResults")
        if not isinstance(dr, int):
            err("triage", f"findings.json tools[{t.get('name')}]", f"{raw} raw results but no dismissedResults; "
                "record how many were dismissed (truePositives + dismissedResults = rawResults)")
        elif (tp or 0) + dr != raw:
            err("triage", f"findings.json tools[{t.get('name')}]", f"{raw} raw results, {tp or 0} true and {dr} dismissed: "
                f"{raw - (tp or 0) - dr} have no outcome; triage them")

    text_path = os.path.join(root, "report-text.json")
    report_text = load(text_path) if os.path.exists(text_path) else {}
    client_text = (report_text.get("client") or {}).get("findings") or {}
    # The sub-agents' own names (S2-access-control, fresh-eyes), from their coverage returns
    agent_names = set()
    for rp in glob.glob(os.path.join(root, "coverage", "returns", "*.json")):
        try:
            with open(rp) as fh:
                name = str(json.load(fh).get("agent") or "")
        except (OSError, ValueError):
            continue
        if "-" in name and len(name) > 4:
            agent_names.add(name)
    agent_rx = (re.compile(r"(?<![A-Za-z0-9_-])(?:" + "|".join(map(re.escape, sorted(agent_names, key=len, reverse=True)))
                           + r")(?![A-Za-z0-9_-])") if agent_names else None)
    if os.path.exists(text_path):
        apps = ((report_text.get("internal") or {}).get("appendices")) or []
        need = required_appendices(doc)
        known_kinds = set(need) | set(ALWAYS) | set(OPTIONAL) | {
            "ai-capability", "ai-sinks", "shard-plan", "key-flow-tracer", "backfill", "poc-review", "variant-search",
            "guard-matrix", "invariants-fuzzing", "build-artifacts", "non-security"}
        have = set()
        for i, a in enumerate(apps, 1):
            kind = a.get("kind")
            if kind not in known_kinds:
                err("appendix", f"report-text.json internal.appendices[{i}]", f"unknown kind {kind!r} ({a.get('title', '')!r})")
                continue
            if not a.get("blocks") and not str(a.get("notApplicable") or "").strip():
                err("appendix", f"report-text.json internal.appendices[{i}]", f"{kind} has neither blocks nor notApplicable")
            have.add(kind)
        for kind in need:
            if kind not in have:
                err("appendix", "report-text.json", f"missing appendix {kind}; write it, or list it with notApplicable and the reason")
    else:
        err("appendix", "report-text.json", "missing; the reports are rendered from it")

    reports = {name: os.path.join(root, name) for name in ("report-client.md", "report-internal.md")}
    client_lines = None
    for name, path in reports.items():
        if not os.path.exists(path):
            continue
        with open(path) as fh:
            lines = fh.read().splitlines()
        if name == "report-client.md":
            client_lines = lines
        for n, line in enumerate(lines, 1):
            for ref in sorted(set(SEC_ID.findall(line)) - set(by_id)):
                err("ids", f"{name}:{n}", f"cites {ref}, which is not a finding")
            # The internal report may show C ids in table rows (the candidate ledger, where a
            # dismissed candidate has no SEC id) and beside a SEC id; prose must cite SEC ids
            if name == "report-client.md" or not (SEC_ID.search(line) or line.lstrip().startswith("|")):
                for ref in sorted(set(C_ID.findall(line))):
                    err("ids", f"{name}:{n}", f"temporary id {ref}; cite the SEC id")

    if client_lines is not None:
        name = "report-client.md"
        text = "\n".join(client_lines)
        client_cfg = report_text.get("client") or {}
        full_client = str(client_cfg.get("detail") or "").lower() == "full"
        shared = set(client_cfg.get("share") or [])
        for fid in sorted(shared - set(by_id)):
            err("ids", "report-text.json client.share", f"names {fid}, which is not a finding")
        for f in findings:  # false positives are left out; a summary report shows only the shared findings
            if f.get("status") == "false-positive" or not (full_client or f.get("id") in shared):
                continue
            if f.get("id") not in text:
                err("ids", name, f"{f['id']} ({f.get('severity')}) does not appear in the client report")
        loc_col = None
        for n, line in enumerate(client_lines, 1):
            for m in ITEM_ID.finditer(line):
                err("internal", f"{name}:{n}", f"checklist item id {m.group(0)}; give the category in words")
            for rx, why in INTERNAL:
                m = rx.search(line)
                if m:
                    err("internal", f"{name}:{n}", f"{why}: {redact(m.group(0))[:40]!r}")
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
                        err("location", f"{name}:{n}", f"more than one location in the cell: {redact(cell)[:80]!r}; "
                            "keep the main one and list the rest under the description")
            else:
                loc_col = None

        section = scope_section(client_lines)
        for fid, outside in outside_scope(findings, doc.get("scope")).items():
            if fid not in section:
                err("scope", name, f"{fid} is located outside the stated scope ({', '.join(outside[:4])}"
                    + (" ..." if len(outside) > 4 else "") + "); name it under Limitations or add the path to the scope")

    # Every citation, in findings.json and in the client wording of report-text.json, is
    # listed with the cited title so a person can confirm it points at the finding meant
    sources = [(f["id"], f"{f['id']}.{k}", f.get(k)) for f in findings for k in TEXT_FIELDS]
    sources += [(fid, f"report-text client.findings.{fid}.{k}", v) for fid, c in client_text.items()
                if isinstance(c, dict) for k, v in c.items()]
    refs = []
    for own, where, text in sources:
        if not isinstance(text, str):
            continue
        # Mask the whole text before cutting the context out of it: a cut value has lost its key name.
        # When masking took an id with it, the references are listed without their context
        safe, ids = redact(text), SEC_ID.findall(text)
        shown = list(SEC_ID.finditer(safe))
        aligned = [m.group(0) for m in shown] == ids
        for i, ref in enumerate(ids):
            if ref != own and ref in by_id:
                ctx = (safe[max(0, shown[i].start() - 60):shown[i].end() + 30].replace("\n", " ") if aligned
                       else "context left out: it holds a secret-looking value")
                refs.append(f"  {where} -> {ref} «{redact(by_id[ref].get('title', ''))[:60]}»: …{ctx}…")

    # No secret value may reach findings, report text or a rendered report: name the secret by type,
    # location and the masked form redact.py prints, never by value
    # Scan the decoded strings, not serialized JSON: json.dumps escapes quotes, which hides a quoted
    # assignment, and client wording left out of a summary report is never rendered to be scanned there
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
            return [path] if find_secrets(obj) else []
        if isinstance(obj, dict):
            return [p for k, v in obj.items() for p in places(v, f"{path}.{k}".lstrip("."))]
        if isinstance(obj, list):
            return [p for i, v in enumerate(obj)
                    for p in places(v, f"{path}[{v['id'] if isinstance(v, dict) and v.get('id') else i}]")]
        return []

    secret_sources = [("findings.json", "\n".join(strings(doc)))]
    if os.path.exists(text_path):
        secret_sources.append(("report-text.json", "\n".join(strings(report_text))))
    for name, path in reports.items():
        if os.path.exists(path):
            with open(path) as fh:
                secret_sources.append((name, fh.read()))
    for name, text in secret_sources:
        hits = find_secrets(text)
        if hits:
            at = places({"findings.json": doc, "report-text.json": report_text}.get(name))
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
    main()
