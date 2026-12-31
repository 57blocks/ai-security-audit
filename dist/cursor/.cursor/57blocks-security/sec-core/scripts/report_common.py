"""Helpers shared by assemble_findings.py, render_report.py and check_report.py.

The renderer writes the out-of-scope findings under Limitations and the checker verifies
that the report names them, so both must decide "out of scope" the same way.
"""

import errno
import os
import re
import stat

class SkippedFile(OSError):
    """A project file the scripts must not read: a link leaving the project, a device or pipe, or too large."""


MAX_READ = 5_000_000


def read_project_bytes(path, root, max_size=MAX_READ):
    """Read a file of the audited project, refusing what a committed symlink could point at (SEC-008).

    A link is followed only when it resolves inside root; the target must be a regular file no larger than max_size
    (reading is also capped, in case the file grows). Raises SkippedFile with the reason otherwise."""
    real_root, real = os.path.realpath(root), os.path.realpath(path)
    try:
        inside = os.path.commonpath([real, real_root]) == real_root
    except ValueError:  # another drive on Windows
        inside = False
    if not inside:
        raise SkippedFile("a symlink to a path outside the project")
    st = os.stat(real)
    if not stat.S_ISREG(st.st_mode):
        raise SkippedFile("not a regular file (device, pipe or socket)")
    if max_size and st.st_size > max_size:
        raise SkippedFile(f"larger than {max_size} bytes")
    with open(real, "rb") as fh:
        data = fh.read(max_size + 1 if max_size else -1)
    if max_size and len(data) > max_size:
        raise SkippedFile(f"larger than {max_size} bytes")
    return data


class UnsafeOutput(Exception):
    """An output path runs through a symlink, which the audited repository may have committed."""


def _check_output_dirs(path, root):
    """Every directory from root down to path's parent must be a real directory, not a symlink."""
    root = os.path.abspath(root)
    rel = os.path.relpath(os.path.dirname(os.path.abspath(path)), root)
    if rel == os.pardir or rel.startswith(os.pardir + os.sep):
        raise UnsafeOutput(f"{path} is outside {root}")
    cur = root
    for part in [""] + ([] if rel == os.curdir else rel.split(os.sep)):
        cur = os.path.join(cur, part) if part else cur
        if os.path.islink(cur):
            raise UnsafeOutput(f"{cur} is a symlink; refusing to write through it "
                               "(the audited repository may have committed it)")


def planted_links(audit_dir):
    """Symlinks at or under the audit directory (the audit dir itself first); empty when it does not exist."""
    if os.path.islink(audit_dir):
        return [audit_dir]
    found = []
    for d, dirs, files in os.walk(audit_dir):
        found += [os.path.join(d, n) for n in dirs + files if os.path.islink(os.path.join(d, n))]
    return found


def check_output(path, root):
    """Raise UnsafeOutput when writing path under root would follow a symlink; writes nothing."""
    _check_output_dirs(path, root)
    if os.path.islink(path):
        raise UnsafeOutput(f"{path} is a symlink; refusing to write through it "
                           "(the audited repository may have committed it)")


def open_output(path, root=None, newline=None):
    """Open an output file for writing without following symlinks.

    The audit writes into security-audit/ inside the audited repository, so any name there may already exist as a
    symlink committed by the repository's author; plain open(path, "w") would write through it to any file the user
    can write. root is the audit directory (default: two levels above the file, e.g. security-audit for
    security-audit/raw/x.json); every directory from root down, and the file itself, must not be a symlink."""
    root = root if root is not None else os.path.dirname(os.path.dirname(os.path.abspath(path)))
    _check_output_dirs(path, root)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    _check_output_dirs(path, root)
    if os.path.islink(path):  # also covers platforms without O_NOFOLLOW
        raise UnsafeOutput(f"{path} is a symlink; refusing to write through it "
                           "(the audited repository may have committed it)")
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0), 0o666)
    except OSError as e:
        if e.errno == errno.ELOOP:
            raise UnsafeOutput(f"{path} is a symlink; refusing to write through it") from e
        raise
    return os.fdopen(fd, "w", newline=newline)


# A finding's status. A closed status needs its reason, so a finding cannot leave the open sections of the report
# without one (SEC-013): accepted-risk names who accepted it and why, false-positive why, fixed how it was verified
STATUSES = ("open", "fixed", "accepted-risk", "false-positive")


def status_problems(f, new=False):
    """What is wrong with a finding's status and the fields it requires; new: written by this audit."""
    st = f.get("status", "open")
    if st not in STATUSES:
        return [f"status must be one of {', '.join(STATUSES)}, got {st!r}"]
    filled = lambda k: isinstance(f.get(k), str) and f[k].strip()  # noqa: E731
    out = []
    if st == "accepted-risk" and not (filled("acceptedBy") and filled("acceptedReason")):
        out.append("accepted-risk needs acceptedBy (a person) and acceptedReason")
    if st == "false-positive" and not filled("verification"):
        out.append("false-positive needs the reason in verification")
    if st == "fixed" and new:  # a previousId naming no record must not open a way around this
        out.append("a finding of this audit cannot be fixed already; fixes are recorded by sec-fix on findings.json")
    elif st == "fixed" and not (filled("verification") or filled("fixCommit")):
        out.append("fixed needs verification or fixCommit")
    return out


# The audit's working records, written next to the report (render_report.py) and checked (check_report.py)
TRAIL = os.path.join("audit-trail", "appendices.md")

# Hidden directories that hold CI configuration: in the inventory (coverage.py) and searched for scanner
# suppressions (suppressions.py)
CI_HIDDEN_DIRS = {".github", ".gitlab", ".circleci", ".buildkite", ".azure-pipelines", ".azuredevops"}

# Finding fields that hold prose; ids cited in them are rewritten and checked
TEXT_FIELDS = ("title", "description", "exploit", "impact", "recommendation", "severityRationale",
               "verification", "poc")


# Ids are matched with ASCII-only edges, not \b: in "另见C-2。" the CJK characters count as
# word characters, so \b finds no boundary and the id would go unrewritten and unchecked.
SEC_REF = re.compile(r"(?<![A-Za-z0-9_])SEC-\d{3,}(?![0-9])")
# A temporary id inside a path or file name ("poc/live-C-1.md", which live mode names by C id)
# is not a citation: "/", ".", "-" before it, or "." / "-" plus a word after it, mark a path
C_REF = re.compile(r"(?<![A-Za-z0-9_/.-])C-(\d+)(?![0-9])(?![.-][A-Za-z0-9])")
# "C74": a temporary id written without the hyphen (or ordinary text such as "a C2 server")
C_LOOSE = re.compile(r"(?<![A-Za-z0-9_/.-])C(\d+)(?![0-9])(?![.-][A-Za-z0-9])")


def norm_cid(x):
    """C-74, C74 and C-074 are the same temporary id: C-74. Anything else is returned as is."""
    m = re.fullmatch(r"C-?(\d+)", str(x or "").strip())
    return f"C-{int(m.group(1))}" if m else x


def candidate_refs(agent, ret):
    """Ledger references (<agent>#<n>) of the candidates a coverage return lists; None when the return has no
    usable list: the key is missing, or it is empty although an item verdict says "candidate"."""
    c = ret.get("candidates")
    if isinstance(c, list):
        c = {str(i): x for i, x in enumerate(c, 1)}
    if not isinstance(c, dict):
        return None
    items = ret.get("items")
    said = isinstance(items, dict) and any("candidate" in (v.values() if isinstance(v, dict) else [re.split(r"[\s:(]", str(v).strip().lower())[0]])
                                           for v in items.values())
    if said and not c:
        return None
    return [f"{agent}#{str(k).strip().lstrip('#')}" for k in c]


def strip_dot(p):
    p = str(p or "").strip()
    while p.startswith("./"):
        p = p[2:]
    return p


def loc_path(loc):
    return strip_dot(re.split(r":\d", str(loc), maxsplit=1)[0])


def under(path, root):
    root = strip_dot(root).rstrip("/")
    return root in ("", ".") or path == root or path.startswith(root + "/")


def excluded_roots(excluded):
    """Excluded entries may carry a note ("frontend/src（not audited）"); globs are skipped."""
    roots = []
    for e in excluded or []:
        token = re.split(r"[\s（(]", str(e).strip(), maxsplit=1)[0]
        if token and "*" not in token:
            roots.append(token)
    return roots


def out_of_scope(path, paths, excluded):
    """Outside every scope path, or under an excluded path more specific than the scope
    path that holds it ("tools/" excluded with "tools/deploy" in scope keeps tools/deploy)."""
    inside = [strip_dot(s).rstrip("/") for s in paths if under(path, s)]
    if not inside:
        return True
    depth = max(len(s) for s in inside)
    return any(under(path, e) and len(strip_dot(e).rstrip("/")) > depth for e in excluded)


def outside_scope(findings, scope):
    """{finding id: [paths outside the stated scope]} for the findings the client sees
    (false positives are left out)."""
    # No scope paths means the whole project; excluded paths still apply
    paths = (scope or {}).get("paths") or ["."]
    excluded = excluded_roots((scope or {}).get("excluded"))
    out = {}
    for f in findings:
        if f.get("status") == "false-positive":
            continue
        bad = sorted({p for p in map(loc_path, f.get("location") or []) if p and out_of_scope(p, paths, excluded)})
        if bad:
            out[f.get("id")] = bad
    return out


def text_parts(text):
    """(report words, trail words) from report-text.json. Reads the current shape (top-level report fields and
    a "trail" object) and the older one ("client" and "internal")."""
    obj = lambda x: x if isinstance(x, dict) else {}  # noqa: E731  (a wrong shape is check_report's to report)
    text = obj(text)
    old_c, old_i = obj(text.get("client")), obj(text.get("internal"))
    legacy = "client" in text or "internal" in text  # there a top-level "language" was the project's, not the report's
    rep = {k: v for k, v in text.items() if k not in ("client", "internal", "trail") and not (legacy and k == "language")}
    for k, v in old_c.items():
        rep.setdefault(k, v)
    if old_c.get("language"):  # the older shape's client report language
        rep["language"] = old_c["language"]
    for k in ("verdict", "verify"):
        if k in old_i:
            rep.setdefault(k, old_i[k])
    trail = dict(obj(text.get("trail")))
    for k in ("threatModel", "appendices", "gaps"):
        if k in old_i:
            trail.setdefault(k, old_i[k])
    if old_i.get("limitations"):
        trail.setdefault("notes", old_i["limitations"])
    return rep, trail
