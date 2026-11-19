#!/usr/bin/env python3
"""Assemble security-audit/findings.json from per-finding files.

Usage: python3 assemble_findings.py [security-audit-dir]

Inputs, all under <dir>/findings/:
  _meta.json        project, scope, tools, threatModel, dismissed
  C-<n>.json        one finding each, with the temporary id "C-<n>"; variantOf and
                    chain use C ids; previousId (optional) names the SEC id of the
                    same root cause in the previous audit
  _previous.json    the findings.json that existed before this audit; created from
                    <dir>/findings.json on the first run, so later runs are repeatable

Carry-over from the previous audit:
  - A finding whose previousId matches an old record keeps that SEC id. It also keeps
    the old fixVerdict, verification and fixCommit. An old `fixed` record found again
    becomes open (a regression). An old `accepted-risk` or `false-positive` record
    found again stays as it was, and the new duplicate is dropped.
  - Old fixed / accepted-risk / false-positive records not found again are kept as
    they were.
  - Old open records not found again are dropped: this audit re-checked them. When the
    audit recorded coverage (<dir>/coverage/summary.json from coverage.py report), a record
    is dropped only if every one of its locations is a file this audit read in full;
    otherwise (a location not read in full, outside the inventory, or in a shard left out
    over the cap) it is kept as it was, with notRevalidated set.
New SEC ids continue after the highest id ever issued (findings.json keeps it as
lastIssuedId), so old references never point at an unrelated new finding. Two
findings may not claim the same previousId. Prints the id mapping, and a warning
listing any id that changed since the previous assembly of this audit
(<dir>/findings/_mapping.json); run it once all levels are final.
"""

import glob
import json
import os
import re
import shutil
import sys

ORDER = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
CLOSED = {"fixed", "accepted-risk", "false-positive"}
CARRY = ("fixVerdict", "verification", "fixCommit")


def fail(msg):
    sys.exit(f"assemble_findings: {msg}")


def norm_path(p):
    p = str(p or "").strip().replace("\\", "/")
    while p.startswith("./"):
        p = p[2:]
    return os.path.normpath(p).replace(os.sep, "/") if p else p


def load(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        fail(f"cannot read {path}: {e}")


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "security-audit"
    parts = os.path.join(root, "findings")
    out_path = os.path.join(root, "findings.json")
    prev_path = os.path.join(parts, "_previous.json")
    if not os.path.exists(prev_path):
        # Snapshot the previous audit once (an empty one on a first audit), so reassembly is repeatable
        if os.path.exists(out_path):
            shutil.copyfile(out_path, prev_path)
        else:
            with open(prev_path, "w") as f:
                json.dump({"findings": []}, f)
    prev_doc = load(prev_path)
    previous = prev_doc.get("findings", [])
    old_by_id = {f.get("id"): f for f in previous}

    meta = load(os.path.join(parts, "_meta.json"))
    new, seen = [], set()
    for path in sorted(glob.glob(os.path.join(parts, "C-*.json"))):
        f = load(path)
        if f.get("severity") not in ORDER:
            fail(f"{path}: severity must be one of P0-P3, got {f.get('severity')!r}")
        if not re.fullmatch(r"C-\d+", str(f.get("id", ""))):
            fail(f"{path}: id must look like C-<n>, got {f.get('id')!r}")
        if f["id"] in seen:
            fail(f"{path}: duplicate id {f['id']}")
        seen.add(f["id"])
        new.append(f)

    # Never reuse an id: continue after the highest id ever issued, including dropped findings
    used = max([prev_doc.get("lastIssuedId", 0)] +
               [int(m.group(1)) for f in previous if (m := re.fullmatch(r"SEC-(\d+)", str(f.get("id", ""))))])
    mapping, matched, dropped = {}, set(), []
    for f in new:
        old = old_by_id.get(f.get("previousId"))
        if not old:
            continue
        if old["id"] in matched:
            fail(f"{f['id']}: previousId {old['id']} is already used by another finding; merge them or fix previousId")
        matched.add(old["id"])
        if old.get("status") in ("accepted-risk", "false-positive"):
            dropped.append((f["id"], old["id"], old["status"]))
            mapping[f["id"]] = old["id"]  # references to the dropped duplicate point at the kept record
            continue
        mapping[f["id"]] = old["id"]
        for k in CARRY:
            if k in old and k not in f:
                f[k] = old[k]
        if old.get("status") == "fixed":
            f["status"] = "open"
            f["verification"] = f"Regression: {old['id']} was marked fixed and was found again. " + f.get("verification", "")
    dropped_ids = {d[0] for d in dropped}
    new = [f for f in new if f["id"] not in dropped_ids]

    for f in sorted(new, key=lambda f: (ORDER[f["severity"]], int(f["id"][2:]))):
        if f["id"] not in mapping:
            used += 1
            mapping[f["id"]] = f"SEC-{used:03d}"
    for f in new:
        f["id"] = mapping[f["id"]]
        f.pop("previousId", None)
        if f.get("variantOf"):
            f["variantOf"] = mapping.get(f["variantOf"], f["variantOf"])
        if f.get("chain"):
            f["chain"] = [mapping.get(x, x) for x in f["chain"]]

    kept = [f for f in previous if f.get("status") in CLOSED and f.get("id") not in matched]
    summary_path = os.path.join(root, "coverage", "summary.json")
    read = None
    if os.path.exists(summary_path):
        read = {norm_path(r.get("path")) for r in load(summary_path).get("fileTable", [])
                if r.get("status") == "read"}
    not_rechecked = []
    for f in previous:
        if f.get("status") in CLOSED or f.get("id") in matched or read is None:
            continue
        locs = f.get("location") or []
        paths = {norm_path(re.split(r":\d", str(x), maxsplit=1)[0])
                 for x in (locs if isinstance(locs, list) else [locs])}
        if not paths or not paths <= read:
            f["notRevalidated"] = True
            not_rechecked.append(f)
    kept += not_rechecked
    kept += [old_by_id[i] for _, i, _ in dropped]
    meta["lastIssuedId"] = used
    meta["findings"] = sorted(kept + new, key=lambda f: (ORDER.get(f.get("severity"), 9), f.get("id", "")))
    with open(out_path, "w") as out:
        json.dump(meta, out, indent=2, ensure_ascii=False)
        out.write("\n")
    # Ids follow severity order, so adding a finding or changing a level after an earlier
    # assembly in the same audit can renumber; report every change so cited ids get updated
    map_path = os.path.join(parts, "_mapping.json")
    last = load(map_path) if os.path.exists(map_path) else {}
    with open(map_path, "w") as mf:
        json.dump(mapping, mf, indent=2)
    for k, v in mapping.items():
        print(f"{k} -> {v}")
    changed = [f"{k}: {last[k]} -> {v}" for k, v in mapping.items() if k in last and last[k] != v]
    if changed:
        print("WARNING: ids changed since the last assembly; update every report, reply or file name that cites them:")
        for c in changed:
            print(f"  {c}")
    for c, i, st in dropped:
        print(f"{c} dropped: same root cause as {i}, which is {st}")
    for f in not_rechecked:
        print(f"{f['id']} kept as notRevalidated: not every file it names was read in full in this audit")
    print(f"{len(new)} from this audit, {len(kept)} kept from the previous one, written to {out_path}")


if __name__ == "__main__":
    main()
