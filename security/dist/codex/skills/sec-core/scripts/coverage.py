#!/usr/bin/env python3
"""File inventory, sharding plan and coverage summary for sec-audit.

Usage:
  python3 coverage.py inventory <project-root> [--scope PATH ...] [--exclude PATH ...] [--include PATH ...]
                      [--out DIR] [--single-max N] [--shard-max N] [--max-shards N] [--max-agents N]
                      [--select SHARD ...]
  python3 coverage.py report [security-audit-dir] [--threshold PCT] [--round N]

inventory
  Lists the source files in scope (non-blank line counts), leaving out tests, vendored,
  generated and minified code, and counts them per reason. Files named directly in
  --scope or --include are kept whatever their type (AndroidManifest.xml, Info.plist,
  manifest.json are also kept when found); other non-source files count as non-source. Dependency and build-output
  directories (node_modules, vendor, target, dist, ...) and hidden directories are not
  walked; each is listed in skippedDirs. --include keeps a path that would be left out
  or skipped; --exclude prunes a path (listed in skippedDirs as excluded).
  When the scope has more lines than --single-max (default 15000) it splits it into
  shards of at most --shard-max lines (default 15000) along module and directory
  boundaries, keeping a directory's files together where it can. Each shard gets a
  risk score (security-sensitive path names plus entry-point markers, summed); when
  there are more shards than --max-shards (default 6), the highest-risk ones are
  marked selected (or the ids given with --select) and the plan is flagged overCap.
  --max-agents (default 24) is the perspective sub-agent budget for the whole audit; the
  plan reports how many that leaves per audited shard (at most 6) and warns below 3.
  Directories named like shared code
  (auth, common, middleware, ...) are listed as read-only context for every shard.
  Writes <out>/inventory.json (default security-audit/coverage/) and prints the plan.

report
  Reads <dir>/coverage/inventory.json and every <dir>/coverage/returns/*.json, one per
  sub-agent:
    {"agent": "S1-access-control", "shard": "S1",
     "files": {"src/a.py": "read" | "entry-only" | "not-read", ...},
     "entryPoints": {"E3": "reviewed" | "not-reviewed", ...}}
  A file takes the best status any return gives it (read > entry-only > not-read); a
  file no return names is not-read, or not-selected when its shard was not selected over
  the shard cap (reported apart, never put on the backfill list). Entry points are
  counted against threatModel.entryPoints in <dir>/findings/_meta.json: each line's E<n>
  id (after any bullet or backtick); a line without one counts as not reviewed. With no
  entryPoints there, the ids the returns name are used. Coverage is met when read lines
  reach --threshold percent (default 95) of the lines in the audited shards and every
  entry point is reviewed; allShardsAudited says whether any shard was left out. Prints the summary and the backfill list (files grouped by
  directory, entry points not reviewed), writes <dir>/coverage/summary.json, and sets
  `coverage` and `scope.sharded` in <dir>/findings/_meta.json when that file exists,
  so assemble_findings.py carries them into findings.json.
"""

import argparse
import fnmatch
import glob
import json
import os
import re
import sys

SOURCE_EXT = {
    ".py": "python", ".js": "javascript", ".jsx": "javascript", ".mjs": "javascript", ".cjs": "javascript",
    ".ts": "typescript", ".tsx": "typescript", ".vue": "vue", ".svelte": "svelte",
    ".java": "java", ".kt": "kotlin", ".kts": "kotlin", ".scala": "scala", ".groovy": "groovy",
    ".go": "go", ".rs": "rust", ".c": "c", ".h": "c", ".cc": "cpp", ".cpp": "cpp", ".hpp": "cpp",
    ".cs": "csharp", ".php": "php", ".rb": "ruby", ".erb": "ruby", ".swift": "swift", ".m": "objc",
    ".dart": "dart", ".ex": "elixir", ".exs": "elixir", ".sol": "solidity", ".vy": "vyper",
    ".move": "move", ".fc": "func", ".func": "func", ".tact": "tact", ".tolk": "tolk",
    ".cairo": "cairo", ".sql": "sql", ".graphql": "graphql", ".gql": "graphql", ".proto": "proto",
    ".html": "html", ".twig": "template", ".jinja": "template", ".j2": "template", ".hbs": "template",
    ".ejs": "template", ".cshtml": "template", ".razor": "template", ".sh": "shell",
}
# Directories never walked (dependencies and build output). Each one skipped is listed in
# inventory.json skippedDirs so the auditor can bring it back with --include.
SKIP_DIRS = {
    "node_modules", "vendor", "third_party", "third-party", "bower_components", "target", "dist",
    ".next", ".nuxt", ".svelte-kit", "venv", ".venv", "__pycache__", ".tox", ".mypy_cache",
    ".pytest_cache", "Pods", ".gradle", "security-audit", "typechain", "typechain-types",
}
TEST_DIRS = {"test", "tests", "__tests__", "spec", "specs", "testdata", "test-data", "fixtures",
             "__mocks__", "mocks", "e2e", "cypress", "playwright", "testing", "benchmarks", "bench"}
TEST_FILES = ("*_test.go", "*.test.*", "*.spec.*", "test_*.py", "*_test.py", "*Test.java", "*Tests.java",
              "*Test.kt", "*Tests.cs", "*Test.cs", "*_spec.rb", "*_test.rs", "*.t.sol", "*_tests.move")
GENERATED_FILES = ("*.min.js", "*.min.css", "*.pb.go", "*_pb2.py", "*_pb2_grpc.py", "*.g.dart",
                   "*.generated.*", "*.gen.*", "*.d.ts", "*.bundle.js", "*.chunk.js")
VENDOR_IN_ASSETS = {"plugins", "plugin", "lib", "libs", "vendor", "vendors", "third", "thirdparty"}
ASSET_DIRS = {"static", "public", "assets", "wwwroot", "resources"}
GENERATED_MARK = re.compile(r"(code generated|auto-?generated|do not edit|@generated)", re.I)
MANIFESTS = ("pom.xml", "build.gradle", "build.gradle.kts", "go.mod", "package.json", "Cargo.toml",
             "Move.toml", "pyproject.toml", "setup.py", "composer.json", "Gemfile", "Scarb.toml",
             "foundry.toml", "Anchor.toml", "mix.exs", "pubspec.yaml")
SHARED_NAMES = {"common", "commons", "shared", "core", "util", "utils", "lib", "libs", "middleware",
                "middlewares", "auth", "security", "config", "base", "framework", "interceptor",
                "interceptors", "filter", "filters", "guards", "helpers"}
RISK_PATH = re.compile(
    r"auth|login|logout|session|token|jwt|oauth|sso|saml|password|passwd|admin|permission|role|acl|rbac|"
    r"tenant|pay|billing|wallet|transfer|withdraw|deposit|vault|upload|download|file|export|import|"
    r"exec|shell|command|template|render|sql|query|crypto|sign|secret|key|webhook|callback|proxy|"
    r"oracle|price|liquidat|bridge|govern|upgrade|mint|burn|stake|reward", re.I)
ENTRY_MARK = re.compile(
    r"@(Get|Post|Put|Delete|Patch|Request)Mapping|@(Rest)?Controller|\[Http(Get|Post|Put|Delete|Patch)|"
    r"\[Route\(|@app\.(route|get|post|put|delete|patch)|@router\.|@(api_view|action)\b|urlpatterns|"
    r"\b(router|app|server)\.(get|post|put|delete|patch|all|use|route)\(|\bpath\(|re_path\(|"
    r"@(Query|Mutation|Resolver|Subscription)\b|@(Get|Post|Put|Delete|Patch)\(|"
    r"\bfunction\s+\w+\s*\([^)]*\)\s*(external|public)\b|#\[program\]|#\[instruction|pub fn \w+\(ctx|"
    r"\bpublic\s+(entry\s+)?fun\b|\bentry\s+fun\b|#\[contractimpl\]|\brecv_internal\b|\breceive\(|"
    r"\bon_bounce\b|HandleFunc|\.Handle\(|@Scheduled|@KafkaListener|@RabbitListener|@EventPattern|"
    r"\bdef (get|post|put|patch|delete)\(self")
# Configuration files that carry security decisions; kept as source when found
CONFIG_FILES = {
    "AndroidManifest.xml": "android-manifest", "Info.plist": "ios-plist", "manifest.json": "extension-manifest",
    "network_security_config.xml": "android-config", "web.config": "iis-config", "nginx.conf": "nginx",
    "Dockerfile": "dockerfile", "docker-compose.yml": "compose", "docker-compose.yaml": "compose",
}
STATUS_RANK = {"read": 2, "entry-only": 1, "not-read": 0}


def fail(msg):
    sys.exit(f"coverage: {msg}")


def load(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        fail(f"cannot read {path}: {e}")


def dump(obj, path):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)


def matches(name, patterns):
    return any(fnmatch.fnmatch(name, p) for p in patterns)


def classify(rel, text):
    """Return the reason a file is left out, or None when it is in-scope source."""
    parts = rel.split("/")
    name = parts[-1]
    if any(p.lower() in TEST_DIRS for p in parts[:-1]) or matches(name, TEST_FILES):
        return "test"
    lower = [p.lower() for p in parts[:-1]]
    if any(a in ASSET_DIRS for a in lower) and any(v in VENDOR_IN_ASSETS for v in lower):
        return "vendored"
    lines = text.splitlines()
    if matches(name, GENERATED_FILES) or GENERATED_MARK.search("\n".join(lines[:5])):
        return "generated"
    if lines and len(text) / len(lines) > 300:
        return "minified"
    return None


def under(rel, paths):
    return any(rel == p or rel.startswith(p + "/") or p == "." for p in paths)


def scan(root, scope, exclude, include=()):
    root = os.path.abspath(root)
    excl = [os.path.normpath(e).strip("/") for e in exclude]
    incl = [os.path.normpath(i).strip("/") for i in include]
    files, left_out, skipped = [], {}, []
    seen = set()
    # files named directly in --scope or --include are audited whatever their type
    named = {os.path.normpath(x).strip("/") for x in list(scope) + list(include)
             if os.path.isfile(os.path.join(root, x))}
    incl_files = [i for i in incl if i in named]
    for s in list(scope or ["."]) + [i for i in incl if not under(i, [os.path.normpath(x).strip("/") for x in scope or ["."]])]:
        start = os.path.join(root, s)
        if not os.path.exists(start):
            fail(f"scope path not found: {s}")
        walker = [(os.path.dirname(start), [], [os.path.basename(start)])] if os.path.isfile(start) else os.walk(start)
        for d, dirs, names in walker:
            keep = []
            for x in sorted(dirs):
                rel_d = os.path.relpath(os.path.join(d, x), root).replace(os.sep, "/")
                if under(rel_d, excl) and not any(i.startswith(rel_d + "/") for i in incl):
                    skipped.append({"path": rel_d, "reason": "excluded"})
                elif (x in SKIP_DIRS or x.startswith(".")) and not under(rel_d, incl) \
                        and not any(i.startswith(rel_d + "/") for i in incl):
                    if x not in (".git", ".hg", ".svn"):
                        skipped.append({"path": rel_d, "reason": "dependency or build output" if x in SKIP_DIRS else "hidden"})
                else:
                    keep.append(x)
            dirs[:] = keep
            for n in sorted(names):
                full = os.path.join(d, n)
                rel = os.path.relpath(full, root).replace(os.sep, "/")
                if rel in seen:
                    continue
                seen.add(rel)
                if under(rel, excl) and not under(rel, incl):
                    continue
                explicit = rel in named or under(rel, incl_files)
                lang = SOURCE_EXT.get(os.path.splitext(n)[1].lower()) or (
                    CONFIG_FILES.get(n) or ("other" if explicit else None))
                if not lang:
                    left_out["non-source"] = left_out.get("non-source", 0) + 1
                    continue
                try:
                    with open(full, encoding="utf-8", errors="replace") as f:
                        text = f.read()
                except OSError:
                    continue
                reason = None if explicit or under(rel, incl) else classify(rel, text)
                if reason:
                    left_out[reason] = left_out.get(reason, 0) + 1
                    continue
                lines = sum(1 for line in text.splitlines() if line.strip())
                if lines == 0:
                    continue
                entries = len(ENTRY_MARK.findall(text))
                risk = (3 if RISK_PATH.search(rel) else 0) + entries
                files.append({"path": rel, "lines": lines, "lang": lang, "entryMarkers": entries, "risk": risk})
    if skipped:
        left_out["skippedDirs"] = len(skipped)
    return root, files, left_out, skipped


def module_of(root, rel, cache):
    """Nearest ancestor directory (relative, '' for root) holding a build manifest."""
    d = os.path.dirname(rel)
    while True:
        if d not in cache:
            cache[d] = any(os.path.exists(os.path.join(root, d, m)) for m in MANIFESTS)
        if cache[d] or not d:
            return d
        d = os.path.dirname(d)


def split_group(prefix, files, limit):
    """Split files under prefix into groups of at most limit lines, by subdirectory."""
    total = sum(f["lines"] for f in files)
    if total <= limit:
        return [(prefix, files)]
    here, children = [], {}
    for f in files:
        rest = f["path"][len(prefix) + 1:] if prefix else f["path"]
        if "/" in rest:
            children.setdefault(rest.split("/", 1)[0], []).append(f)
        else:
            here.append(f)
    if not children:
        groups, cur, n = [], [], 0
        for f in here:
            if cur and n + f["lines"] > limit:
                groups.append((prefix, cur))
                cur, n = [], 0
            cur.append(f)
            n += f["lines"]
        return groups + [(prefix, cur)] if cur else groups
    out = split_group(prefix, here, limit) if here else []
    for c in sorted(children):
        out += split_group(f"{prefix}/{c}" if prefix else c, children[c], limit)
    return out


def plan(root, files, single_max, shard_max, max_shards, select=None):
    total = sum(f["lines"] for f in files)
    cache, by_module = {}, {}
    for f in files:
        by_module.setdefault(module_of(root, f["path"], cache), []).append(f)
    shared = sorted({
        "/".join(f["path"].split("/")[:i + 1])
        for f in files
        for i, p in enumerate(f["path"].split("/")[:-1])
        if p.lower() in SHARED_NAMES
    })
    shared = [s for s in shared if not any(s != o and s.startswith(o + "/") for o in shared)]
    if total <= single_max:
        groups = [("", files)]
    else:
        groups = []
        for m in sorted(by_module):
            groups += split_group(m, by_module[m], shard_max)
    shards, cur, n = [], [], 0
    for g in groups:
        g_lines = sum(f["lines"] for f in g[1])
        if cur and n + g_lines > shard_max:
            shards.append(cur)
            cur, n = [], 0
        cur.append(g)
        n += g_lines
    if cur:
        shards.append(cur)
    out = []
    for i, s in enumerate(shards, 1):
        sfiles = [f for _, fs in s for f in fs]
        lines = sum(f["lines"] for f in sfiles)
        risk = sum(f["risk"] for f in sfiles)
        sid = f"S{i}"
        for f in sfiles:
            f["shard"] = sid
        out.append({
            "id": sid,
            "paths": sorted({p or "." for p, _ in s}),
            "files": len(sfiles),
            "lines": lines,
            "entryFiles": sum(1 for f in sfiles if f["entryMarkers"]),
            "risk": risk,
            "riskPerKLine": round(1000 * risk / lines, 1) if lines else 0,
        })
    ranked = sorted(out, key=lambda s: (-s["risk"], s["id"]))
    for rank, s in enumerate(ranked, 1):
        s["riskRank"] = rank
        s["selected"] = s["id"] in select if select else rank <= max_shards
    return out, shared


def cmd_inventory(a):
    root, files, left_out, skipped = scan(a.root, a.scope, a.exclude, a.include)
    if not files:
        fail("no source files found in scope")
    shards, shared = plan(root, files, a.single_max, a.shard_max, a.max_shards, a.select)
    unknown = set(a.select or []) - {s["id"] for s in shards}
    if unknown:
        fail(f"--select names shards that do not exist: {', '.join(sorted(unknown))}")
    total = sum(f["lines"] for f in files)
    audited = sum(1 for s in shards if s["selected"])
    per_shard = round(min(6, a.max_agents / audited), 1)
    inv = {
        "root": root,
        "scope": a.scope or ["."],
        "exclude": a.exclude,
        "limits": {"singleMax": a.single_max, "shardMax": a.shard_max, "maxShards": a.max_shards,
                   "maxAgents": a.max_agents},
        "agentsPerShard": per_shard,
        "totals": {"files": len(files), "lines": total, "entryFiles": sum(1 for f in files if f["entryMarkers"])},
        "leftOut": left_out,
        "skippedDirs": skipped,
        "sharded": len(shards) > 1,
        "overCap": len(shards) > a.max_shards,
        "shards": shards,
        "sharedContext": shared,
        "files": files,
    }
    out = os.path.join(a.out, "inventory.json")
    dump(inv, out)
    print(f"{len(files)} source files, {total} lines in scope; left out: "
          + (", ".join(f"{k} {v}" for k, v in sorted(left_out.items())) or "none"))
    if inv["sharded"]:
        print(f"{len(shards)} shards (limit {a.max_shards})" + ("  OVER CAP" if inv["overCap"] else ""))
        print(f"perspective sub-agents: {a.max_agents} for {audited} audited shards, "
              f"{per_shard} per shard (at most 6)")
        if per_shard < 3:
            print(f"warning: fewer than 3 perspectives per shard; raise --max-agents to about "
                  f"{4 * audited} (4 per shard) or audit fewer shards per run")
        for s in shards:
            mark = "" if s["selected"] else "  (not selected)"
            print(f"  {s['id']}: {s['lines']} lines, {s['files']} files, {s['entryFiles']} entry files, "
                  f"risk rank {s['riskRank']}{mark}  {', '.join(s['paths'][:6])}"
                  + (" ..." if len(s["paths"]) > 6 else ""))
    else:
        print("single shard")
    if skipped:
        print(f"skipped directories ({len(skipped)}, listed in skippedDirs): "
              + ", ".join(x["path"] for x in skipped[:15]) + (" ..." if len(skipped) > 15 else ""))
    if shared:
        print("shared context: " + ", ".join(shared[:12]) + (" ..." if len(shared) > 12 else ""))
    print(f"wrote {out}")


ENTRY_ID = re.compile(r"[\s\-*`>#\[(|]*(E\d+)\b")


def entry_ids(lines):
    """E<n> ids of threatModel.entryPoints; a line without one counts as an entry point
    that no return can review (id "unnumbered:<line number>")."""
    ids, unnumbered = [], []
    for i, line in enumerate(lines or [], 1):
        m = ENTRY_ID.match(str(line))
        if m:
            ids.append(m.group(1))
        else:
            ids.append(f"unnumbered:{i}")
            unnumbered.append(str(line))
    return ids, unnumbered


def cmd_report(a):
    cov = os.path.join(a.dir, "coverage")
    inv = load(os.path.join(cov, "inventory.json"))
    returns = [(p, load(p)) for p in sorted(glob.glob(os.path.join(cov, "returns", "*.json")))]
    known = {f["path"]: f for f in inv["files"]}
    status, by = {p: "not-read" for p in known}, {p: [] for p in known}
    unknown = set()
    reviewed, named_entries = set(), set()
    for path, r in returns:
        agent = r.get("agent") or os.path.splitext(os.path.basename(path))[0]
        for fp, st in (r.get("files") or {}).items():
            fp = fp[2:] if fp.startswith("./") else fp
            if st not in STATUS_RANK:
                fail(f"{path}: status for {fp} must be one of {sorted(STATUS_RANK)}, got {st!r}")
            if fp not in known:
                unknown.add(fp)
                continue
            if STATUS_RANK[st] > STATUS_RANK[status[fp]]:
                status[fp] = st
            if st != "not-read":
                by[fp].append(agent)
        for eid, st in (r.get("entryPoints") or {}).items():
            m = ENTRY_ID.match(eid)
            eid = m.group(1) if m else eid.strip()
            named_entries.add(eid)
            if st == "reviewed":
                reviewed.add(eid)
    meta_path = os.path.join(a.dir, "findings", "_meta.json")
    meta = load(meta_path) if os.path.exists(meta_path) else None
    listed = ((meta or {}).get("threatModel") or {}).get("entryPoints")
    if listed:
        all_entries, unnumbered = entry_ids(listed)
        extra = sorted(named_entries - set(all_entries))
    else:
        all_entries, unnumbered, extra = sorted(named_entries), [], []
    skipped = {s["id"] for s in inv["shards"] if not s.get("selected", True)}
    for p in status:
        if status[p] == "not-read" and known[p].get("shard") in skipped:
            status[p] = "not-selected"
    count = {k: sum(1 for s in status.values() if s == k) for k in list(STATUS_RANK) + ["not-selected"]}
    count["notSelected"] = count.pop("not-selected")
    total_lines = sum(f["lines"] for f in known.values()) or 1
    audited_lines = sum(f["lines"] for f in known.values() if f.get("shard") not in skipped) or 1
    read_lines = sum(known[p]["lines"] for p, s in status.items() if s == "read")
    audited_read = sum(known[p]["lines"] for p, s in status.items()
                       if s == "read" and known[p].get("shard") not in skipped)
    pct = round(100 * read_lines / total_lines, 1)
    audited_pct = round(100 * audited_read / audited_lines, 1)
    missing_entries = [e for e in all_entries if e not in reviewed]
    entry_pct = round(100 * (len(all_entries) - len(missing_entries)) / len(all_entries), 1) if all_entries else None
    # met is judged on the shards chosen for audit; unselected shards are reported apart
    met = audited_pct >= a.threshold and not missing_entries
    backfill = {}
    for p, s in sorted(status.items()):
        if s != "read" and known[p].get("shard") not in skipped:
            d = os.path.dirname(p) or "."
            b = backfill.setdefault(d, {"dir": d, "files": [], "lines": 0, "shard": known[p].get("shard")})
            b["files"].append({"path": p, "status": s, "lines": known[p]["lines"]})
            b["lines"] += known[p]["lines"]
    summary = {
        "threshold": a.threshold,
        "met": met,
        "backfillRounds": a.round,
        "files": {"total": len(known), "read": count["read"], "entryOnly": count["entry-only"],
                  "notRead": count["not-read"], "notSelected": count["notSelected"], "lines": total_lines, "readLines": read_lines,
                  "lineWeightedPct": pct, "auditedLines": audited_lines, "auditedPct": audited_pct},
        "entryPoints": {"total": len(all_entries), "reviewed": len(all_entries) - len(missing_entries),
                        "pct": entry_pct, "notReviewed": missing_entries, "unnumbered": unnumbered},
        "shards": [{k: s[k] for k in ("id", "paths", "files", "lines", "riskRank", "selected")}
                   for s in inv["shards"]],
        "sharded": inv["sharded"],
        "allShardsAudited": not skipped,
        "returns": len(returns),
        "uncovered": [{"path": p, "status": status[p], "lines": known[p]["lines"]}
                      for p in sorted(known) if status[p] != "read"],
        "backfill": sorted(backfill.values(), key=lambda b: -b["lines"]),
        "fileTable": [{"path": p, "lines": known[p]["lines"], "shard": known[p].get("shard"),
                       "status": status[p], "by": sorted(set(by[p]))} for p in sorted(known)],
        "unknownPaths": sorted(unknown),
    }
    dump(summary, os.path.join(cov, "summary.json"))
    if meta is not None:
        meta["coverage"] = {k: summary[k] for k in
                            ("threshold", "met", "allShardsAudited", "backfillRounds", "files", "entryPoints", "shards",
                             "uncovered")}
        meta.setdefault("scope", {})["sharded"] = inv["sharded"]
        dump(meta, meta_path)
    print(f"files: {count['read']}/{len(known)} read, {count['entry-only']} entry-only, {count['not-read']} not read"
          + (f", {count['notSelected']} in shards not selected" if count["notSelected"] else "") + "; "
          f"{audited_pct}% of {audited_lines} lines in audited shards read (threshold {a.threshold}%)"
          + (f"; {pct}% of all {total_lines} lines in scope" if skipped else ""))
    if all_entries:
        print(f"entry points: {len(all_entries) - len(missing_entries)}/{len(all_entries)} reviewed"
              + (f"; not reviewed: {', '.join(missing_entries)}" if missing_entries else ""))
    else:
        print("warning: no entry points listed (number them E1, E2, ... in threatModel.entryPoints); "
              "entry-point coverage not checked")
    if unnumbered:
        print(f"warning: {len(unnumbered)} threatModel.entryPoints lines have no E<n> id and count as not reviewed: "
              + "; ".join(u[:60] for u in unnumbered[:5]))
    if extra:
        print(f"warning: returns name entry ids not in threatModel.entryPoints: {', '.join(extra[:10])}")
    print("coverage met" if met else "coverage NOT met")
    if skipped:
        print(f"shards not audited (over the shard cap): {', '.join(sorted(skipped))}; report them under Limitations")
    if not met and backfill:
        print("backfill (largest first):")
        for b in summary["backfill"][:30]:
            print(f"  {b['dir']} [{b['shard']}]: {len(b['files'])} files, {b['lines']} lines")
    if unknown:
        print(f"warning: {len(unknown)} returned paths are not in the inventory: {', '.join(sorted(unknown)[:10])}")
    print(f"wrote {os.path.join(cov, 'summary.json')}" + (f" and coverage in {meta_path}" if meta is not None else ""))


def main():
    ap = argparse.ArgumentParser(description="sec-audit file inventory, sharding and coverage")
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("inventory")
    i.add_argument("root")
    i.add_argument("--scope", nargs="*", default=[])
    i.add_argument("--exclude", nargs="*", default=[])
    i.add_argument("--include", nargs="*", default=[],
                   help="paths kept even when they look like tests, generated, vendored or build output")
    i.add_argument("--out", default="security-audit/coverage")
    i.add_argument("--single-max", type=int, default=15000)
    i.add_argument("--shard-max", type=int, default=15000)
    i.add_argument("--max-shards", type=int, default=6)
    i.add_argument("--max-agents", type=int, default=24,
                   help="perspective sub-agents for the whole audit (thorough mode doubles it)")
    i.add_argument("--select", nargs="*", default=[], help="shard ids to audit, overriding the risk ranking")
    r = sub.add_parser("report")
    r.add_argument("dir", nargs="?", default="security-audit")
    r.add_argument("--threshold", type=float, default=95.0)
    r.add_argument("--round", type=int, default=0)
    a = ap.parse_args()
    cmd_inventory(a) if a.cmd == "inventory" else cmd_report(a)


if __name__ == "__main__":
    main()
