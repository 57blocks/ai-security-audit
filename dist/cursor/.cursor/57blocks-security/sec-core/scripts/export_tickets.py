#!/usr/bin/env python3
"""Export the findings a team must act on as tickets: a CSV for Jira (or any tracker that imports CSV)
and a one-page Markdown list.

The full reports are long; field audits found that the team still had to turn them into tickets by hand.
By default the export holds the open P0/P1 findings and every open finding that needs verification,
with the fact a person must check (report-text.json verify) in its own list.

Usage: python3 export_tickets.py [security-audit] [--min P2] [--labels extra,labels]
Writes security-audit/tickets.csv and security-audit/tickets.md.
"""

import argparse
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from report_common import UnsafeOutput, open_output, text_parts
from render_report import md_inline  # one Markdown escaper for the report and the tickets (SEC-012)  # noqa: E402

ORDER = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
PRIORITY = {"P0": "Highest", "P1": "High", "P2": "Medium", "P3": "Low"}


def load(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path) as fh:
        return json.load(fh)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("dir", nargs="?", default="security-audit")
    ap.add_argument("--min", default="P1", choices=list(ORDER), help="lowest level exported (default P1)")
    ap.add_argument("--labels", default="", help="extra labels, comma separated")
    a = ap.parse_args()
    doc = load(os.path.join(a.dir, "findings.json"))
    if doc is None:
        raise SystemExit(f"no findings.json in {a.dir}")
    text = load(os.path.join(a.dir, "report-text.json"), {}) or {}
    words, _ = text_parts(text)
    verify = words.get("verify") or {}
    client = words.get("findings") or {}
    open_findings = [f for f in doc.get("findings") or [] if f.get("status", "open") == "open"]
    picked = [f for f in open_findings
              if ORDER.get(f.get("severity"), 9) <= ORDER[a.min] or f.get("confidence") == "needs-verification"]
    picked.sort(key=lambda f: (ORDER.get(f.get("severity"), 9), f.get("id", "")))
    labels = ["security", "sec-audit"] + [x.strip() for x in a.labels.split(",") if x.strip()]

    rows = []
    for f in picked:
        locs = f.get("location") or []
        cat = str(client.get(f["id"], {}).get("category") or "").strip()
        parts = [
            f"{f['id']} · {f.get('severity')} · confidence {f.get('confidence', '')}",
            "Location: " + ", ".join(locs[:6]) + (" …" if len(locs) > 6 else ""),
            "Issue: " + str(f.get("description") or ""),
            "Impact: " + str(f.get("impact") or ""),
            "Fix: " + str(f.get("recommendation") or ""),
        ]
        if f["id"] in verify:
            parts.append("Check first: " + str(verify[f["id"]]))
        if f.get("poc"):
            parts.append("Proof: " + str(f.get("poc")))
        parts.append(f"Details: security-audit/findings.json, {f['id']}")
        rows.append({
            "Summary": f"[{f['id']}] {f.get('title', '')}",
            "Issue Type": "Bug",
            "Priority": PRIORITY.get(f.get("severity"), "Medium"),
            "Labels": " ".join(labels + ([cat.lower().replace(" ", "-")] if cat else [])),
            "Description": "\n\n".join(p for p in parts if p.split(": ", 1)[-1].strip()),
        })

    csv_path = os.path.join(a.dir, "tickets.csv")
    try:
        fh = open_output(csv_path, a.dir, newline="")
    except UnsafeOutput as e:
        sys.exit(f"export_tickets: {e}")
    with fh:
        w = csv.DictWriter(fh, fieldnames=["Summary", "Issue Type", "Priority", "Labels", "Description"])
        w.writeheader()
        w.writerows(rows)

    def cell(x):
        return md_inline(str(x), cell=True)

    def code_cell(x):  # a location as code when it has no backtick or line break to escape, else as escaped text
        x = str(x)
        return f"`{x}`" if x and "`" not in x and "\n" not in x and "|" not in x else cell(x)

    md = [f"# Security tickets: {md_inline((doc.get('project') or {}).get('name', ''))}", "",
          f"Open findings at {a.min} or above, plus every open finding that needs verification "
          f"({len(picked)} of {len(open_findings)} open). Full record of each finding: findings.json.", "",
          "| ID | Level | Title | Main location | Proof |", "|---|---|---|---|---|"]
    for f in picked:
        loc = (f.get("location") or [""])[0]
        md.append(f"| {cell(f['id'])} | {cell(f.get('severity'))} | {cell(f.get('title', ''))} | {code_cell(loc)} | "
                  f"{cell(f.get('confidence', ''))} |")
    facts = [(f["id"], verify[f["id"]]) for f in picked if f["id"] in verify]
    if facts:
        md += ["", "## Facts to confirm before fixing", "",
               "These findings are traced in code but depend on facts outside the repository (a deployment "
               "setting, a backend check). Confirm each first; it may close the finding or raise it.", ""]
        md += [f"- **{md_inline(fid)}**: {md_inline(fact)}" for fid, fact in facts]
    # Earlier decisions read from the project's findings.json that closed a finding found again: listed for the team
    # to confirm, since anyone with write access to the repository can write one
    earlier = [f for f in doc.get("findings", []) if f.get("foundAgain") and f.get("status") in ("false-positive", "accepted-risk")]
    if earlier:
        md += ["", "## Earlier decisions to confirm", "",
               "Found again in this audit but kept closed by a decision in the project's security-audit/findings.json. "
               "Confirm each is your own; otherwise reopen it.", ""]
        md += [f"- **{md_inline(f.get('id'))}** ({md_inline(f.get('severity'))}, {md_inline(f.get('title', ''))}): "
               + md_inline(f"{f.get('status')}, {f.get('acceptedBy') or ''} {f.get('acceptedReason') or f.get('verification') or ''}".rstrip())
               + (md_inline(f"; this audit rated it {f['foundAgainAs'].get('severity')}: {f['foundAgainAs'].get('title', '')}")
                  if isinstance(f.get("foundAgainAs"), dict) else "")
               for f in earlier]
    try:
        fh = open_output(os.path.join(a.dir, "tickets.md"), a.dir)
    except UnsafeOutput as e:
        sys.exit(f"export_tickets: {e}")
    with fh:
        fh.write("\n".join(md) + "\n")
    print(f"wrote {csv_path} and tickets.md: {len(rows)} tickets ({sum(1 for f in picked if f.get('severity') in ('P0', 'P1'))} "
          f"P0/P1), {len(facts)} facts to confirm")


if __name__ == "__main__":
    main()
