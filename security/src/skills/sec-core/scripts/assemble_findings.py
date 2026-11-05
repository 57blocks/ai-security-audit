#!/usr/bin/env python3
"""Assemble security-audit/findings.json from per-finding files.

Usage: python3 assemble_findings.py [security-audit-dir]

Reads <dir>/findings/_meta.json (project, scope, tools, threatModel, dismissed)
and every <dir>/findings/C-*.json (one finding each, with a temporary id "C-n").
Assigns SEC ids in severity order, rewrites variantOf/chain references, keeps
fixed / accepted-risk / false-positive records and their ids from an existing
findings.json (new ids continue after them), and writes <dir>/findings.json.
Safe to run more than once. Prints the id mapping.
"""

import glob
import json
import os
import re
import sys

ORDER = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
KEEP = {"fixed", "accepted-risk", "false-positive"}


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "security-audit"
    parts = os.path.join(root, "findings")
    meta = json.load(open(os.path.join(parts, "_meta.json")))
    new = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(parts, "C-*.json")))]

    kept, used = [], 0
    old_path = os.path.join(root, "findings.json")
    if os.path.exists(old_path):
        # Only records a person closed are carried over; open ones are re-found by this audit.
        # Numbering continues after them, so running the script twice gives the same result.
        for f in json.load(open(old_path)).get("findings", []):
            if f.get("status") in KEEP:
                kept.append(f)
                m = re.match(r"SEC-(\d+)$", f.get("id", ""))
                if m:
                    used = max(used, int(m.group(1)))

    new.sort(key=lambda f: (ORDER[f["severity"]], int(re.sub(r"\D", "", f["id"]) or 0)))
    mapping = {}
    for f in new:
        used += 1
        mapping[f["id"]] = f"SEC-{used:03d}"
    for f in new:
        f["id"] = mapping[f["id"]]
        if f.get("variantOf"):
            f["variantOf"] = mapping.get(f["variantOf"], f["variantOf"])
        if f.get("chain"):
            f["chain"] = [mapping.get(x, x) for x in f["chain"]]

    meta["findings"] = sorted(kept + new, key=lambda f: (ORDER[f["severity"]], f["id"]))
    with open(old_path, "w") as out:
        json.dump(meta, out, indent=2, ensure_ascii=False)
        out.write("\n")
    for k, v in mapping.items():
        print(f"{k} -> {v}")
    print(f"{len(new)} new, {len(kept)} kept, written to {old_path}")


if __name__ == "__main__":
    main()
