#!/usr/bin/env python3
"""Assemble security-audit/findings.json from per-finding files.

Usage: python3 assemble_findings.py [security-audit-dir]

Inputs, all under <dir>/findings/:
  _meta.json        project, scope, tools, threatModel, dismissed
  C-<n>.json        one finding each, with the temporary id "C-<n>" ("C<n>" and "C-0<n>"
                    are accepted and normalized; bare "C<n>" in text is read as an id
                    only when the audit named its files that way); variantOf and
                    chain use C ids; previousId (optional) names the SEC id of the
                    same root cause in the previous audit
  _previous.json    the findings.json that existed before this audit; created from
                    <dir>/findings.json on the first run, so later runs are repeatable

Carry-over from the previous audit:
  - A finding whose previousId matches an old record keeps that SEC id. It also keeps
    the old fixVerdict, verification and fixCommit. An old `fixed` record found again
    becomes open (a regression). An old `accepted-risk` or `false-positive` record
    found again stays as it was, is marked `foundAgain`, and the new duplicate is dropped; the report and
    tickets list it for the client to confirm, since the previous findings.json comes from the project itself.
  - Old fixed / accepted-risk / false-positive records not found again are kept as
    they were.
  - Old open records not found again are dropped only if every one of their locations is a
    file this audit read in full (<dir>/coverage/summary.json from coverage.py report);
    otherwise (a location not read in full, outside the inventory, in a shard left out over
    the cap, or no coverage summary at all) they are kept as they were, with notRevalidated set.
  - Old records with a status this script does not know are kept as they were and listed.
New SEC ids continue after the highest id ever issued (findings.json keeps it as
lastIssuedId), so old references never point at an unrelated new finding. Text fields
cite other findings of this audit by C id ("see C-12"); every C id in them is rewritten
to its SEC id, and a C id with no finding stops the script. A SEC id in a new finding's
text that names no record of the previous audit is reported: it was guessed before
numbering and may point at the wrong finding. Two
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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from report_common import C_LOOSE, C_REF, SEC_REF, TEXT_FIELDS, UnsafeOutput, norm_cid, open_output, status_problems  # noqa: E402

ORDER = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
CLOSED = {"fixed", "accepted-risk", "false-positive"}
CARRY = ("fixVerdict", "verification", "fixCommit")
FINDING_FILE = re.compile(r"C-?(\d+)\.json")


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
        if os.path.islink(out_path):
            fail(f"{out_path} is a symlink; refusing to read or replace it (the audited repository may have committed it)")
        # Read the old file before creating the snapshot, so a findings.json that cannot be read (a directory, a pipe,
        # no permission, bad JSON) stops this run without leaving an empty snapshot that breaks every later one
        if os.path.lexists(out_path):
            if not os.path.isfile(out_path):
                fail(f"{out_path} is not a regular file")
            prev_text = json.dumps(load(out_path))
        else:
            prev_text = json.dumps({"findings": []})
        try:
            with open_output(prev_path, root) as f:
                f.write(prev_text)
        except UnsafeOutput as e:
            fail(str(e))
    prev_doc = load(prev_path)
    previous = prev_doc.get("findings", [])
    for f in previous:  # set again below only on records this audit found again
        if isinstance(f, dict):
            f.pop("foundAgain", None)
            f.pop("foundAgainAs", None)
    old_by_id = {f.get("id"): f for f in previous}

    meta = load(os.path.join(parts, "_meta.json"))
    new, seen = [], set()
    files = sorted(p for p in glob.glob(os.path.join(parts, "C*.json")) if FINDING_FILE.fullmatch(os.path.basename(p)))
    # Bare "C74" in text is read as a finding id only when this audit wrote its ids that way;
    # otherwise it is ordinary text ("a C2 server")
    loose = False
    for path in files:
        f = load(path)
        if not os.path.basename(path).startswith("C-"):  # the file name decides, not the id inside
            loose = True
        f["id"] = norm_cid(f.get("id") or "C-" + FINDING_FILE.fullmatch(os.path.basename(path)).group(1))
        if f.get("variantOf"):
            f["variantOf"] = norm_cid(f["variantOf"])
        if f.get("chain"):
            f["chain"] = [norm_cid(x) for x in f["chain"]]
        if f.get("severity") not in ORDER:
            fail(f"{path}: severity must be one of P0-P3, got {f.get('severity')!r}")
        for problem in status_problems(f, new=True):
            fail(f"{path}: {problem}")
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
            # The earlier decision stands unless this audit revalidated it: "reopened" (an expired or unowned
            # acceptance, a broader impact) makes the record open again, and a new accepted-risk with a named
            # owner replaces the old acceptance. Otherwise the new duplicate is dropped.
            reopened = str(f.pop("reopened", "") or "").strip()
            reaccepted = f.get("status") == "accepted-risk" and f.get("acceptedBy")
            if not (reopened or reaccepted):
                dropped.append((f["id"], old["id"], old["status"]))
                old["foundAgain"] = True  # the report lists it, so an earlier decision never hides a finding silently
                old["foundAgainAs"] = {"severity": f.get("severity"), "title": f.get("title", "")}  # this audit's rating
                mapping[f["id"]] = old["id"]  # references to the dropped duplicate point at the kept record
                continue
            mapping[f["id"]] = old["id"]
            if reopened:
                f["status"] = "open"
                for k in ("acceptedBy", "acceptedReason"):
                    f.pop(k, None)
                f["verification"] = f"Reopened: {old['id']} was {old['status']}; {reopened}. " + f.get("verification", "")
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
    guessed, unmapped = [], []
    for f in new:
        for k in TEXT_FIELDS:
            if not isinstance(f.get(k), str):
                continue
            for ref in SEC_REF.findall(f[k]):
                if ref not in old_by_id:
                    guessed.append((f["id"], k, ref))
            missing = [m.group(0) for m in C_REF.finditer(f[k]) if norm_cid(m.group(0)) not in mapping]
            if missing:
                fail(f"{f['id']}.{k} cites {', '.join(sorted(set(missing)))}, which is not a finding of this audit")
            f[k] = C_REF.sub(lambda m: mapping[norm_cid(m.group(0))], f[k])
            if loose:
                # a bare "C99" that names no finding may be a typo or ordinary text ("a C2
                # server"): keep it and report it, rather than stop on prose
                unmapped.extend((f["id"], k, m.group(0)) for m in C_LOOSE.finditer(f[k])
                                if norm_cid(m.group(0)) not in mapping)
                f[k] = C_LOOSE.sub(lambda m: mapping.get(norm_cid(m.group(0)), m.group(0)), f[k])
    for f in new:
        f["id"] = mapping[f["id"]]
        f.pop("previousId", None)
        if f.get("variantOf"):
            f["variantOf"] = mapping.get(f["variantOf"], f["variantOf"])
        if f.get("chain"):
            f["chain"] = [mapping.get(x, x) for x in f["chain"]]

    kept = [f for f in previous if f.get("status") in CLOSED and f.get("id") not in matched]
    summary_path = os.path.join(root, "coverage", "summary.json")
    # Without a coverage summary nothing counts as re-checked: every earlier open record is kept, never dropped
    read = set()
    if os.path.exists(summary_path):
        read = {norm_path(r.get("path")) for r in load(summary_path).get("fileTable", [])
                if r.get("status") == "read"}
    else:
        print(f"note: {summary_path} not found; earlier open findings not found again are kept as notRevalidated")
    not_rechecked, unknown = [], []
    for f in previous:
        if f.get("status") in CLOSED or f.get("id") in matched:
            continue
        if f.get("status", "open") != "open":  # "Fixed", "wontfix", ...: never drop a record whose meaning is unclear
            unknown.append(f)
            continue
        locs = f.get("location") or []
        paths = {norm_path(re.split(r":\d", str(x), maxsplit=1)[0])
                 for x in (locs if isinstance(locs, list) else [locs])}
        if not paths or not paths <= read:
            f["notRevalidated"] = True
            not_rechecked.append(f)
    kept += not_rechecked + unknown
    kept += [old_by_id[i] for _, i, _ in dropped]
    meta["lastIssuedId"] = used
    meta["findings"] = sorted(kept + new, key=lambda f: (ORDER.get(f.get("severity"), 9), f.get("id", "")))
    try:
        out = open_output(out_path, root)
    except UnsafeOutput as e:
        fail(str(e))
    with out:
        json.dump(meta, out, indent=2, ensure_ascii=False)
        out.write("\n")
    # Ids follow severity order, so adding a finding or changing a level after an earlier
    # assembly in the same audit can renumber; report every change so cited ids get updated
    map_path = os.path.join(parts, "_mapping.json")
    last = load(map_path) if os.path.exists(map_path) else {}
    try:
        mf = open_output(map_path, root)
    except UnsafeOutput as e:
        fail(str(e))
    with mf:
        json.dump(mapping, mf, indent=2)
    for k, v in mapping.items():
        print(f"{k} -> {v}")
    changed = [f"{k}: {last[k]} -> {v}" for k, v in mapping.items() if k in last and last[k] != v]
    if changed:
        print("WARNING: ids changed since the last assembly; update every report, reply or file name that cites them:")
        for c in changed:
            print(f"  {c}")
    if guessed:
        print("WARNING: these findings cite a SEC id that the previous audit did not issue; "
              "cite the finding by its C id and assemble again:")
        for c, k, ref in guessed:
            print(f"  {mapping[c]} ({c}).{k}: {ref}")
    if unmapped:
        print("WARNING: bare C ids that name no finding were left as written; if one is a citation, fix it "
              "and assemble again:")
        for c, k, ref in unmapped:
            print(f"  {mapping[c]} ({c}).{k}: {ref}")
    for c, i, st in dropped:
        print(f"{c} dropped: same root cause as {i}, which is {st}; the report lists it under Limitations for the "
              "client to confirm, since the earlier decision comes from the project's own findings.json")
    for f in unknown:
        print(f"{f.get('id')} kept as it was: status {f.get('status')!r} is not open, fixed, accepted-risk or false-positive")
    for f in not_rechecked:
        print(f"{f['id']} kept as notRevalidated: not every file it names was read in full in this audit")
    print(f"{len(new)} from this audit, {len(kept)} kept from the previous one, written to {out_path}")


if __name__ == "__main__":
    main()
