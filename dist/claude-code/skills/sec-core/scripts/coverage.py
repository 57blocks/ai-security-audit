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
  Files above --file-max (default 3000) non-blank lines are cut into slices of about equal
  size, each ending before a definition starts; a slice is named "<path>#L<start>-<end>"
  (physical lines) and listed under the file's "slices". Each shard's files and slices are
  packed in path order into readGroups of at most --read-max lines (default 6000): one
  perspective sub-agent owns each group and reads it in full; the others trace into it.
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
     "entryPoints": {"E3": "reviewed" | "not-reviewed", ...},
     "candidates": {"1": "src/a.py:42 one line", ...}}
  Every return lists the candidates its sub-agent reported, numbered ({} when none).
  check_report.py requires each one, as <agent>#<number>, in a ledger.md row with an
  outcome; returns without the list are named in candidates.returnsWithout.
  A return may name a slice id instead of a path; a path names every slice of its file. A
  file is read when all its slices are, and read lines are counted per slice. Units still
  unread are packed into backfillGroups of at most --read-max lines, one per backfill
  sub-agent.
  A perspective's return carries "owns": [<read group ids>] (an empty list when it owns
  none). The report lists groups no return owns, groups with more than one owner, and the
  lines each owner marked read outside its own groups (outsideOwnedLines): the other
  perspectives trace into a group, they do not read it again. Returns without "owns"
  (Step 3b, backfill) are not counted; when no return has it, ownership is reported as
  not recorded. "secondRead": [<read group ids>] names groups a perspective read in full
  on purpose as their second reader; those lines are not counted as outside its own groups,
  and the report lists the second readers per group.
  A backfill sub-agent's return also carries "round": <n> (1 or 2); firstPassPct is the
  share of audited lines read in full by returns without one, and backfillOnlyLines the
  lines that only backfill returns read in full.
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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from report_common import CI_HIDDEN_DIRS, SkippedFile, UnsafeOutput, candidate_refs, open_output, planted_links, read_project_bytes  # noqa: E402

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
# CI, build and deployment configuration: small files with high-risk decisions (secrets, signing, who can
# trigger a release, what ships). They are kept as source and put in their own read group per shard
# (`<shard>-C1`), which is read in full at every scan level, focused included (field reports: CI that
# decoded signing keys for PR builds, orphan pipeline templates, release-only switches were missed when
# focused left these files out). Patterns match the path relative to the project root.
PIPELINE_FILES = (
    ".github/workflows/*.yml", ".github/workflows/*.yaml", ".github/actions/*action.yml",
    ".github/actions/*action.yaml", ".gitlab-ci.yml", ".gitlab/*.yml", ".gitlab/*.yaml",
    "*azure-pipelines*.yml", "*azure-pipelines*.yaml", ".azure-pipelines/*", ".azuredevops/*.yml",
    "*pipelines/*.yml", "*pipelines/*.yaml", "ci/*.yml", "ci/*.yaml", "*Jenkinsfile*", "*codemagic.yaml",
    "*codemagic.yml", "*bitrise.yml", ".circleci/*.yml", ".buildkite/*.yml", "*cloudbuild*.yaml",
    "*cloudbuild*.yml", "*buildspec*.yml", "bitbucket-pipelines.yml", ".travis.yml", "appveyor.yml",
    ".drone.yml",
)
BUILD_FILES = ("*.gradle", "*.gradle.kts", "*.versions.toml", "gradle.properties", "*.xcconfig", "*.entitlements", "Podfile", "Fastfile", "Appfile", "Matchfile",
               "exportOptions*.plist", "Makefile", "*.csproj", "Directory.Build.props")
DEPLOY_FILES = ("Dockerfile*", "*.dockerfile", "docker-compose*.yml", "docker-compose*.yaml", "*.tf",
                "serverless.yml", "serverless.yaml", "app.yaml", "firebase.json", "firestore.rules",
                "storage.rules", "database.rules.json", "*.rules", "vercel.json", "netlify.toml", "Procfile",
                "fly.toml", "render.yaml", "kustomization.yaml", "kustomization.yml",
                "k8s/*.yaml", "k8s/*.yml", "deploy/*.yaml", "deploy/*.yml", "helm/*.yaml", "charts/*.yaml")
# Hidden directories that hold CI configuration: walked instead of skipped
CONFIG_KINDS = {"pipeline", "build-config", "deploy-config", "android-manifest", "ios-plist", "android-config",
                "extension-manifest", "iis-config", "nginx", "dockerfile", "compose"}
STATUS_RANK = {"read": 2, "entry-only": 1, "not-read": 0}
ITEM_STATUS = {"candidate": 2, "clear": 2, "not-reached": 0}


def config_kind(rel, name):
    """pipeline / build-config / deploy-config for CI, build and deployment files, else None."""
    # .yml and .yaml are the same thing: a pattern for one covers the other
    other = {".yml": ".yaml", ".yaml": ".yml"}.get(os.path.splitext(name)[1].lower())
    names = [(rel, name)] + ([(os.path.splitext(rel)[0] + other, os.path.splitext(name)[0] + other)] if other else [])
    if any(matches(r, PIPELINE_FILES) for r, _ in names):
        return "pipeline"
    if any(matches(n, BUILD_FILES) for _, n in names):
        return "build-config"
    if any(matches(n, DEPLOY_FILES) or matches(r, DEPLOY_FILES) for r, n in names):
        return "deploy-config"
    return None


def fail(msg):
    sys.exit(f"coverage: {msg}")


def load(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        fail(f"cannot read {path}: {e}")


def dump(obj, path):
    try:
        f = open_output(path)
    except UnsafeOutput as e:
        fail(str(e))
    with f:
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
                elif (x in SKIP_DIRS or (x.startswith(".") and x not in CI_HIDDEN_DIRS)) and not under(rel_d, incl) \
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
                kind = config_kind(rel, n)
                lang = kind or SOURCE_EXT.get(os.path.splitext(n)[1].lower()) or (
                    CONFIG_FILES.get(n) or ("other" if explicit else None))
                if not lang:
                    left_out["non-source"] = left_out.get("non-source", 0) + 1
                    continue
                try:
                    text = read_project_bytes(full, root).decode("utf-8", errors="replace")
                except SkippedFile:
                    left_out["unsafe or oversized (link out of the project, device, over 5 MB)"] = \
                        left_out.get("unsafe or oversized (link out of the project, device, over 5 MB)", 0) + 1
                    continue
                except OSError:
                    continue
                reason = None if explicit or under(rel, incl) else classify(rel, text)
                # configuration is kept even when it looks generated or minified, but not in tests or vendored code
                if kind and reason in ("generated", "minified"):
                    reason = None
                if reason:
                    left_out[reason] = left_out.get(reason, 0) + 1
                    continue
                lines = sum(1 for line in text.splitlines() if line.strip())
                if lines == 0:
                    continue
                entries = len(ENTRY_MARK.findall(text))
                risk = (3 if RISK_PATH.search(rel) else 0) + entries
                rec = {"path": rel, "lines": lines, "lang": lang, "entryMarkers": entries, "risk": risk}
                if lang in CONFIG_KINDS:
                    rec["config"] = True
                files.append(rec)
    if skipped:
        left_out["skippedDirs"] = len(skipped)
    return root, files, left_out, skipped


# A line that starts a top-level or member definition: where a large file is cut into slices
DEF_START = re.compile(
    r"^(?:\t|\s{0,4})(?:@\w|(?:export\s+)?(?:default\s+)?(?:async\s+)?(?:public|private|protected|internal|static|"
    r"abstract|override|def|function|class|interface|enum|struct|trait|impl|func|fn|pub|contract|library|modifier|"
    r"module|entry|fun|type)\b|async\s+[A-Za-z_$][\w$]*\s*[(<]|(?!(?:if|for|while|switch|catch|return|else|do|try|with|await|new)\b)"
    r"(?:async\s+)?[A-Za-z_$][\w$]*\s*(?:<[^>]*>)?\([^;]*\)\s*(?::[^={;]+)?\{\s*$)")
# Comment and decorator lines just above a definition go with it
LEAD_IN = re.compile(r"^\s*(?:/\*|\*|//|#|@)")


def slice_file(root, rel, file_max):
    """Cut a file of more than file_max non-blank lines into slices of about equal size,
    each ending just before a definition starts. Returns [] when no cut is needed."""
    phys = read_project_bytes(os.path.join(root, rel), root).decode("utf-8", errors="replace").splitlines()
    nonblank = sum(1 for x in phys if x.strip())
    parts = -(-nonblank // file_max)
    if parts < 2:
        return []
    target = -(-nonblank // parts)
    cuts, acc, i, floor = [], 0, 0, 0
    while i < len(phys):
        acc += 1 if phys[i].strip() else 0
        i += 1
        if acc >= target and len(cuts) < parts - 1:
            # cut at the next definition within 400 lines, preferring the shallowest indent
            # (top-level or class member); the lines before it stay in this slice
            window = [k for k in range(i, min(i + 400, len(phys))) if DEF_START.match(phys[k])]
            if window:
                depth = min(len(phys[k]) - len(phys[k].lstrip()) for k in window)
                j = next(k for k in window if len(phys[k]) - len(phys[k].lstrip()) == depth)
                while j > floor + 1 and LEAD_IN.match(phys[j - 1]):
                    j -= 1
            else:
                j = i
            cuts.append(j)
            i, acc, floor = j, 0, j
    bounds = [0] + cuts + [len(phys)]
    out = []
    for a, b in zip(bounds, bounds[1:]):
        n = sum(1 for x in phys[a:b] if x.strip())
        if n:
            out.append({"id": f"{rel}#L{a + 1}-{b}", "start": a + 1, "end": b, "lines": n})
    return out


def _pack(files, read_max):
    groups, cur, n = [], [], 0
    for f in sorted(files, key=lambda f: f["path"]):
        for u in f.get("slices") or [{"id": f["path"], "lines": f["lines"]}]:
            if cur and n + u["lines"] > read_max:
                groups.append((cur, n))
                cur, n = [], 0
            cur.append(u["id"])
            n += u["lines"]
    if cur:
        groups.append((cur, n))
    return groups


def read_groups(shard_id, files, read_max):
    """Pack a shard's reading units (whole files, or slices) in path order into groups of
    at most read_max lines; each group is read in full by one sub-agent. CI, build and deployment
    configuration goes into its own groups (`<shard>-C<n>`, `config: true`), read in full at every level."""
    code = [f for f in files if not f.get("config")]
    conf = [f for f in files if f.get("config")]
    out = [{"id": f"{shard_id}-R{i}", "lines": n, "units": g} for i, (g, n) in enumerate(_pack(code, read_max), 1)]
    out += [{"id": f"{shard_id}-C{i}", "lines": n, "units": g, "config": True}
            for i, (g, n) in enumerate(_pack(conf, read_max), 1)]
    return out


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


# Rough cost model, fitted on two bench runs at 6 perspectives (web-12: 10k lines, $45;
# web-12-full: 39k lines, $107): a fixed part, a part per thousand lines read in full by their
# owner, and a part per thousand audited lines for each perspective that traces through them.
# Shown as a range; calibrate as runs accumulate.
COST_FIXED, COST_PER_KLINE_READ, COST_PER_KLINE_PERSPECTIVE, COST_SPREAD = 23.6, 0.94, 0.2, 0.4
LEVELS = ("focused", "full")


def level_plan(level, shards, files, a, per_shard):
    """What one scan level audits: the key shards read in full, the rest traced from their entry
    points (focused), or everything read in full (full); sub-agents and a cost range."""
    audited = [s for s in shards if s["selected"]]  # within the shard cap (or --select)
    if level == "full":
        key = audited
    elif a.focus:
        key = [s for s in audited if s["id"] in a.focus]
    else:
        # the highest-risk shards until they hold --focus-risk percent of the risk score
        total_risk = sum(s["risk"] for s in audited) or 1
        key, acc = [], 0
        for s in sorted(audited, key=lambda s: -s["risk"]):
            if key and acc >= a.focus_risk / 100 * total_risk:
                break
            key.append(s)
            acc += s["risk"]
    key_ids = {s["id"] for s in key}
    others = [s for s in audited if s["id"] not in key_ids]
    # Perspectives: up to 6 on a key shard, up to 3 (merged) on a traced one, within --max-agents
    other_p = min(3, per_shard)
    key_p = min(6, (a.max_agents - other_p * len(others)) / len(key)) if key else 0
    key_p = round(max(key_p, min(3, per_shard)), 1)
    lines = sum(s["lines"] for s in audited)
    full_lines = sum(s["lines"] for s in key)
    traced = lines - full_lines
    sharded = len(shards) > 1
    agents = round(len(key) * key_p + len(others) * other_p)
    agents += (len(audited) if sharded else 0) + 2  # reconnaissance per shard; PoC check and dismissal review
    agents += 2 + (1 if sharded else 0)  # Step 3b: critic, fresh-eyes sweep, tracer when sharded
    mid = (COST_FIXED + COST_PER_KLINE_READ * full_lines / 1000
           + COST_PER_KLINE_PERSPECTIVE * (key_p * full_lines + other_p * traced) / 1000)
    return {"keyShards": sorted(key_ids, key=lambda x: int(x[1:])),
            "tracedShards": [s["id"] for s in others], "lines": lines, "fullReadLines": full_lines,
            "tracedLines": traced, "perspectives": {"key": key_p, "traced": other_p if others else None},
            "subAgents": agents,
            "costUSD": [round(mid * (1 - COST_SPREAD)), round(mid * (1 + COST_SPREAD))], "costMid": round(mid)}


def cmd_inventory(a):
    # Runs before the audit writes anything: links committed under security-audit/ would make later writes, the
    # agent's own included, land outside the project
    links = planted_links(os.path.dirname(os.path.abspath(a.out)))
    if links:
        fail("symlinks in the audit directory, refusing to start (the audited repository may have committed them): "
             + ", ".join(links[:10]))
    root, files, left_out, skipped = scan(a.root, a.scope, a.exclude, a.include)
    if not files:
        fail("no source files found in scope")
    for f in files:
        if f["lines"] > a.file_max:
            f["slices"] = slice_file(root, f["path"], a.file_max)
    shards, shared = plan(root, files, a.single_max, a.shard_max, a.max_shards, a.select)
    # CI, build and deployment files are audited even when their shard is not selected: they move to the
    # configuration group of the highest-risk selected shard
    chosen_shards = sorted((s for s in shards if s["selected"]), key=lambda s: s["riskRank"])
    by_id = {s["id"]: s for s in shards}
    if chosen_shards:
        target = chosen_shards[0]
        for f in files:
            if f.get("config") and not by_id[f["shard"]]["selected"]:
                src = by_id[f["shard"]]
                src["files"] -= 1
                src["lines"] -= f["lines"]
                target["files"] += 1
                target["lines"] += f["lines"]
                target.setdefault("configFrom", []).append(f["path"])
                f["shard"] = target["id"]
    for s in shards:
        s["readGroups"] = read_groups(s["id"], [f for f in files if f["shard"] == s["id"]], a.read_max)
    unknown = set(a.select or []) - {s["id"] for s in shards}
    if unknown:
        fail(f"--select names shards that do not exist: {', '.join(sorted(unknown))}")
    total = sum(f["lines"] for f in files)
    audited = sum(1 for s in shards if s["selected"])
    per_shard = round(min(6, a.max_agents / audited), 1)
    unknown = set(a.focus or []) - {s["id"] for s in shards if s["selected"]}
    if unknown:
        fail(f"--focus names shards that are not audited: {', '.join(sorted(unknown))}")
    plans = {lv: level_plan(lv, shards, files, a, per_shard) for lv in LEVELS}
    full_mid = plans["full"]["costMid"] or 1
    for p in plans.values():
        p["relativeToFull"] = round(100 * p["costMid"] / full_mid)
    # Unattended default: full up to --single-max lines, focused above
    default_level = "full" if total <= a.single_max else "focused"
    if a.level:
        chosen = plans[a.level]
        for s in shards:
            key = s["id"] in chosen["keyShards"]
            s["key"] = key if s["selected"] else False
            s["perspectives"] = chosen["perspectives"]["key" if key else "traced"] if s["selected"] else 0
            for g in s["readGroups"]:
                # configuration groups are read in full at every level
                g["fullRead"] = s["selected"] and (key or bool(g.get("config")))
    inv_level = a.level
    inv = {
        "root": root,
        "scope": a.scope or ["."],
        "exclude": a.exclude,
        "limits": {"singleMax": a.single_max, "shardMax": a.shard_max, "maxShards": a.max_shards,
                   "maxAgents": a.max_agents, "readMax": a.read_max, "fileMax": a.file_max},
        "agentsPerShard": per_shard,
        "level": inv_level,
        "defaultLevel": default_level,
        "levels": plans,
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
                  f"{len(s['readGroups'])} read groups, risk rank {s['riskRank']}{mark}  {', '.join(s['paths'][:6])}"
                  + (" ..." if len(s["paths"]) > 6 else ""))
    else:
        print(f"single shard, {len(shards[0]['readGroups'])} read groups")
    sliced = [f for f in files if f.get("slices")]
    if sliced:
        print(f"{len(sliced)} files over {a.file_max} lines cut into slices: "
              + ", ".join(f"{f['path']} ({len(f['slices'])})" for f in sliced[:8]) + (" ..." if len(sliced) > 8 else ""))
    # Each read group has one owner that reads it in full, so a shard needs at least as
    # many perspectives as read groups
    def owned(s):  # groups that need an owner: all of them, or only the key shards' when focused;
        # a configuration group is small and may be owned on top of one code group, so it is not counted
        return [g for g in s["readGroups"] if g.get("fullRead", True) and not g.get("config")]
    need = sum(max(len(owned(s)), 3) for s in shards if s["selected"])
    short = [s["id"] for s in shards if s["selected"] and len(owned(s)) > min(6, s.get("perspectives") or per_shard)]
    if short:
        print(f"warning: shards {', '.join(short)} have more read groups than perspectives; raise --max-agents "
              f"to about {need}, or a perspective owns two groups ({2 * a.read_max} lines) and reads less closely")
    if skipped:
        print(f"skipped directories ({len(skipped)}, listed in skippedDirs): "
              + ", ".join(x["path"] for x in skipped[:15]) + (" ..." if len(skipped) > 15 else ""))
    if shared:
        print("shared context: " + ", ".join(shared[:12]) + (" ..." if len(shared) > 12 else ""))
    print("scan levels (cost is a rough estimate, about ±40%):")
    for lv in LEVELS:
        p = plans[lv]
        mark = "  <- chosen" if lv == a.level else ("  <- default when no one can answer" if not a.level and lv == default_level else "")
        traced = (f"; shards {', '.join(p['tracedShards'])} traced from every entry point "
                  f"({p['tracedLines']} lines, {p['perspectives']['traced']} perspectives each)") if p["tracedShards"] else ""
        print(f"  {lv:7}: shards {', '.join(p['keyShards'])} read in full ({p['fullReadLines']} lines, "
              f"{p['perspectives']['key']} perspectives each){traced}; about {p['subAgents']} sub-agents; "
              f"${p['costUSD'][0]}-{p['costUSD'][1]} ({p['relativeToFull']}% of full){mark}")
    if not a.level:
        print("no --level given: this is a plan only; rerun with --level focused|full (and --focus <shard ids> "
              "to change the key shards)")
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
    if a.read_max is None:
        a.read_max = (inv.get("limits") or {}).get("readMax", 6000)
    # Reading units: a whole file, or each slice of a file cut by --file-max
    units, unit_path = {}, {}
    for f in known.values():
        for u in f.get("slices") or [{"id": f["path"], "lines": f["lines"]}]:
            units[u["id"]] = u["lines"]
            unit_path[u["id"]] = f["path"]
    ustat, by = {u: "not-read" for u in units}, {p: [] for p in known}
    first_read = set()
    unknown = set()
    item_best, no_verdicts, odd_verdicts = {}, [], []
    candidate_ids, no_candidates = [], []
    # The item assignment written in Step 3 (coverage/items.json: {"<agent>": ["WEB-11", ...]}): an assigned
    # item that no return names at all is as unconcluded as one marked not-reached
    assigned_path = os.path.join(cov, "items.json")
    assigned = load(assigned_path) if os.path.exists(assigned_path) else None
    # Verdicts are kept per (perspective, item): one perspective's "clear" does not cover another's gap
    if isinstance(assigned, dict):
        for who, ids in assigned.items():
            for iid in ids or []:
                item_best.setdefault((str(who), str(iid)), "not-reached")
    reviewed, named_entries = set(), set()
    group_of = {u: g["id"] for s in inv["shards"] for g in s.get("readGroups") or [] for u in g["units"]}
    for f in known.values():  # a whole sliced file named by path belongs to its slices' groups
        for u in f.get("slices") or []:
            group_of.setdefault(f["path"], group_of.get(u["id"]))
    level = inv.get("level") or "full"
    # When focused, only the key shards' groups have owners and count toward file coverage
    full_groups = {g["id"] for s in inv["shards"] for g in s.get("readGroups") or [] if g.get("fullRead", True)}
    owners, outside, recorded = {g: [] for g in set(group_of.values()) if g and g in full_groups}, {}, False
    second_readers = {}
    for path, r in returns:
        agent = r.get("agent") or os.path.splitext(os.path.basename(path))[0]
        backfill_return = bool(r.get("round")) or r.get("shard") == "backfill"
        if "owns" in r and not backfill_return:
            recorded = True
            owns = set(r.get("owns") or [])
            for g in owns:
                if g not in group_of.values():
                    fail(f"{path}: owns {g}, which is not a read group in inventory.json")
                owners.setdefault(g, []).append(agent)
            # A deliberate second full reading of a high-risk group (sec-audit Step 3, "Second reading")
            second = set(r.get("secondRead") or []) - owns
            for g in second:
                if g not in group_of.values():
                    fail(f"{path}: secondRead {g}, which is not a read group in inventory.json")
                second_readers.setdefault(g, []).append(agent)
            extra = sum(units.get(k, known[k]["lines"] if k in known else 0)
                        for k, st in (r.get("files") or {}).items()
                        if st == "read" and group_of.get(k) and group_of.get(k) not in owns | second)
            if extra:
                outside[agent] = extra
        for fp, st in (r.get("files") or {}).items():
            fp = fp[2:] if fp.startswith("./") else fp
            if st not in STATUS_RANK:
                fail(f"{path}: status for {fp} must be one of {sorted(STATUS_RANK)}, got {st!r}")
            if fp in units:
                targets = [fp]
            elif fp in known:  # a whole sliced file named by its path covers every slice
                targets = [u for u in units if unit_path[u] == fp]
            else:
                unknown.add(fp)
                continue
            for u in targets:
                if STATUS_RANK[st] > STATUS_RANK[ustat[u]]:
                    ustat[u] = st
                if st == "read" and not backfill_return:
                    first_read.add(u)
            if st != "not-read":
                by[unit_path[targets[0]]].append(agent)
        ids = candidate_refs(agent, r)
        if ids is None:
            no_candidates.append(agent)
        else:
            candidate_ids += ids
        items = r.get("items")
        # a backfill or extra-hunt return concludes another perspective's items with "for": "<agent>"
        owner = str(r.get("for") or agent)
        if isinstance(items, dict):
            for iid, st in items.items():
                # "candidate: <location>", "Clear", "not reached" are accepted; anything else counts as not reached
                raw = str(st).split(":")[0].strip()
                st = re.sub(r"[\s_]+", "-", raw.lower())
                if st not in ITEM_STATUS:
                    odd_verdicts.append(f"{agent} {iid}={raw!r}")
                    st = "not-reached"
                prev = item_best.get((owner, iid))
                if prev is None or ITEM_STATUS[st] > ITEM_STATUS[prev]:
                    item_best[(owner, iid)] = st
        elif not backfill_return and "owns" in r:
            no_verdicts.append(agent)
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
    # A file is read when every unit is read; entry-only when any unit was looked at
    status = {}
    for p in known:
        sts = [ustat[u] for u in units if unit_path[u] == p]
        status[p] = ("read" if all(x == "read" for x in sts) else
                     "entry-only" if any(x != "not-read" for x in sts) else "not-read")
        if status[p] == "not-read" and known[p].get("shard") in skipped:
            status[p] = "not-selected"
    count = {k: sum(1 for s in status.values() if s == k) for k in list(STATUS_RANK) + ["not-selected"]}
    count["notSelected"] = count.pop("not-selected")
    audited_unit = {u: known[unit_path[u]].get("shard") not in skipped
                    and (level != "focused" or group_of.get(u) in full_groups) for u in units}
    traced_only = sum(n for u, n in units.items()
                      if known[unit_path[u]].get("shard") not in skipped and not audited_unit[u])
    total_lines = sum(units.values()) or 1
    audited_lines = sum(n for u, n in units.items() if audited_unit[u]) or 1
    read_lines = sum(n for u, n in units.items() if ustat[u] == "read")
    audited_read = sum(n for u, n in units.items() if ustat[u] == "read" and audited_unit[u])
    first_lines = sum(units[u] for u in first_read if audited_unit[u])
    backfill_only = sum(n for u, n in units.items() if ustat[u] == "read" and u not in first_read)
    pct = round(100 * read_lines / total_lines, 1)
    audited_pct = round(100 * audited_read / audited_lines, 1)
    missing_entries = [e for e in all_entries if e not in reviewed]
    entry_pct = round(100 * (len(all_entries) - len(missing_entries)) / len(all_entries), 1) if all_entries else None
    # met is judged on the shards chosen for audit; unselected shards are reported apart
    met = audited_pct >= a.threshold and not missing_entries
    backfill = {}
    for u in sorted(units):
        p = unit_path[u]
        if ustat[u] != "read" and audited_unit[u]:
            d = os.path.dirname(p) or "."
            b = backfill.setdefault(d, {"dir": d, "files": [], "lines": 0, "shard": known[p].get("shard")})
            b["files"].append({"path": u, "status": ustat[u], "lines": units[u]})
            b["lines"] += units[u]
    # Backfill sub-agents: units packed in directory order, at most --read-max lines each
    groups, cur, n = [], [], 0
    for b in sorted(backfill.values(), key=lambda b: (b["shard"] or "", b["dir"])):
        for f in b["files"]:
            if cur and (n + f["lines"] > a.read_max or cur[0]["shard"] != b["shard"]):
                groups.append(cur)
                cur, n = [], 0
            cur.append({"unit": f["path"], "lines": f["lines"], "shard": b["shard"]})
            n += f["lines"]
    if cur:
        groups.append(cur)
    backfill_groups = [{"id": f"BF{i}-r{a.round + 1}", "shard": g[0]["shard"], "lines": sum(x["lines"] for x in g),
                        "units": [x["unit"] for x in g]} for i, g in enumerate(groups, 1)]
    summary = {
        "level": level,
        "threshold": a.threshold,
        "met": met,
        "backfillRounds": a.round,
        "files": {"total": len(known), "read": count["read"], "entryOnly": count["entry-only"],
                  "notRead": count["not-read"], "notSelected": count["notSelected"], "lines": total_lines, "readLines": read_lines,
                  "lineWeightedPct": pct, "auditedLines": audited_lines, "auditedPct": audited_pct,
                  "firstPassPct": round(100 * first_lines / audited_lines, 1), "backfillOnlyLines": backfill_only,
                  "tracedOnlyLines": traced_only},
        "entryPoints": {"total": len(all_entries), "reviewed": len(all_entries) - len(missing_entries),
                        "pct": entry_pct, "notReviewed": missing_entries, "unnumbered": unnumbered},
        "shards": [{**{k: s[k] for k in ("id", "paths", "files", "lines", "riskRank", "selected")},
                    **({"key": s["key"]} if "key" in s else {})} for s in inv["shards"]],
        "sharded": inv["sharded"],
        "allShardsAudited": not skipped,
        "returns": len(returns),
        "uncovered": [{"path": p, "status": status[p], "lines": known[p]["lines"],
                       "unreadLines": sum(n for u, n in units.items() if unit_path[u] == p and ustat[u] != "read"),
                       # focused level: a traced shard's file, reviewed from entry points by design
                       **({"traced": True} if known[p].get("shard") not in skipped
                          and not any(audited_unit[u] for u in units if unit_path[u] == p) else {})}
                      for p in sorted(known) if status[p] != "read"],
        "backfill": sorted(backfill.values(), key=lambda b: -b["lines"]),
        "backfillGroups": backfill_groups,
        "ownership": {"recorded": recorded,
                      "unowned": sorted(g for g, a in owners.items() if not a) if recorded else [],
                      "shared": {g: a for g, a in sorted(owners.items()) if len(a) > 1},
                      "secondRead": {g: a for g, a in sorted(second_readers.items())},
                      "outsideOwnedLines": outside},
        "fileTable": [{"path": p, "lines": known[p]["lines"], "shard": known[p].get("shard"),
                       "status": status[p], "by": sorted(set(by[p]))} for p in sorted(known)],
        "unknownPaths": sorted(unknown),
        # Every assigned checklist item ends with a verdict from some perspective: a candidate, or checked
        # and clear. An item no perspective concluded goes to the Step 3b extra hunting round
        # (field audit: a basic account-lockout item fell between two perspectives and was never checked).
        "items": {"assigned": len(item_best),
                  "concluded": sum(1 for v in item_best.values() if v != "not-reached"),
                  "notReached": sorted(f"{i} ({who})" for (who, i), v in item_best.items() if v == "not-reached"),
                  "returnsWithoutVerdicts": sorted(no_verdicts),
                  "assignmentRecorded": isinstance(assigned, dict),
                  "unknownVerdicts": odd_verdicts},
        # What the sub-agents reported, so check_report.py can tell when one never got an outcome
        # (bench web-9: a reviewer's correct P1 candidate was neither filed nor dismissed)
        "candidates": {"reported": len(candidate_ids), "returnsWithout": sorted(no_candidates)},
    }
    dump(summary, os.path.join(cov, "summary.json"))
    if meta is not None:
        meta["coverage"] = {k: summary[k] for k in
                            ("level", "threshold", "met", "allShardsAudited", "backfillRounds", "files", "entryPoints", "shards",
                             "uncovered", "ownership", "items", "candidates")}
        meta.setdefault("scope", {})["sharded"] = inv["sharded"]
        dump(meta, meta_path)
    print(f"files: {count['read']}/{len(known)} read, {count['entry-only']} entry-only, {count['not-read']} not read"
          + (f", {count['notSelected']} in shards not selected" if count["notSelected"] else "") + "; "
          f"{audited_pct}% of {audited_lines} lines "
          f"{'in key shards' if level == 'focused' else 'in audited shards'} read (threshold {a.threshold}%)"
          + (f"; {pct}% of all {total_lines} lines in scope" if skipped else ""))
    if a.round:
        print(f"first pass read {round(100 * first_lines / audited_lines, 1)}% of audited lines; "
              f"{backfill_only} lines were read in full only by backfill")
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
    if units and not recorded:
        print("warning: no perspective return carries \"owns\"; read-group ownership was not recorded "
              "(sharding.md §3: each read group has exactly one owner)")
    elif recorded:
        own = summary["ownership"]
        if own["unowned"]:
            print(f"warning: read groups with no owner: {', '.join(own['unowned'])}")
        if own["shared"]:
            print("warning: read groups with more than one owner: "
                  + "; ".join(f"{g} ({', '.join(a)})" for g, a in own["shared"].items()))
        if own.get("secondRead"):
            print("second reading: " + "; ".join(f"{g} ({', '.join(a)})" for g, a in own["secondRead"].items()))
        if outside:
            print(f"warning: owners re-read {sum(outside.values())} lines outside their own groups: "
                  + ", ".join(f"{a} {n}" for a, n in sorted(outside.items(), key=lambda x: -x[1])))
    its = summary["items"]
    if its["assigned"]:
        print(f"checklist items: {its['concluded']}/{its['assigned']} concluded"
              + (f"; no verdict yet (extra hunting round): {', '.join(its['notReached'][:20])}"
                 + (" ..." if len(its["notReached"]) > 20 else "") if its["notReached"] else ""))
    if not its["assignmentRecorded"]:
        print("warning: no coverage/items.json; items a perspective left out of its return cannot be caught "
              "(write the item assignment there in Step 3)")
    if its["unknownVerdicts"]:
        print(f"warning: unknown item verdicts counted as not-reached: {', '.join(its['unknownVerdicts'][:10])}")
    if its["returnsWithoutVerdicts"]:
        print(f"warning: perspective returns without item verdicts: {', '.join(its['returnsWithoutVerdicts'])} "
              "(sharding.md §3: every assigned item gets candidate, clear or not-reached)")
    print(f"candidates: {len(candidate_ids)} reported by sub-agents; each needs a ledger.md row with an outcome")
    if no_candidates:
        print(f"warning: returns without a usable candidates list: {', '.join(sorted(no_candidates))} "
              "(sharding.md §3: number every candidate the sub-agent reported, {} when none)")
    print("coverage met" if met else "coverage NOT met")
    if skipped:
        print(f"shards not audited (not chosen at this level, or over the shard cap): {', '.join(sorted(skipped))}; report them under Limitations")
    if not met and backfill_groups:
        print(f"backfill: {len(backfill_groups)} sub-agents of at most {a.read_max} lines (backfillGroups):")
        for g in backfill_groups[:30]:
            print(f"  {g['id']} [{g['shard']}]: {len(g['units'])} files or slices, {g['lines']} lines, "
                  f"from {g['units'][0]}")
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
    i.add_argument("--read-max", type=int, default=6000,
                   help="lines one sub-agent reads in full: the size of a read group")
    i.add_argument("--file-max", type=int, default=3000, help="files above this are cut into slices")
    i.add_argument("--max-agents", type=int, default=24,
                   help="perspective sub-agents for the whole audit (thorough mode doubles it)")
    i.add_argument("--select", nargs="*", default=[], help="shard ids to audit, overriding the risk ranking")
    i.add_argument("--level", choices=LEVELS, help="scan level to plan for; without it the levels are only compared")
    i.add_argument("--focus", nargs="*", default=[], help="focused: the key shards to read in full, overriding the risk ranking")
    i.add_argument("--focus-risk", type=float, default=70,
                   help="focused: highest-risk shards until they hold this percent of the risk score")
    r = sub.add_parser("report")
    r.add_argument("dir", nargs="?", default="security-audit")
    r.add_argument("--threshold", type=float, default=95.0)
    r.add_argument("--round", type=int, default=0)
    r.add_argument("--read-max", type=int, default=None,
                   help="lines per backfill sub-agent (default: the inventory's --read-max)")
    a = ap.parse_args()
    cmd_inventory(a) if a.cmd == "inventory" else cmd_report(a)


if __name__ == "__main__":
    main()
