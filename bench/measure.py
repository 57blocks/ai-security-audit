"""Release-round measurements used by run.py: lines audited (scc) and the scanner-only baseline.

Both follow bench/SPEC.md ("Measuring lines audited", "Scanner-only baseline").
"""

import json
import os
import re
import shlex
import signal
import subprocess
import time
from pathlib import Path

LOC_RULES = "loc-v1"

# Directories never counted, at any depth below a scope entry: dependencies, build output, tests, tool output
SKIP_DIRS = {
    ".git", ".hg", ".svn", "node_modules", "vendor", "third_party", "third-party", "Pods", "Carthage",
    "dist", "build", "out", "target", "coverage", ".next", ".nuxt", "__pycache__", ".venv", "venv",
    "generated", "__generated__", "security-audit",
    "test", "tests", "__tests__", "spec", "specs", "e2e", "testing", "testdata", "test-data",
    "fixtures", "mocks", "__mocks__", "androidTest", "testFixtures", "benches",
}
# Foundry and Hardhat keep vendored libraries in lib/; elsewhere lib/ is usually source
SKIP_DIRS_BY_DOMAIN = {"web3-evm": {"lib", "cache"}}

# Test, script and generated files, by name
SKIP_FILES = [re.compile(p) for p in (
    r"\.(spec|test)\.(c|m)?[jt]sx?$",
    r"_test\.(go|py|rs|move)$",
    r"^test_.*\.py$",
    r"^conftest\.py$",
    r"\.t\.sol$",
    r"\.s\.sol$",
    r"(Test|Tests|Spec)\.(java|kt|swift|cs|scala|m)$",
    r"\.pb\.go$",
    r"_pb2(_grpc)?\.py$",
    r"[._]generated\.",
    r"\.g\.dart$",
    r"\.freezed\.dart$",
    r"\.min\.(js|css)$",
    r"\.d\.ts$",
)]

# Languages that are documentation or data, not code
SKIP_LANGUAGES = {
    "Markdown", "JSON", "JSONL", "JSONC", "YAML", "TOML", "XML", "CSV", "Plain Text", "Text", "SVG", "License",
    "ReStructuredText", "AsciiDoc", "Org", "TeX", "gitignore", "Docker ignore", "Properties File", "INI",
    "XML Schema", "Gemfile", "Lock", "Patch", "Diff",
}


def _scope_paths(t, root):
    scope = t.get("scope") or []
    return [root / s for s in scope] if scope else [root]


def _walk(path, skip_dirs):
    if path.is_file():
        yield path
        return
    for dirpath, dirnames, filenames in os.walk(path):
        dirnames[:] = [d for d in dirnames if d not in skip_dirs]
        for f in filenames:
            yield Path(dirpath) / f


def loc_files(t, root):
    """Files counted for lines audited: the scope after removals, minus tests, dependencies and generated files."""
    skip_dirs = SKIP_DIRS | SKIP_DIRS_BY_DOMAIN.get(t["domain"], set())
    files, missing = set(), []
    for p in _scope_paths(t, root):
        if not p.exists():
            missing.append(str(p.relative_to(root)))
            continue
        for f in _walk(p, skip_dirs):
            if f.is_symlink() or any(r.search(f.name) for r in SKIP_FILES):
                continue
            files.add(f)
    return sorted(files), missing


# Languages scc does not know, counted here with the same rule (lines that are not blank and not comments):
# extension -> (language, line comment, block comment start, block comment end)
EXTRA_LANGUAGES = {
    ".move": ("Move", "//", "/*", "*/"),
    ".tact": ("Tact", "//", "/*", "*/"),
    ".tolk": ("Tolk", "//", "/*", "*/"),
    ".fc": ("FunC", ";;", "{-", "-}"),
    ".func": ("FunC", ";;", "{-", "-}"),
}


def _count_extra(path, line_c, open_c, close_c):
    code = comments = blanks = 0
    depth = 0
    for raw in path.read_text(errors="ignore").splitlines():
        line, has_code, has_comment = raw.strip(), False, False
        if not line and depth == 0:
            blanks += 1
            continue
        i = 0
        while i < len(line):
            if depth:
                has_comment = True
                if line.startswith(close_c, i):
                    depth -= 1
                    i += len(close_c)
                elif open_c == "{-" and line.startswith(open_c, i):
                    # FunC block comments nest; C-style ones (Move, Tact, Tolk) do not: `/* a/*.move */` is one comment
                    depth += 1
                    i += len(open_c)
                else:
                    i += 1
            elif line.startswith(line_c, i):
                has_comment = True
                break
            elif line.startswith(open_c, i):
                depth, has_comment = 1, True
                i += len(open_c)
            elif line[i] in "\"'":
                # skip string literals so comment markers inside them are not counted
                q, i, has_code = line[i], i + 1, True
                while i < len(line) and line[i] != q:
                    i += 2 if line[i] == "\\" else 1
                i += 1
            else:
                if not line[i].isspace():
                    has_code = True
                i += 1
        if has_code:
            code += 1
        elif has_comment:
            comments += 1
        else:
            blanks += 1
    return code, comments, blanks


def measure_loc(t, root, out_path):
    files, missing = loc_files(t, root)
    langs = {}
    for f in [f for f in files if f.suffix in EXTRA_LANGUAGES]:
        name, *markers = EXTRA_LANGUAGES[f.suffix]
        c, cm, b = _count_extra(f, *markers)
        agg = langs.setdefault(name, {"files": 0, "code": 0, "comments": 0, "blanks": 0})
        agg["files"] += 1
        agg["code"] += c
        agg["comments"] += cm
        agg["blanks"] += b
    files = [f for f in files if f.suffix not in EXTRA_LANGUAGES]
    for i in range(0, len(files), 400):
        chunk = [str(f) for f in files[i:i + 400]]
        r = subprocess.run(["scc", "--format", "json", "--no-cocomo", "--no-min-gen", *chunk],
                           capture_output=True, text=True, check=True)
        for row in json.loads(r.stdout or "[]"):
            if row["Name"] in SKIP_LANGUAGES:
                continue
            agg = langs.setdefault(row["Name"], {"files": 0, "code": 0, "comments": 0, "blanks": 0})
            agg["files"] += row["Count"]
            agg["code"] += row["Code"]
            agg["comments"] += row["Comment"]
            agg["blanks"] += row["Blank"]
    version = subprocess.run(["scc", "--version"], capture_output=True, text=True).stdout.strip()
    rec = {
        "target": t["id"],
        "commit": t["commit"],
        "rules": LOC_RULES,
        "tool": version + " (Move, Tact, Tolk, FunC counted by measure.py)",
        "linesAudited": sum(v["code"] for v in langs.values()),
        "files": sum(v["files"] for v in langs.values()),
        "mainLanguage": max(langs, key=lambda k: langs[k]["code"]) if langs else None,
        "byLanguage": dict(sorted(langs.items(), key=lambda kv: -kv[1]["code"])),
        "scopeMissing": missing,
        "measuredAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(rec, indent=2) + "\n")
    return rec


# ---------------------------------------------------------------- scanner-only baseline

_NOT_PROJECT = {".git", "node_modules", "target", "build", "out", "dist", "vendor", "lib", ".venv", "Pods"}


def _has(root, *globs):
    """True when a file matching one of the globs exists in the project itself, not in dependencies or build output."""
    import fnmatch
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in _NOT_PROJECT]
        if any(fnmatch.fnmatch(f, g) for f in filenames for g in globs):
            return True
    return False


def _grep(root, pattern, globs):
    rx = re.compile(pattern)
    for g in globs:
        for f in root.rglob(g):
            if _NOT_PROJECT & set(f.relative_to(root).parts) or not f.is_file():
                continue
            try:
                if rx.search(f.read_text(errors="ignore")):
                    return True
            except OSError:
                pass
    return False


def _move_toml(root, needle):
    return any(needle in f.read_text(errors="ignore") for f in root.rglob("Move.toml")
               if not _NOT_PROJECT & set(f.relative_to(root).parts))


# Finding-producing tools from src/skills/sec-core/tools.yaml, with their public default rules only.
# Build, test, fuzzing and live-mode tools are left out: they support the audit but report no findings by themselves.
# The wallet domain's 57blocks semgrep rules ($WALLET_RULES) are part of the plugin, so they are not in the baseline.
# aig-mcp-scan is left out: it is an LLM agent (it needs a model API key), not a scanner.
# $OUT is the output directory; cmd runs in the target root.
# "runs_code": the scanner builds or loads the target's own code or fetches its dependencies (build.rs and proc macros,
# the Gradle wrapper, a Hardhat config, Move git dependencies), so it runs only with BENCH_SCAN_BUILD=1 like the build.
SCANNERS = {
    "all": [
        {"name": "gitleaks", "version": "gitleaks version", "out": "gitleaks.json",
         "cmd": "gitleaks detect --source . --no-banner --redact --no-git --report-format json --report-path $OUT/gitleaks.json"},
        {"name": "osv-scanner", "version": "osv-scanner --version", "out": "osv.json",
         "cmd": "osv-scanner scan source -r . --format json --output-file $OUT/osv.json"},
    ],
    "web": [
        {"name": "semgrep", "version": "semgrep --version", "out": "semgrep.json",
         "cmd": "semgrep scan --metrics=off --config p/default --config p/secrets --json --output $OUT/semgrep.json ."},
    ],
    "ai-llm": [
        {"name": "semgrep", "version": "semgrep --version", "out": "semgrep.json",
         "cmd": "semgrep scan --metrics=off --config p/ai-best-practices --config p/default --config p/secrets --json --output $OUT/semgrep.json ."},
        {"name": "skillspector", "version": "skillspector --version", "out": "skillspector.json",
         "when": lambda r: _has(r, "SKILL.md", ".mcp.json") or any((r / d).exists() for d in (".claude", ".agents/skills", ".cursor")),
         "cmd": "skillspector scan . --recursive --no-llm --format json --output $OUT/skillspector.json"},
        {"name": "modelscan", "version": "modelscan --version", "out": "modelscan.json",
         "when": lambda r: _has(r, "*.pt", "*.pth", "*.pkl", "*.joblib", "*.h5", "*.keras", "*.npy"),
         "cmd": "modelscan -p . -r json -o $OUT/modelscan.json"},
    ],
    "web3-evm": [
        {"name": "slither", "version": "slither --version", "out": "slither.json", "runs_code": True,
         "cmd": "slither . --json $OUT/slither.json"},
        {"name": "aderyn", "version": "aderyn --version", "out": "aderyn.json",
         "cmd": "aderyn . -o $OUT/aderyn.json"},
    ],
    "web3-soroban": [
        {"name": "cargo-scout-audit", "version": "cargo scout-audit --version", "out": "scout.json", "runs_code": True,
         "cmd": "cargo scout-audit --output-format json --output-path $OUT/scout.json",
         # scout runs its own pinned nightly; a target's RUSTUP_TOOLCHAIN (an old stable for the build) makes its
         # cargo-metadata step fail on newer manifests, and scout then reports "No supported dependency found"
         "env_drop": ["RUSTUP_TOOLCHAIN"]},
    ],
    "web3-solana": [
        {"name": "cargo-clippy", "version": "cargo clippy --version", "out": "clippy.json", "runs_code": True,
         "cmd": "cargo clippy --workspace --all-targets --message-format=json -- --cap-lints warn > $OUT/clippy.json"},
        {"name": "radar", "version": "radar --version", "out": "radar.json",
         "cmd": "radar -p $( [ -d programs ] && echo programs || echo . ) -o $OUT/radar.json --fail-on none"},
    ],
    "web3-move": [
        {"name": "sui-lint", "version": "sui --version", "out": "sui-lint.log", "runs_code": True,
         "when": lambda r: _move_toml(r, "Sui") or _grep(r, r"\bsui::", ("*.move",)),
         "cmd": "for d in $(find . -name Move.toml -not -path '*/build/*' -exec dirname {} \\;); do (cd $d && sui move build --lint); done > $OUT/sui-lint.log 2>&1"},
        {"name": "aptos-lint", "version": "aptos --version", "out": "aptos-lint.log", "runs_code": True,
         "when": lambda r: _move_toml(r, "AptosFramework"),
         "cmd": "for d in $(find . -name Move.toml -not -path '*/build/*' -exec dirname {} \\;); do (cd $d && aptos move lint); done > $OUT/aptos-lint.log 2>&1"},
    ],
    "web3-ton": [
        {"name": "misti", "version": "misti --version", "out": "misti",
         "when": lambda r: _has(r, "*.tact"),
         "cmd": "misti . --output-format json --output-path $OUT/misti/"},
        {"name": "acton", "version": "acton --version", "out": "acton.sarif",
         "when": lambda r: _has(r, "*.tolk"),
         "cmd": "acton check --output-format sarif --output-file $OUT/acton.sarif"},
    ],
    "mobile": [
        {"name": "semgrep", "version": "semgrep --version", "out": "semgrep.json",
         "cmd": "semgrep scan --metrics=off --config p/kotlin --config p/java --config p/swift --config p/mobsfscan --config p/secrets "
                "$( [ -f package.json ] && echo \"--config p/javascript --config p/typescript --config p/react\" ) --json --output $OUT/semgrep.json ."},
        {"name": "mobsfscan", "version": "mobsfscan --version", "out": "mobsfscan.json",
         "cmd": "mobsfscan . --json -o $OUT/mobsfscan.json --no-fail"},
        {"name": "android-lint", "version": "true", "out": "android-lint.log", "runs_code": True,
         "when": lambda r: _has(r, "AndroidManifest.xml") and ((r / "gradlew").exists() or (r / "android" / "gradlew").exists()),
         "needs": lambda env: None if env.get("ANDROID_HOME") or env.get("ANDROID_SDK_ROOT")
                  or (Path.home() / "Library" / "Android" / "sdk").exists() else "Android SDK not installed",
         "cmd": '(cd "$( [ -x android/gradlew ] && echo android || echo . )" && ./gradlew lint) > $OUT/android-lint.log 2>&1'},
    ],
    "wallet-dapp": [
        {"name": "semgrep", "version": "semgrep --version", "out": "semgrep.json",
         "cmd": "semgrep scan --metrics=off --config p/javascript --config p/typescript --config p/react --config p/secrets --json --output $OUT/semgrep.json ."},
    ],
}


def _load(path):
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return None


def _sarif(data):
    return [(r, ((r.get("locations") or [{}])[0].get("physicalLocation") or {}).get("artifactLocation", {}).get("uri"))
            for run in (data or {}).get("runs", []) for r in run.get("results", [])]


def parse_results(name, out):
    """Return (count, [file paths or None]) for a tool's output; count is None when the format is unknown."""
    if out.is_dir():
        items = []
        for f in out.rglob("*.json"):
            d = _load(f)
            if isinstance(d, list):
                items += [None] * len(d)
            elif isinstance(d, dict):
                for k in ("warnings", "results", "findings", "issues"):
                    if isinstance(d.get(k), list):
                        items += [x.get("file") if isinstance(x, dict) else None for x in d[k]]
                        break
        return len(items), items
    if not out.exists():
        return None, []
    if out.suffix == ".log":
        text = out.read_text(errors="ignore")
        if name == "android-lint":
            m = re.search(r"(\d+) errors?, (\d+) warnings?", text)
            return (int(m.group(1)) + int(m.group(2)), []) if m else (None, [])
        text = re.sub(r"\x1b\[[0-9;]*m", "", text)
        hits = re.findall(r"^(warning|error)(\[[^\]]*\])?:", text, re.M)
        return len(hits), [None] * len(hits)
    if name == "cargo-clippy":
        paths = []
        for line in out.read_text(errors="ignore").splitlines():
            try:
                m = json.loads(line)
            except json.JSONDecodeError:
                continue
            msg = m.get("message") or {}
            if m.get("reason") == "compiler-message" and msg.get("level") in ("warning", "error"):
                spans = msg.get("spans") or [{}]
                paths.append(spans[0].get("file_name"))
        return len(paths), paths
    data = _load(out)
    if data is None:
        return None, []
    if name == "gitleaks":
        return len(data), [x.get("File") for x in data]
    if name == "osv-scanner":
        items = [(res.get("source") or {}).get("path") for res in data.get("results", [])
                 for pkg in res.get("packages", []) for _ in pkg.get("vulnerabilities", [])]
        return len(items), items
    if name == "semgrep":
        return len(data.get("results", [])), [x.get("path") for x in data.get("results", [])]
    if name == "slither":
        det = (data.get("results") or {}).get("detectors", [])
        return len(det), [((d.get("elements") or [{}])[0].get("source_mapping") or {}).get("filename_relative") for d in det]
    if name == "aderyn":
        inst = [i.get("contract_path") for k, v in data.items() if k.endswith("_issues") and isinstance(v, dict)
                for issue in v.get("issues", []) for i in issue.get("instances", [])]
        return len(inst), inst
    if name == "cargo-scout-audit":
        f = data.get("findings") or []
        return len(f), [x.get("file_path") for x in f]
    if name == "mobsfscan":
        files = [f.get("file_path") for r in (data.get("results") or {}).values() for f in ((r or {}).get("files") or [{}])]
        return len(files), files
    if isinstance(data, dict) and "runs" in data:
        items = _sarif(data)
        return len(items), [p for _, p in items]
    if isinstance(data, list):
        return len(data), [None] * len(data)
    for k in ("results", "findings", "issues", "vulnerabilities"):
        if isinstance(data.get(k), list):
            return len(data[k]), [(x.get("file") or x.get("file_path") or x.get("path")) if isinstance(x, dict) else None
                                  for x in data[k]]
    return None, []


def analysis_gaps(name, out):
    """Parts of the code a scanner could not analyse (for example crates that failed to compile), from its own output."""
    if name == "cargo-scout-audit":
        rows = ((_load(out) or {}).get("summary") or {}).get("table", {}).get("rows", [])
        return [r["cells"][0]["content"] for r in rows
                if len(r.get("cells", [])) > 1 and "error" in str(r["cells"][1].get("content", "")).lower()]
    return []


def _in_scope(t, root, paths):
    scope = [s.rstrip("/") for s in (t.get("scope") or [])]
    if not scope:
        return len(paths)
    n = 0
    for p in paths:
        if not p:
            continue
        rel = os.path.relpath(Path(p) if os.path.isabs(p) else root / p, root)
        if any(rel == s or rel.startswith(s + "/") for s in scope):
            n += 1
    return n


def _run_with_timeout(cmd, cwd, env, timeout):
    """Run a shell command in its own process group and kill the whole group on timeout: build tools (cargo, gradle)
    leave grandchildren that keep the output pipes open, so killing only the shell would block forever."""
    p = subprocess.Popen(cmd, shell=True, cwd=cwd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                         text=True, start_new_session=True)
    try:
        _, err = p.communicate(timeout=timeout)
        return p.returncode, (err or "")[-2000:]
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        p.communicate()
        return "timeout", f"stopped after {timeout} s"


def _scout_per_crate(t, root, out_dir, env, timeout):
    """No workspace manifest at the root: run scout on each in-scope crate (the nearest Cargo.toml above each scope
    path) and merge the findings into scout.json."""
    manifests = []
    for s in t.get("scope") or ["."]:
        d = (root / s).resolve()
        top = root.resolve()
        while d != top and d.is_relative_to(top) and not (d / "Cargo.toml").exists():
            d = d.parent
        if d.is_relative_to(top) and (d / "Cargo.toml").exists() and d / "Cargo.toml" not in manifests:
            manifests.append(d / "Cargo.toml")
    findings, codes, errs = [], [], []
    for i, m in enumerate(manifests):
        part = out_dir / f"scout-{i}.json"
        r = subprocess.run(["cargo", "scout-audit", "-m", str(m), "--output-format", "json", "--output-path", str(part)],
                           cwd=root, env=env, capture_output=True, text=True, timeout=timeout)
        codes.append(r.returncode)
        errs.append(f"{m.relative_to(root)}: exit {r.returncode} {r.stderr[-300:]}")
        data = _load(part) or {}
        crate = m.parent.relative_to(root)
        for f in data.get("findings") or []:
            fp = f.get("file_path")
            if fp and not os.path.isabs(fp):
                f["file_path"] = str(crate / fp)  # scout reports paths relative to the crate
            findings.append(f)
    (out_dir / "scout.json").write_text(json.dumps({"findings": findings, "crates": [str(m.relative_to(root)) for m in manifests]}))
    return (0 if codes and all(c == 0 for c in codes) else max(codes or [1])), "\n".join(errs)[-2000:]


def run_scanners(t, root, out_dir, env, timeout=1800):
    """Run the domain's scanners with default rules on a fresh checkout; write raw outputs and a summary."""
    out_dir.mkdir(parents=True, exist_ok=True)
    env = {**env, "OUT": str(out_dir)}
    tools, skipped = [], []
    # Build the project first with the target's own build command, as the audit does: slither, aderyn and
    # cargo-based scanners need compiled code and installed dependencies
    build = str(t.get("build") or "none")
    may_run_code = os.environ.get("BENCH_SCAN_BUILD") == "1"
    if not build.startswith("none") and not may_run_code:
        # Third-party build and install scripts run with this user's rights: opt in explicitly (see run.py scan)
        skipped.append({"name": "project-build", "reason": "BENCH_SCAN_BUILD not set (third-party build not run)"})
        build = "none"
    steps = [] if build.startswith("none") else [{"name": "project-build", "version": "true", "out": "project-build.log",
                                                    "build": True, "cmd": f"({build}) > $OUT/project-build.log 2>&1"}]
    for tool in steps + SCANNERS["all"] + SCANNERS.get(t["domain"], []):
        if tool.get("runs_code") and not may_run_code:
            skipped.append({"name": tool["name"], "reason": "BENCH_SCAN_BUILD not set (it builds or runs the target's code)"})
            continue
        cond = tool.get("when")
        if cond and not cond(root):
            skipped.append({"name": tool["name"], "reason": "condition not met"})
            continue
        missing = tool.get("needs") and tool["needs"](env)
        if missing:
            skipped.append({"name": tool["name"], "reason": missing})
            continue
        exe = shlex.split(tool["version"])[0]
        if exe != "true" and subprocess.run(f"command -v {exe}", shell=True, capture_output=True).returncode:
            skipped.append({"name": tool["name"], "reason": f"{exe} not installed"})
            continue
        ver = subprocess.run(tool["version"], shell=True, capture_output=True, text=True, env=env)
        print(f"  $ {tool['cmd']}")
        started = time.time()
        try:
            tenv = {k: v for k, v in env.items() if k not in tool.get("env_drop", [])}
            if tool["name"] == "cargo-scout-audit" and not (root / "Cargo.toml").exists():
                code, err = _scout_per_crate(t, root, out_dir, tenv, timeout)
            else:
                code, err = _run_with_timeout(tool["cmd"], root, tenv, timeout)
        except subprocess.TimeoutExpired:
            code, err = "timeout", f"stopped after {timeout} s"
        out = out_dir / tool["out"]
        if tool.get("build"):
            # A build step reports no findings; it is recorded so a failed build explains empty scanner results
            tools.append({"name": tool["name"], "build": True, "version": (ver.stdout or ver.stderr).strip().splitlines()[0]
                          if (ver.stdout or ver.stderr).strip() else None, "command": tool["cmd"], "exit": code,
                          "seconds": round(time.time() - started), "output": tool["out"] if out.exists() else None})
            continue
        count, paths = parse_results(tool["name"], out)
        note = None
        if tool["name"] == "osv-scanner" and code == 128 and "No package sources found" in (err or ""):
            # osv-scanner exits 128 when the root has no lockfile or manifest: nothing to scan, not a failure
            count, paths, note = 0, [], "no package sources under the target root"
        tools.append({
            "name": tool["name"],
            "version": (ver.stdout or ver.stderr).strip().splitlines()[0] if (ver.stdout or ver.stderr).strip() else None,
            "command": tool["cmd"],
            "exit": code,
            "seconds": round(time.time() - started),
            "output": tool["out"] if out.exists() else None,
            "results": count,
            "resultsInScope": _in_scope(t, root, paths) if count is not None and paths and any(paths) else None,
            "note": note,
            "notAnalysed": analysis_gaps(tool["name"], out),
            "stderrTail": err if (code not in (0, 1) and note is None) or count is None else None,
        })
    rec = {"target": t["id"], "commit": t["commit"], "domain": t["domain"], "tools": tools, "skipped": skipped,
           "measuredAt": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    (out_dir.parent / f"{t['id']}.scan.json").write_text(json.dumps(rec, indent=2) + "\n")
    return rec
