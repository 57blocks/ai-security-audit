#!/usr/bin/env python3
"""Batch runner for the benchmark.

Usage (from the skills repo root):
  python3 bench/run.py check            # check whether the tools each target needs are installed
  python3 bench/run.py prepare [id ...] # only clone and prepare the target code
  python3 bench/run.py run [id ...]     # prepare + run sec-audit with Claude Code (BENCH_AGENT=codex: with Codex)
  python3 bench/run.py status           # show the run results of each target
  python3 bench/run.py record [id ...]  # (re)write the harness run record into the outputs of finished runs
  python3 bench/run.py loc [id ...]     # prepare + count lines audited with scc (bench/SPEC.md) into <results>/<id>.loc.json
  python3 bench/run.py scan [id ...]    # prepare + scanner-only baseline into <results>/<id>.scan/ and <id>.scan.json

Concurrency: BENCH_JOBS=3 python3 bench/run.py run   (default 1, one at a time)

Targets are defined in bench/targets/<id>.yaml, reference answers in bench/expected/<id>.md (not given to the AI during the audit).
The working directory defaults to ~/57blocks-bench; override with the BENCH_WORK environment variable.
Outputs go to bench/results/runs; BENCH_RESULTS writes a repeated round elsewhere (also read by `status`).
"""

import json
import os
import shutil
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import measure

try:
    import yaml
except ImportError:
    # System python usually lacks PyYAML: borrow it temporarily via uv if available, otherwise ask to install
    if shutil.which("uv") and not os.environ.get("BENCH_REEXEC"):
        os.execvpe("uv", ["uv", "run", "--quiet", "--no-project", "--with", "pyyaml", "python3", __file__, *sys.argv[1:]],
                   {**os.environ, "BENCH_REEXEC": "1"})
    sys.exit("PyYAML required: brew install uv and retry, or python3 -m pip install --user pyyaml")

BENCH = Path(__file__).resolve().parent
SECURITY = BENCH.parent
# BENCH_PLUGIN_DIR points at a copy of dist/claude-code, so rebuilding dist does not change a run in progress
PLUGIN_DIR = Path(os.path.expanduser(os.environ.get("BENCH_PLUGIN_DIR") or SECURITY / "dist" / "claude-code")).resolve()
TOOLS = SECURITY / "src" / "skills" / "sec-core" / "tools.yaml"
# Codex runs check out into their own directory by default, so they never wipe a Claude run's outputs in the shared checkout
WORK = Path(os.environ.get("BENCH_WORK") or Path.home() / ("57blocks-bench-codex" if os.environ.get("BENCH_AGENT") == "codex" else "57blocks-bench"))
# BENCH_RESULTS keeps a repeated round apart (e.g. results/runs-r2), so the previous round is not overwritten
RESULTS = Path(os.path.expanduser(os.environ.get("BENCH_RESULTS") or BENCH / "results" / "runs")).resolve()
# Which Claude Code account the audits bill to: shell aliases do not reach subprocesses, so pass the config dir explicitly
CLAUDE_CONFIG_DIR = os.environ.get("BENCH_CLAUDE_CONFIG_DIR") or os.environ.get("CLAUDE_CONFIG_DIR")

ALLOWED_TOOLS = "Bash Read Write Edit Glob Grep Agent TodoWrite"

# BENCH_AGENT=codex runs the audit with Codex CLI instead of Claude Code (codex exec, dist/codex installed into its own CODEX_HOME)
AGENT = os.environ.get("BENCH_AGENT", "claude")
if AGENT not in ("claude", "codex"):
    sys.exit(f"BENCH_AGENT must be claude or codex, not {AGENT}")
if AGENT == "codex" and not os.environ.get("BENCH_PLUGIN_DIR"):
    PLUGIN_DIR = (SECURITY / "dist" / "codex").resolve()
# Pinned so a change in the user's ~/.codex/config.toml does not change the benchmark
CODEX_MODEL = os.environ.get("BENCH_CODEX_MODEL", "gpt-6.2-sol")
CODEX_EFFORT = os.environ.get("BENCH_CODEX_EFFORT", "high")
# A separate CODEX_HOME holds the installed plugin snapshot; auth is linked from the user's own Codex home
CODEX_HOME = Path(os.path.expanduser(os.environ.get("BENCH_CODEX_HOME") or WORK / ".codex-home")).resolve()
# BENCH_CODEX_SUBAGENTS=0 turns sub-agents off, to exercise the skills' sequential path
CODEX_SUBAGENTS = os.environ.get("BENCH_CODEX_SUBAGENTS", "1") != "0"
if AGENT == "codex" and not os.environ.get("BENCH_RESULTS"):
    RESULTS = (BENCH / "results" / ("runs-codex" if CODEX_SUBAGENTS else "runs-codex-seq")).resolve()
# Disable git-lfs filters: without git-lfs installed, the global config makes checkout fail; keeping LFS pointers is fine, the audit does not need binary assets
NO_LFS = "-c filter.lfs.required=false -c filter.lfs.smudge= -c filter.lfs.process="


def target_env(t, base):
    """A target's env: values, with ~ and $VAR / ${VAR} expanded against base (the env being built), not os.environ."""
    import re
    def sub(v):
        v = os.path.expanduser(str(v))
        return re.sub(r"\$(\w+)|\$\{(\w+)\}", lambda m: base.get(m.group(1) or m.group(2), m.group(0)), v)
    env = {k: sub(v) for k, v in (t.get("env") or {}).items()}
    # rustup's cargo first, so a project's rust-toolchain.toml and `cargo +toolchain` (cargo build-sbf, scout) work
    # when Homebrew's cargo is also on PATH
    front = []
    rustup_bin = Path.home() / ".cargo" / "bin"
    if (rustup_bin / "rustup").exists():
        front.append(str(rustup_bin))
    # acton's installer puts it in ~/.acton/bin without touching PATH
    if (Path.home() / ".acton" / "bin" / "acton").exists():
        front.append(str(Path.home() / ".acton" / "bin"))
    front = toolchain_path(t) + front
    if front:
        path = env.get("PATH", base.get("PATH", ""))
        env["PATH"] = ":".join(front + [p for p in path.split(":") if p not in front])
    return env


# Pinned Solana releases live in a bench-owned directory: `agave-install init` (also run by anchor on a version
# mismatch) switches the global release and garbage-collects other releases under its own directory
SOLANA_RELEASES = Path(os.path.expanduser(os.environ.get("BENCH_TOOLCHAINS") or "~/.57blocks-bench-toolchains")) / "solana"
AVM_BIN = Path.home() / ".avm" / "bin"


class ToolchainMissing(Exception):
    pass


def toolchain_path(t):
    """PATH entries for a target's pinned chain toolchain (toolchain: in the target file), without switching any global state.

    solana: <version> puts that release's bin directory (solana, cargo-build-sbf) first; it must be unpacked under
    ~/.57blocks-bench-toolchains/solana/<version>/solana-release (the agave release tarball, not agave-install). anchor: <version> adds a per-target shim directory
    whose `anchor` is avm's anchor-<version> binary, so neither `avm use` nor `agave-install init` is needed.
    """
    tc = t.get("toolchain") or {}
    front = []
    if tc.get("anchor"):
        binary = AVM_BIN / f"anchor-{tc['anchor']}"
        if not binary.exists():
            raise ToolchainMissing(f"{t['id']}: anchor {tc['anchor']} not installed (avm install {tc['anchor']})")
        shim = WORK / ".toolchains" / f"anchor-{tc['anchor']}"
        shim.mkdir(parents=True, exist_ok=True)
        link = shim / "anchor"
        if not link.is_symlink() or link.resolve() != binary.resolve():
            # Parallel runs may set up the same shim: create under a unique name and rename into place
            tmp = shim / f".anchor-{os.getpid()}-{threading.get_ident()}"
            tmp.unlink(missing_ok=True)
            tmp.symlink_to(binary)
            os.replace(tmp, link)
        front.append(str(shim))
    if tc.get("solana"):
        release = SOLANA_RELEASES / str(tc["solana"]) / "solana-release" / "bin"
        if not (release / "solana").exists():
            raise ToolchainMissing(f"{t['id']}: Solana {tc['solana']} not unpacked under {release.parent}")
        front.append(str(release))
    return front


def load_targets(ids):
    targets = []
    for f in sorted((BENCH / "targets").glob("*.yaml")):
        t = yaml.safe_load(f.read_text())
        if not ids or t["id"] in ids:
            targets.append(t)
    missing = set(ids) - {t["id"] for t in targets}
    if missing:
        sys.exit(f"Targets not found: {', '.join(sorted(missing))}")
    return targets


def sh(cmd, cwd=None, check=True):
    print(f"  $ {cmd}")
    return subprocess.run(cmd, shell=True, cwd=cwd, check=check)


def check_tools(targets):
    tools = yaml.safe_load(TOOLS.read_text())
    domains = ["all"] + sorted({t["domain"] for t in targets})
    ok = True
    for d in domains:
        for tool in tools.get(d, []):
            found = subprocess.run(tool["check"], shell=True, capture_output=True).returncode == 0
            level = tool.get("level", "required")
            when = f" (when {tool['when']})" if tool.get("when") else ""
            mark = "✔" if found else ("·" if level != "required" else ("○" if tool.get("when") else "✘"))
            if not found and "npx" in tool["check"]:
                mark = "?"
            print(f"{mark} {d:13} {tool['name']:28} {level}{when}")
            if not found:
                print(f"    install: {tool['install'].get('macos')}")
                if level == "required" and not tool.get("when"):
                    ok = False
    print("\n? = project-local dependency (npx), can only be detected in the target project, ignorable; ✘ = required and missing (sec-audit will stop); ○ = required only when the condition holds, ignorable if the target does not need it; · = recommended tool missing (degraded mode); tools marked \"when\" are required only when the condition holds.")
    return ok


def prepare(t, name=None):
    """Shallow-clone the audited commit without later history, and delete files that would leak the answers.
    name: checkout directory under WORK (default the target id); `loc` and `scan` use their own so they never
    delete the checkout of an audit that is still running."""
    dest = WORK / (name or t["id"])
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    sh("git init -q", cwd=dest)
    sh(f"git remote add origin {t['repo']}", cwd=dest)
    sh(f"git fetch -q --depth 1 origin {t['commit']}", cwd=dest)
    sh(f"git {NO_LFS} checkout -q FETCH_HEAD", cwd=dest)
    sh(f"git {NO_LFS} submodule update -q --init --recursive --depth 1", cwd=dest, check=False)
    sh("git remote remove origin", cwd=dest)
    # Extra repositories the build needs beside the checkout (e.g. a workspace path dependency outside the repo)
    for x in t.get("extra_checkouts") or []:
        xdest = (dest / x["path"]).resolve()
        if xdest.exists():
            shutil.rmtree(xdest)
        xdest.mkdir(parents=True)
        sh("git init -q", cwd=xdest)
        sh(f"git remote add origin {x['repo']}", cwd=xdest)
        sh(f"git fetch -q --depth 1 origin {x['commit']}", cwd=xdest)
        sh(f"git {NO_LFS} checkout -q FETCH_HEAD", cwd=xdest)
        sh("git remote remove origin", cwd=xdest)
    root = dest / t.get("root", ".")
    removed = False
    for p in t.get("remove_before_audit") or []:
        target = root / p
        if target.is_dir():
            shutil.rmtree(target)
            removed = True
        elif target.exists():
            target.unlink()
            removed = True
    if removed:
        drop_removed_from_git(dest, t["commit"])
    if name is None:
        share_poc_target_dir(t, root)
    return root


def drop_removed_from_git(dest, commit):
    """Files removed before the audit (earlier reports, fix notes) stay readable through `git show HEAD:<path>`
    while the pinned commit is in the object store. Replace it with an orphan commit of the cleaned tree and
    prune, so the audit cannot read them back. The pinned commit id is kept in the commit message."""
    sh("git checkout -q --orphan bench-pinned", cwd=dest)
    sh("git add -A", cwd=dest)
    sh(f"git -c user.name=bench -c user.email=bench@localhost commit -q -m 'pinned {commit}, files listed in remove_before_audit removed'",
       cwd=dest)
    for b in subprocess.run(["git", "for-each-ref", "--format=%(refname)", "refs/heads", "refs/tags"], cwd=dest,
                            capture_output=True, text=True).stdout.split():
        if b != "refs/heads/bench-pinned":
            sh(f"git update-ref -d {b}", cwd=dest)
    for f in ("FETCH_HEAD", "ORIG_HEAD"):
        (dest / ".git" / f).unlink(missing_ok=True)
    sh("git reflog expire --expire=now --all", cwd=dest)
    sh("git gc -q --prune=now", cwd=dest)


def share_poc_target_dir(t, root):
    """Soroban PoCs are often separate cargo projects under security-audit/poc/, each compiling every dependency again
    (soroban-10: ten projects of 0.6-0.9 GB, twice, once in the checkout and once in the results copy). A cargo config in
    security-audit/ points only cargo runs started inside it at one shared target directory outside the checkout; the
    project's own builds, run from its root, keep their default target/ (some contracts import sibling wasm by path)."""
    if t.get("domain") != "web3-soroban":
        return
    shared = WORK / ".poc-target" / t["id"]
    shutil.rmtree(shared, ignore_errors=True)
    for audit_dir in {root / "security-audit", WORK / t["id"] / "security-audit"}:
        cfg = audit_dir / ".cargo" / "config.toml"
        cfg.parent.mkdir(parents=True, exist_ok=True)
        cfg.write_text(f'[build]\ntarget-dir = "{shared}"\n')


def clear_outputs(t):
    # Clear this target's previous outputs so a run that produces nothing is not reported with old findings
    shutil.rmtree(RESULTS / t["id"], ignore_errors=True)
    for ext in ("json", "jsonl", "stderr", "wall", "attempt1.json", "attempt1.jsonl", "attempt1.stderr", "attempt1.wall"):
        (RESULTS / f"{t['id']}.{ext}").unlink(missing_ok=True)


def run_audit(t, root):
    RESULTS.mkdir(parents=True, exist_ok=True)
    scope = " ".join(t.get("scope") or [])
    # BENCH_AUDIT_ARGS adds flags such as --live to the audit command
    args = os.environ.get('BENCH_AUDIT_ARGS', '')
    # A target's brief (client questionnaire: trust assumptions, known issues) is copied next to the checkout and passed as --brief
    if t.get("brief"):
        # inside the target root, the agent's working directory, so a headless run can read it
        shutil.copyfile(BENCH / t["brief"], root / "AUDIT_BRIEF.md")
        args = f"--brief AUDIT_BRIEF.md {args}"
    if AGENT == "codex":
        return run_audit_codex(t, root, args, scope)
    prompt = f"/security:sec-audit {args} {scope}".strip()
    out = RESULTS / f"{t['id']}.json"
    cmd = [
        "claude", "-p", prompt,
        "--plugin-dir", str(PLUGIN_DIR),
        "--allowedTools", ALLOWED_TOOLS,
        "--permission-mode", "acceptEdits",
        "--output-format", "json",
    ]
    print(f"  $ (cd {root} && {' '.join(cmd[:3])} …) > {out}")
    started = time.time()
    # Store stderr separately: the user's SessionEnd hook etc. print to stderr, which would make out invalid JSON
    env = {**os.environ, "CLAUDE_CONFIG_DIR": os.path.expanduser(CLAUDE_CONFIG_DIR)} if CLAUDE_CONFIG_DIR else dict(os.environ)
    # claude -p stops background sub-agents 10 min after the main turn ends and exits before findings.json
    # is written (mobile-3 v2 run, 2026-12); wait for them instead unless the caller set a ceiling
    env.setdefault("CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS", "0")
    # A target's env (e.g. RUSTUP_TOOLCHAIN for an old soroban-sdk) applies to the audit agent and its builds
    env.update(target_env(t, env))
    with open(out, "w") as f, open(RESULTS / f"{t['id']}.stderr", "w") as err:
        subprocess.run(cmd, cwd=root, stdout=f, stderr=err, env=env)
    # claude -p's duration_ms only covers the last turn (with background subagents the last turn may just be a wrap-up reminder), so record wall-clock time here
    (RESULTS / f"{t['id']}.wall").write_text(f"{time.time() - started:.0f}")
    collect_audit_dir(t, root)


def collect_audit_dir(t, root):
    # For a subdirectory root the agent may write security-audit/ at the repository top level instead,
    # and scanner output may sit in the other one, so prefer the directory holding the results
    dirs = [d for d in (root / "security-audit", WORK / t["id"] / "security-audit") if d.exists()]
    # A directory holding only the runner's .cargo/config.toml (shared Soroban PoC target) is not results
    dirs = [d for d in dirs if any(x.name != ".cargo" for x in d.iterdir())]
    audit_dir = (next((d for d in dirs if (d / "findings.json").exists()), None)
                 or next((d for d in dirs if list((d / "findings").glob("C-*.json"))), None)
                 or (dirs[0] if dirs else None))
    if audit_dir:
        dest = RESULTS / t["id"]
        # Build outputs (cargo target/, node_modules) are not results and can be gigabytes per PoC project
        shutil.copytree(audit_dir, dest, ignore=shutil.ignore_patterns("raw", "target", "node_modules", ".cargo"))
        assemble_if_missing(dest)


def assemble_if_missing(dest):
    """A run that stopped before Step 5 leaves finding files but no findings.json (web-12 r2, 0.2.2 release round).
    Assemble the results copy so it can be graded like the others, and mark that the runner did it."""
    parts = dest / "findings"
    if (dest / "findings.json").exists() or not (parts / "_meta.json").exists() or not list(parts.glob("C-*.json")):
        return
    script = PLUGIN_DIR / "skills" / "sec-core" / "scripts" / "assemble_findings.py"
    r = subprocess.run([sys.executable, str(script), str(dest)], capture_output=True, text=True)
    ok = r.returncode == 0 and (dest / "findings.json").exists()
    (dest / "assembled-by-runner.txt").write_text(
        "findings.json was assembled by bench/run.py from the finding files the audit left; the audit itself stopped before Step 5.\n"
        if ok else f"assemble_findings.py failed:\n{r.stdout}\n{r.stderr}\n")
    print(f"  {dest.name}: {'assembled findings.json from the finding files' if ok else 'could not assemble findings.json'}")


def codex_setup():
    """Install a snapshot of dist/codex into CODEX_HOME through a local marketplace, so rebuilding dist does not change a run."""
    home = CODEX_HOME
    # Setup deletes plugins and rewrites config.toml and auth.json here: never let that be the user's own Codex home
    own = {Path(os.path.expanduser(d)).resolve() for d in (os.environ.get("CODEX_HOME") or "~/.codex", "~/.codex")}
    if home.resolve() in own:
        sys.exit(f"BENCH_CODEX_HOME ({home}) is your own Codex home; point it at a separate directory")
    mkt = home / "marketplace"
    shutil.rmtree(mkt, ignore_errors=True)
    shutil.rmtree(home / "plugins", ignore_errors=True)
    (mkt / ".agents" / "plugins").mkdir(parents=True)
    shutil.copytree(PLUGIN_DIR, mkt / "security")
    (mkt / ".agents" / "plugins" / "marketplace.json").write_text(json.dumps({
        "name": "57blocks-bench",
        "plugins": [{"name": "security", "source": {"source": "local", "path": "./security"},
                     "policy": {"installation": "AVAILABLE"}}],
    }, indent=2) + "\n")
    # Auth comes from the user's own Codex home (CODEX_HOME when set, else ~/.codex); an API-key login needs no file
    auth = Path(os.path.expanduser(os.environ.get("CODEX_HOME") or "~/.codex")) / "auth.json"
    link = home / "auth.json"
    if link.is_symlink() or link.exists():
        link.unlink()
    if auth.exists():
        link.symlink_to(auth)
    elif not (os.environ.get("OPENAI_API_KEY") or os.environ.get("CODEX_API_KEY")):
        sys.exit(f"No Codex login found ({auth} missing and no OPENAI_API_KEY): run `codex login` first")
    (home / "config.toml").write_text(f'model = "{CODEX_MODEL}"\nmodel_reasoning_effort = "{CODEX_EFFORT}"\n')
    env = {**os.environ, "CODEX_HOME": str(home)}
    for cmd in (["codex", "plugin", "marketplace", "add", str(mkt)], ["codex", "plugin", "add", "security@57blocks-bench"]):
        r = subprocess.run(cmd, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL)
        if r.returncode != 0:
            sys.exit(f"{' '.join(cmd)} failed: {r.stderr or r.stdout}")
    print(f"Codex: {CODEX_MODEL} · reasoning {CODEX_EFFORT} · sub-agents {'on (multi_agent_v2)' if CODEX_SUBAGENTS else 'off'} "
          f"· plugin {PLUGIN_DIR} installed into {home}")


def run_audit_codex(t, root, args, scope):
    prompt = f"$security:sec-audit {args} {scope}".strip()
    events = RESULTS / f"{t['id']}.jsonl"
    features = ["--enable", "multi_agent_v2"] if CODEX_SUBAGENTS else ["--disable", "multi_agent", "--disable", "multi_agent_v2"]
    cmd = [
        "codex", "exec", "--json", "--skip-git-repo-check",
        "-m", CODEX_MODEL, "-c", f'model_reasoning_effort="{CODEX_EFFORT}"',
        "--sandbox", "workspace-write", "-c", "sandbox_workspace_write.network_access=true",
        # No login shell: a login profile puts Homebrew first in PATH and overrides a target's toolchain env
        "-c", "allow_login_shell=false",
        *features, "-C", str(root),
    ]
    # The repository top level is writable too: for a subdirectory root the agent may put security-audit/ there
    if root.resolve() != (WORK / t["id"]).resolve():
        cmd += ["--add-dir", str(WORK / t["id"])]
    cmd.append(prompt)
    print(f"  $ (cd {root} && codex exec … '{prompt}') > {events}")
    started = time.time()
    env = {**os.environ, "CODEX_HOME": str(CODEX_HOME)}
    # The sandbox writes only where it is told to, so dependency caches get their own per-target directory; toolchains
    # stay where they are (~/.rustup, ~/.foundry/bin, PATH) and are only read
    # Outside the checkout (so scanners and reviewers never walk downloaded dependencies, and prepare keeps it),
    # made writable for the sandbox with --add-dir
    cache = WORK / ".bench-cache" / t["id"]
    cache.mkdir(parents=True, exist_ok=True)
    cmd[-1:-1] = ["--add-dir", str(cache)]
    env.update({
        "CARGO_HOME": str(cache / "cargo"), "XDG_CACHE_HOME": str(cache / "xdg"), "npm_config_cache": str(cache / "npm"),
        "GRADLE_USER_HOME": str(cache / "gradle"), "MOVE_HOME": str(cache / "move"), "PIP_CACHE_DIR": str(cache / "pip"),
        "UV_CACHE_DIR": str(cache / "uv"), "GOMODCACHE": str(cache / "gomod"), "GOCACHE": str(cache / "gobuild"),
    })
    # cargo and rustup proxies live in ~/.cargo/bin; keep them on PATH although CARGO_HOME moved
    env["PATH"] = os.path.expanduser("~/.cargo/bin") + os.pathsep + env.get("PATH", "")
    env.update(target_env(t, env))
    # stdin closed: codex exec otherwise waits for more prompt text on a non-terminal stdin
    with open(events, "w") as f, open(RESULTS / f"{t['id']}.stderr", "w") as err:
        rc = subprocess.run(cmd, cwd=root, stdout=f, stderr=err, env=env, stdin=subprocess.DEVNULL).returncode
    wall = time.time() - started
    (RESULTS / f"{t['id']}.wall").write_text(f"{wall:.0f}")
    (RESULTS / f"{t['id']}.json").write_text(json.dumps(summarize_codex(events, wall, started, rc), indent=2) + "\n")
    collect_audit_dir(t, root)


def codex_rollouts(thread_id, since):
    """The run's session files: the main thread and every sub-agent thread whose session_id is the main thread's id."""
    out = []
    for f in (CODEX_HOME / "sessions").rglob("rollout-*.jsonl"):
        if f.stat().st_mtime < since:
            continue
        with open(f) as fh:
            try:
                meta = json.loads(fh.readline()).get("payload") or {}
            except json.JSONDecodeError:
                continue
        if meta.get("session_id") == thread_id or meta.get("id") == thread_id:
            out.append((f, meta))
    return out


def summarize_codex(events, wall, started=0, rc=0):
    """Turn the codex exec event stream and the run's session files into the fields status() and run_record()
    read from a Claude result. codex exec --json shows only the main thread, so sub-agents, their tokens and
    safety stops are read from the session files under CODEX_HOME/sessions."""
    kinds, errors, failed_cmds, turns, thread_id, last_message = {}, [], 0, 0, None, ""
    for line in events.read_text().splitlines():
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        typ = e.get("type", "")
        if typ == "thread.started":
            thread_id = e.get("thread_id")
        elif typ == "turn.completed":
            turns += 1
        elif typ in ("error", "turn.failed"):
            errors.append(str(e.get("message") or e.get("error"))[:300])
        item = e.get("item") or {}
        if typ == "item.completed" and item:
            k = item.get("type", "?")
            kinds[k] = kinds.get(k, 0) + 1
            if k == "agent_message":
                last_message = item.get("text") or ""
            if k == "command_execution" and item.get("exit_code") not in (0, None):
                failed_cmds += 1
    usage = {"input_tokens": 0, "cached_input_tokens": 0, "output_tokens": 0, "reasoning_output_tokens": 0}
    threads, stops = [], 0
    for f, meta in codex_rollouts(thread_id, started) if thread_id else []:
        total, end_error, done, thread_stops = {}, None, False, 0
        for line in open(f):
            try:
                e = json.loads(line)
            except json.JSONDecodeError:
                continue
            pl = e.get("payload") or {}
            if e.get("type") != "event_msg":
                continue
            if pl.get("type") == "token_count" and pl.get("info"):
                total = pl["info"].get("total_token_usage") or total
            elif pl.get("type") == "task_started":
                # A reused thread starting a new task: its final state is that task's, not the previous one's
                done, end_error = False, None
            elif pl.get("type") == "task_complete":
                # A thread can run several tasks: count every stopped task, and keep the last task's state separately
                done = True
                end_error = (pl.get("error") or {}).get("message")
                if end_error and "cybersecurity" in end_error.lower():
                    thread_stops += 1
        for k in usage:
            usage[k] += total.get(k, 0) or 0
        stopped = bool(end_error) and "cybersecurity" in end_error.lower()
        stops += thread_stops
        threads.append({"thread": "main" if meta.get("id") == thread_id else (meta.get("agent_path") or meta.get("id")),
                        "finished": done and not end_error, "safetyStop": stopped, "safetyStops": thread_stops,
                        "error": None if stopped else end_error, "tokens": total.get("total_tokens", 0)})
    subs = [t for t in threads if t["thread"] != "main"]
    return {
        "agent": "codex",
        "model": CODEX_MODEL,
        "reasoningEffort": CODEX_EFFORT,
        "subagentsEnabled": CODEX_SUBAGENTS,
        "threadId": thread_id,
        "usage": usage,
        "num_turns": turns,
        "itemKinds": kinds,
        "failedCommands": failed_cmds,
        "errors": errors,
        "exitCode": rc,
        "is_error": (bool(errors) and not last_message) or rc != 0,
        "duration_ms": int(wall * 1000),
        "safety_stops": stops,
        "threads": threads,
        "subagent_stats": {"spawned": len(subs), "completed": sum(1 for t in subs if t["finished"])},
        "modelUsage": {CODEX_MODEL: {"costUSD": 0}},
        "result": last_message[-4000:],
    }

RECORD_START = "<!-- harness-record:start -->"
RECORD_END = "<!-- harness-record:end -->"


def run_record(r, first=None):
    """What the harness measured about a run, independent of what the audit agent saw or wrote.
    first is the result of an attempt that was stopped before writing anything and then retried."""
    sub = r.get("subagent_stats") or {}
    rec = {
        "source": "bench/run.py, measured outside the audit agent",
        "safetyStops": r.get("safety_stops") or 0,
        "models": {m: round(u.get("costUSD", 0), 2) for m, u in (r.get("modelUsage") or {}).items()},
        "subagents": {"spawned": sub.get("spawned", 0), "completed": sub.get("completed", 0)},
        "terminalReason": r.get("terminal_reason"),
        "isError": bool(r.get("is_error")),
    }
    if first is not None:
        rec["stoppedFirstAttempt"] = {"safetyStops": first.get("safety_stops") or 0,
                                      **({"inputTokens": (first.get("usage") or {}).get("input_tokens", 0)} if first.get("agent") == "codex"
                                         else {"costUSD": round(first.get("total_cost_usd", 0), 2)})}
    return rec


RECORD_LEAD = "Run record (measured by the benchmark harness, outside the audit agent)."


def record_text(rec):
    """The record's sentences for the reports, or None when nothing needs disclosing."""
    stops, models, sub = rec["safetyStops"], rec["models"], rec["subagents"]
    unfinished = sub["spawned"] - sub["completed"]
    first = rec.get("stoppedFirstAttempt")
    if not stops and len(models) <= 1 and unfinished <= 0 and not rec["isError"] and not first:
        return None
    parts = []
    if first:
        parts.append(f"A first attempt was stopped by a safety system ({first['safetyStops']} stops) before writing anything "
                     "and the audit was restarted from a fresh checkout; this report comes from the second attempt.")
    if stops:
        parts.append(f"The audit session recorded {stops} safety stop{'s' if stops != 1 else ''}. "
                     "The audit agent cannot see every stop (stops inside sub-agents and automatic model fallbacks may not reach it), "
                     "so where this report gives a different number, this record is the correct one. "
                     "The model may have changed after each stop, and conclusions reached after a stop were not re-checked by the harness.")
    if len(models) > 1:
        parts.append("Models used: " + ", ".join(f"{m} (${c:.2f})" for m, c in models.items()) + ".")
    if unfinished > 0:
        parts.append(f"Sub-agents: {sub['spawned']} started, {sub['completed']} completed; "
                     f"the work of {unfinished} did not finish, whatever this report says about it.")
    if rec["isError"]:
        parts.append("The session ended with an error.")
    return " ".join(parts)


def _strip_record(text):
    while RECORD_START in text and RECORD_END in text:
        a = text.index(RECORD_START)
        b = text.index(RECORD_END) + len(RECORD_END)
        text = text[:a].rstrip("\n") + "\n" + text[b:].lstrip("\n")
    return text


def _insert_html(text, block):
    """After the first <h1>, else right after <body>, else after <html>, else at the top; never before a doctype."""
    text = _strip_record(text)
    low = text.lower()
    i = low.find("</h1>")
    if i >= 0:
        cut = i + len("</h1>")
    else:
        cut = 0
        for tag in ("<body", "<html", "<!doctype"):
            j = low.find(tag)
            if j >= 0:
                cut = low.find(">", j) + 1
                break
    return text[:cut] + "\n" + block + "\n" + text[cut:]


def _insert_md(text, block):
    """After the first top-level heading outside a code fence, else at the top."""
    text = _strip_record(text)
    lines = text.split("\n")
    at, fenced = 0, False
    for n, line in enumerate(lines):
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
        elif not fenced and line.startswith("# "):
            at = n + 1
            break
    return "\n".join(lines[:at] + ["", block, ""] + lines[at:])


def _read_result(path):
    try:
        r, _ = json.JSONDecoder().raw_decode(path.read_text())
        return r
    except (OSError, json.JSONDecodeError):
        return None


def write_record(t):
    """Codex runs: the summary is rebuilt from the event stream and session files first.
Write harness-record.json for a finished run and, when a stop, model change, unfinished sub-agent,
    error or stopped first attempt happened, put the record at the top of the report and into
    findings.json (results copy only)."""
    r = _read_result(RESULTS / f"{t['id']}.json")
    events = RESULTS / f"{t['id']}.jsonl"
    if r is not None and r.get("agent") == "codex" and events.exists():
        wall_f = RESULTS / f"{t['id']}.wall"
        wall = float(wall_f.read_text()) if wall_f.exists() else r.get("duration_ms", 0) / 1000
        new = summarize_codex(events, wall, events.stat().st_mtime - wall - 60, r.get("exitCode", 0))
        # Only when this CODEX_HOME still holds the run's session files; otherwise keep the stored measurement
        if new["threads"]:
            for k in ("model", "reasoningEffort", "subagentsEnabled"):
                new[k] = r.get(k, new[k])
            new["modelUsage"] = r.get("modelUsage", new["modelUsage"])
            r = new
            (RESULTS / f"{t['id']}.json").write_text(json.dumps(r, indent=2) + "\n")
    if r is None:
        return None
    rec = run_record(r, _read_result(RESULTS / f"{t['id']}.attempt1.json"))
    dest = RESULTS / t["id"]
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "harness-record.json").write_text(json.dumps(rec, indent=2) + "\n")
    text = record_text(rec)
    # report.md / report.html; report-internal.md and report-client.* from audits before the single report
    for name in ("report.md", "report.html", "report-internal.md", "report-client.md", "report-client.html"):
        f = dest / name
        if not f.exists():
            continue
        body = f.read_text()
        if text is None:
            new = _strip_record(body)
        elif name.endswith(".html"):
            new = _insert_html(body, f"{RECORD_START}\n<p class=\"harness-record\"><strong>{html_escape(RECORD_LEAD)}</strong> "
                                     f"{html_escape(text)}</p>\n{RECORD_END}")
        else:
            new = _insert_md(body, f"{RECORD_START}\n> **{RECORD_LEAD}** {text}\n{RECORD_END}")
        if new != body:
            f.write_text(new)
    fj = dest / "findings.json"
    if fj.exists():
        try:
            data = json.loads(fj.read_text())
            if isinstance(data, dict) and data.get("harnessRecord") != rec:
                data["harnessRecord"] = rec
                fj.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
        except json.JSONDecodeError:
            pass
    return rec


def html_escape(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def stopped_empty(t):
    """True when a safety system stopped the run before any finding file was written."""
    try:
        r, _ = json.JSONDecoder().raw_decode((RESULTS / f"{t['id']}.json").read_text())
    except (OSError, json.JSONDecodeError):
        return False
    written = (RESULTS / t["id"] / "findings.json").exists() or any((RESULTS / t["id"] / "findings").glob("C-*.json"))
    return bool(r.get("safety_stops")) and not written


def status(targets):
    for t in targets:
        out = RESULTS / f"{t['id']}.json"
        findings = RESULTS / t["id"] / "findings.json"
        wall = RESULTS / f"{t['id']}.wall"
        if not out.exists() and not findings.exists():
            print(f"{t['id']:12} not run")
            continue
        wall_min = f"{int(wall.read_text()) / 60:.1f} min" if wall.exists() else "wall clock not recorded"
        if not out.exists():
            meta = f"{wall_min} · cost not recorded (claude output missing)"
        else:
            try:
                # Parse only the leading JSON object, tolerating hook output appended to old results
                r, _ = json.JSONDecoder().raw_decode(out.read_text())
                if r.get("agent") == "codex":
                    u = r.get("usage") or {}
                    meta = (f"{wall_min} · codex {r.get('model')}/{r.get('reasoningEffort')} · tokens in {u.get('input_tokens', 0) / 1e6:.1f}M "
                            f"(cached {u.get('cached_input_tokens', 0) / 1e6:.1f}M) out {u.get('output_tokens', 0) / 1e3:.0f}k "
                            f"· {(r.get('subagent_stats') or {}).get('spawned', 0)} sub-agents")
                    if r.get("errors"):
                        meta += f" · {len(r['errors'])} error events"
                else:
                    meta = f"{wall_min} · API {r.get('duration_api_ms', 0) / 60000:.1f} min · ${r.get('total_cost_usd', 0):.2f}"
                if r.get("is_error"):
                    meta += " · ended with an error"
                first = RESULTS / f"{t['id']}.attempt1.json"
                if first.exists():
                    try:
                        r1, _ = json.JSONDecoder().raw_decode(first.read_text())
                        spent = (f"{(r1.get('usage') or {}).get('input_tokens', 0) / 1e6:.1f}M tokens in" if r1.get("agent") == "codex"
                                 else f"${r1.get('total_cost_usd', 0):.2f}")
                        meta += f" · retried after a stopped attempt ({spent}, {r1.get('safety_stops', 0)} safety stops)"
                    except json.JSONDecodeError:
                        meta += " · retried after a stopped attempt"
                # Measured here, not taken from the report: sub-agent blocks and model fallbacks may not reach the main agent
                if r.get("safety_stops"):
                    meta += f" · safety stops: {r['safety_stops']}"
                sub = r.get("subagent_stats") or {}
                if sub.get("spawned", 0) > sub.get("completed", 0):
                    meta += f" · sub-agents {sub.get('completed', 0)}/{sub['spawned']} completed"
                models = r.get("modelUsage") or {}
                if len(models) > 1:
                    meta += " · models: " + ", ".join(f"{m} ${u.get('costUSD', 0):.2f}" for m, u in models.items())
            except json.JSONDecodeError:
                meta = f"{wall_min} · output is not JSON (may have failed midway, check the file)"
        if not findings.exists():
            # Findings are written one file each before findings.json is assembled, so a run that stopped late still has them
            parts = sorted((RESULTS / t["id"] / "findings").glob("C-*.json"))
            if parts:
                sev = []
                for f in parts:
                    try:
                        sev.append(json.loads(f.read_text()).get("severity"))
                    except json.JSONDecodeError:
                        sev.append("unreadable")
                counts = " ".join(f"{p}:{sev.count(p)}" for p in ("P0", "P1", "P2", "P3", "unreadable") if p != "unreadable" or p in sev)
                print(f"{t['id']:12} {meta} · findings.json not assembled; {len(parts)} finding files: {counts}")
            else:
                print(f"{t['id']:12} {meta} · no findings.json (stopped early; see the .json result and .stderr)")
            continue
        try:
            f = json.loads(findings.read_text())["findings"]
        except (json.JSONDecodeError, KeyError, TypeError) as e:
            print(f"{t['id']:12} {meta} · findings.json is invalid ({type(e).__name__}: {e})")
            continue
        counts = {p: sum(1 for x in f if x.get("severity") == p) for p in ("P0", "P1", "P2", "P3")}
        print(f"{t['id']:12} {meta} · " + " ".join(f"{k}:{v}" for k, v in counts.items()))


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in {"check", "prepare", "run", "status", "record", "loc", "scan"}:
        sys.exit(__doc__)
    cmd, ids = sys.argv[1], sys.argv[2:]
    targets = load_targets(ids)
    if cmd == "check":
        sys.exit(0 if check_tools(targets) else 1)
    if cmd == "status":
        return status(targets)
    if cmd == "record":
        for t in targets:
            rec = write_record(t)
            print(f"{t['id']:12} " + ("no result" if rec is None else
                  f"stops {rec['safetyStops']} · models {len(rec['models'])} · sub-agents {rec['subagents']['completed']}/{rec['subagents']['spawned']}"
                  + (" · written into reports" if record_text(rec) else " · nothing to disclose")))
        return
    if cmd in ("loc", "scan") and not shutil.which("scc"):
        sys.exit("scc required for lines audited: brew install scc")
    if cmd in ("run", "prepare") and not PLUGIN_DIR.exists():
        sys.exit("Run npm run build first")
    if cmd == "scan":
        print("Note: scan runs each target's build command, and the scanners that build or load target code (cargo clippy, "
              "cargo scout, slither, the Gradle wrapper, Move builds), only when BENCH_SCAN_BUILD=1; without it they are "
              "listed as skipped. Set it only in a VM, container or account without access to your credentials.")
    if cmd == "run":
        print("Note: the audit agent runs with Bash inside third-party repositories and may execute their build and install scripts. "
              "Run the benchmark in a VM, container or a user account without access to your credentials (see bench/README.md).")
        if AGENT == "codex":
            codex_setup()
        else:
            print(f"Claude Code config: {CLAUDE_CONFIG_DIR or '~/.claude (default account)'} "
                  "(set BENCH_CLAUDE_CONFIG_DIR to bill another account)")
    def one(t):
        print(f"\n== {t['id']} · {t['name']} @ {t['commit'][:8]}")
        try:
            # Before anything is deleted: a missing pinned toolchain must not cost the previous results
            toolchain_path(t)
        except ToolchainMissing as e:
            print(f"  {e}; not run")
            return
        if cmd == "run":
            clear_outputs(t)
        try:
            root = prepare(t, f"{t['id']}.measure" if cmd in ("loc", "scan") else None)
        except subprocess.CalledProcessError as e:
            # Remove the half-prepared checkout so a failed fetch (e.g. network loss) is not mistaken for a target
            shutil.rmtree(WORK / t["id"], ignore_errors=True)
            print(f"  {t['id']} prepare failed (check network access and the commit), not run: {e}")
            return
        if cmd == "run" and shutil.which("scc") and not (RESULTS / f"{t['id']}.loc.json").exists():
            # Lines audited are counted on the fresh checkout, before the audit adds PoC files
            measure.measure_loc(t, root, RESULTS / f"{t['id']}.loc.json")
        if cmd == "loc":
            rec = measure.measure_loc(t, root, RESULTS / f"{t['id']}.loc.json")
            print(f"  {t['id']} {rec['linesAudited']} lines in {rec['files']} files, main language {rec['mainLanguage']}"
                  + (f" · scope paths missing: {', '.join(rec['scopeMissing'])}" if rec["scopeMissing"] else ""))
            return
        if cmd == "scan":
            shutil.rmtree(RESULTS / f"{t['id']}.scan", ignore_errors=True)
            env = dict(os.environ)
            env.update(target_env(t, env))
            rec = measure.run_scanners(t, root, RESULTS / f"{t['id']}.scan", env)
            for x in rec["tools"]:
                if x.get("build"):
                    print(f"  {t['id']} {x['name']} (build): exit {x['exit']} · {x['seconds']} s")
                    continue
                n = "unknown format" if x["results"] is None else f"{x['results']} results" + (
                    f" ({x['resultsInScope']} in scope)" if x["resultsInScope"] is not None else "")
                gaps = f" · not analysed: {', '.join(x['notAnalysed'])}" if x.get("notAnalysed") else ""
                print(f"  {t['id']} {x['name']}: exit {x['exit']} · {x['seconds']} s · {n}{gaps}")
            for x in rec["skipped"]:
                print(f"  {t['id']} {x['name']}: skipped ({x['reason']})")
            return
        if cmd == "run":
            run_audit(t, root)
            # A run that a safety system stopped before writing anything is retried once on a fresh checkout,
            # with the same prompt; BENCH_RETRY=0 turns this off. The first attempt's result is kept for its cost
            if stopped_empty(t) and os.environ.get("BENCH_RETRY", "1") != "0":
                print(f"  {t['id']} stopped by a safety system before writing findings; retrying once")
                # keep the first attempt's result, stderr and wall clock for status and investigation
                for ext in ("json", "jsonl", "stderr", "wall"):
                    src = RESULTS / f"{t['id']}.{ext}"
                    if src.exists():
                        src.replace(RESULTS / f"{t['id']}.attempt1.{ext}")
                shutil.rmtree(RESULTS / t["id"], ignore_errors=True)
                try:
                    root = prepare(t)
                except subprocess.CalledProcessError as e:
                    shutil.rmtree(WORK / t["id"], ignore_errors=True)
                    # put the stopped attempt back as the target's result so status still shows its cost and stops
                    for ext in ("json", "jsonl", "stderr", "wall"):
                        moved = RESULTS / f"{t['id']}.attempt1.{ext}"
                        if moved.exists():
                            moved.replace(RESULTS / f"{t['id']}.{ext}")
                    print(f"  {t['id']} retry prepare failed, keeping the stopped attempt only: {e}")
                    write_record(t)
                    return
                run_audit(t, root)
            write_record(t)
            print(f"  {t['id']} done")

    with ThreadPoolExecutor(max_workers=int(os.environ.get("BENCH_JOBS", "1"))) as pool:
        list(pool.map(one, targets))
    if cmd == "run":
        print()
        status(targets)


if __name__ == "__main__":
    main()
