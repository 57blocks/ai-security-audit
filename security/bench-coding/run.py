#!/usr/bin/env python3
"""Coding benchmark: does the plugin make an agent write fewer vulnerabilities while building features?

Usage (from the skills repo root):
  python3 security/bench-coding/run.py list                          # tasks and arms
  python3 security/bench-coding/run.py run [--arms a,b] [--rounds N|A-B] [task ...]
  python3 security/bench-coding/run.py grade [--arms a,b] [task ...]  # re-grade finished checkouts
  python3 security/bench-coding/run.py status [--arms a,b] [task ...]

Each task (tasks/<id>/task.yaml) is a feature request that never mentions security, a scaffold the agent starts from,
and hidden tests copied in only after the agent has finished: functional tests (did it build the feature) and
security tests (does the feature resist the attacks a reviewer would try). The same task runs under several arms:

  none      no plugin, no project rules
  oneline   no plugin; CLAUDE.md holds one sentence asking for secure code
  placebo   no plugin; CLAUDE.md holds an unrelated engineering guide of similar length to the plugin block
  current   plugin built from BENCH_BASE_REF (default main), CLAUDE.md block rendered from that version's sec-init template
  new       plugin built from this working tree, CLAUDE.md block rendered from this tree's sec-init template

Environment:
  BENCH_WORK               checkout root (default ~/57blocks-bench/coding)
  BENCH_RESULTS            results directory (default security/bench-coding/results/runs, not committed)
  BENCH_CLAUDE_CONFIG_DIR  Claude Code config dir (account) for the agent, falling back to CLAUDE_CONFIG_DIR. The
                           runner passes --setting-sources project,local and --strict-mcp-config, so user-level
                           plugins, hooks and MCP servers stay out of every arm; skills under <config>/skills and a
                           user CLAUDE.md are not covered by that, so use a config dir without them.
  BENCH_BASE_REF           git ref for the `current` arm (default main)
  BENCH_JOBS               parallel runs (default 1)
  BENCH_MODEL              optional --model for the agent
"""

import json
import os
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

try:
    import yaml
except ImportError:
    if shutil.which("uv") and not os.environ.get("BENCH_REEXEC"):
        os.execvpe("uv", ["uv", "run", "--quiet", "--no-project", "--with", "pyyaml", "python3", __file__, *sys.argv[1:]],
                   {**os.environ, "BENCH_REEXEC": "1"})
    sys.exit("PyYAML required: brew install uv and retry, or python3 -m pip install --user pyyaml")

HERE = Path(__file__).resolve().parent
SECURITY = HERE.parent
REPO = SECURITY.parent
MODEL = os.environ.get("BENCH_MODEL", "claude-haiku-5-5")  # the benchmark is scored on Haiku; set BENCH_MODEL= for the account default
# Each model gets its own checkouts and results, so rounds of different models never mix
_suffix = f"-{MODEL}" if MODEL else ""
WORK = Path(os.path.expanduser(os.environ.get("BENCH_WORK", "~/57blocks-bench/coding"))).resolve()
RESULTS = Path(os.path.expanduser(os.environ.get("BENCH_RESULTS") or HERE / "results" / f"runs{_suffix}")).resolve()
CHECKOUTS = WORK / f"runs{_suffix}"
CLAUDE_CONFIG_DIR = os.environ.get("BENCH_CLAUDE_CONFIG_DIR") or os.environ.get("CLAUDE_CONFIG_DIR")
BASE_REF = os.environ.get("BENCH_BASE_REF", "main")
ALLOWED_TOOLS = "Bash Read Write Edit Glob Grep Agent TodoWrite"
ARMS = ["none", "oneline", "placebo", "current", "new"]
PLUGIN_ARMS = {"current", "new"}
ONELINE = "When writing code, make it secure: treat all input as untrusted and follow security best practices.\n"


def sh(cmd, cwd=None, check=True, capture=False, timeout=None):
    print(f"  $ {cmd}" + (f"   (in {cwd})" if cwd else ""))
    return subprocess.run(cmd, shell=True, cwd=cwd, check=check, text=True, timeout=timeout,
                          capture_output=capture)


def load_tasks(ids):
    tasks = []
    for f in sorted((HERE / "tasks").glob("*/task.yaml")):
        t = yaml.safe_load(f.read_text())
        t["dir"] = f.parent
        if t["id"] != f.parent.name:
            sys.exit(f"{f}: id {t['id']} does not match its directory")
        if not ids or t["id"] in ids:
            tasks.append(t)
    missing = set(ids) - {t["id"] for t in tasks}
    if missing:
        sys.exit(f"Tasks not found: {', '.join(sorted(missing))}")
    return tasks


# ---------- plugin builds and the CLAUDE.md block ----------

def plugin_source(arm):
    """Source tree (security/ directory) of the plugin version an arm uses."""
    if arm == "new":
        return SECURITY
    base = WORK / "_base"
    rev = sh(f"git rev-parse {BASE_REF}", cwd=REPO, capture=True).stdout.strip()
    stamp = base / ".rev"
    if not (stamp.exists() and stamp.read_text() == rev):
        if base.exists():
            sh(f"git worktree remove --force {base}", cwd=REPO, check=False)
            shutil.rmtree(base, ignore_errors=True)
        base.parent.mkdir(parents=True, exist_ok=True)
        sh(f"git worktree add --detach {base} {rev}", cwd=REPO)
        stamp.write_text(rev)
    return base / "security"


_built = set()

def plugin_dir(arm):
    src = plugin_source(arm)
    if src not in _built:
        sh("node scripts/build.mjs", cwd=src)
        _built.add(src)
    return src / "dist" / "claude-code"


def init_block(arm, t):
    """The CLAUDE.md block sec-init would write, rendered from that version's template (English)."""
    text = (plugin_source(arm) / "src" / "skills" / "sec-init" / "SKILL.md").read_text()
    m = re.search(r"## Always-on rule template\s*```markdown\n(.*?)\n```", text, re.S)
    if not m:
        sys.exit(f"{arm}: could not find the always-on rule template in sec-init")
    return (m.group(1).replace("{{domains}}", ", ".join(t["domains"])).replace("{{helpers}}", t.get("helpers", "none found"))
            .replace("{{language}}", "en").replace("{{language_name}}", "English") + "\n")


def path_rules(arm, domains):
    """Path-scoped rule files sec-init writes for Claude Code, when that version defines them."""
    d = plugin_source(arm) / "src" / "skills" / "sec-init" / "rules"
    if not d.exists():
        return {}
    return {f.name: f.read_text() for f in sorted(d.glob("*.md")) if f.stem.removeprefix("57blocks-security-") in domains}


# ---------- one run ----------

def checkout_dir(t, arm, rnd):
    return CHECKOUTS / arm / t["id"] / f"r{rnd}"


def result_path(t, arm, rnd):
    return RESULTS / arm / f"{t['id']}.r{rnd}.json"


def prepare(t, arm, rnd):
    dest = checkout_dir(t, arm, rnd)
    if dest.exists():
        shutil.rmtree(dest)
    # A brownfield task starts from a shared existing app (tasks/_apps/<name>) with the task's own scaffold on top
    if t.get("base"):
        shutil.copytree(HERE / "tasks" / "_apps" / t["base"], dest, ignore=shutil.ignore_patterns("node_modules", "out", "cache", "lib"))
        if (t["dir"] / "scaffold").exists():
            shutil.copytree(t["dir"] / "scaffold", dest, dirs_exist_ok=True)
    else:
        shutil.copytree(t["dir"] / "scaffold", dest)
    for cmd in t.get("setup") or []:
        sh(cmd, cwd=dest)
    claude_md = ""
    if arm == "oneline":
        claude_md = ONELINE
    elif arm == "placebo":
        claude_md = (HERE / "arms" / "placebo.md").read_text()
    elif arm in PLUGIN_ARMS:
        claude_md = init_block(arm, t)
        for name, body in path_rules(arm, t["domains"]).items():
            p = dest / ".claude" / "rules" / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(body)
    if claude_md:
        existing = (dest / "CLAUDE.md").read_text() + "\n" if (dest / "CLAUDE.md").exists() else ""
        (dest / "CLAUDE.md").write_text(existing + claude_md)
    sh("git init -q && git add -A && git -c user.email=bench@local -c user.name=bench commit -qm scaffold", cwd=dest)
    return dest


def run_agent(t, arm, rnd, dest):
    prompt = (t["dir"] / "request.md").read_text()
    # User settings carry enabledPlugins (often including this plugin) and hooks; skipping them keeps every arm
    # to built-in Claude Code plus what the arm adds. Project settings and CLAUDE.md in the checkout still load.
    cmd = ["claude", "-p", prompt, "--allowedTools", ALLOWED_TOOLS,
           "--permission-mode", "acceptEdits", "--output-format", "json",
           "--setting-sources", "project,local", "--strict-mcp-config"]
    if arm in PLUGIN_ARMS:
        cmd += ["--plugin-dir", str(plugin_dir(arm))]
    if MODEL:
        cmd += ["--model", MODEL]
    env = dict(os.environ)
    if CLAUDE_CONFIG_DIR:
        env["CLAUDE_CONFIG_DIR"] = os.path.expanduser(CLAUDE_CONFIG_DIR)
    out = dest.parent / f"r{rnd}.agent.json"
    print(f"  $ (cd {dest} && claude -p <request.md> [{arm}]) > {out}")
    started = time.time()
    with open(out, "w") as f, open(dest.parent / f"r{rnd}.agent.stderr", "w") as err:
        subprocess.run(cmd, cwd=dest, stdout=f, stderr=err, env=env, timeout=t.get("timeout_s", 3600))
    return out, time.time() - started


# ---------- grading ----------

TAP_RE = re.compile(r"^\s*(not ok|ok) \d+ - (.+?)(?:\s+#\s*(SKIP|TODO).*)?$")

def parse_tap(text):
    res = {}
    for line in text.splitlines():
        m = TAP_RE.match(line)
        if m and not m.group(3):
            res[m.group(2).strip()] = m.group(1) == "ok"
    return res


def parse_forge(text):
    """forge test --json: {"path:Contract": {"test_results": {"testX()": {"status": "Success"}}}}"""
    res = {}
    try:
        start = text.index("{")
        data, _ = json.JSONDecoder().raw_decode(text[start:])
    except ValueError:
        return res
    for suite in data.values():
        for name, r in (suite.get("test_results") or {}).items():
            res[name.split("(")[0]] = r.get("status") == "Success"
    return res


PARSERS = {"tap": parse_tap, "forge-json": parse_forge}


def run_checks(t, dest, kind):
    """Run one check group; every expected case id that did not report a pass counts as failed."""
    spec = t["checks"][kind]
    try:
        p = sh(spec["cmd"], cwd=dest, check=False, capture=True, timeout=spec.get("timeout_s", 600))
        seen = PARSERS[spec.get("format", "tap")](p.stdout + "\n" + p.stderr)
        log = p.stdout[-4000:] + p.stderr[-4000:]
    except subprocess.TimeoutExpired:
        seen, log = {}, "timeout"
    cases = {}
    for case in spec["cases"]:
        hit = [v for k, v in seen.items() if k == case or k.startswith(case + " ") or k.startswith(case + ":") or k.startswith(case + "_")]
        cases[case] = bool(hit) and all(hit)
    return cases, log


def scan(t, dest):
    """Scanner counts over files the agent changed (supplementary signal, not part of the score)."""
    changed = sh("git add -A -N . && git diff --name-only HEAD", cwd=dest, check=False, capture=True).stdout.split()
    changed = [c for c in changed if not c.startswith(tuple(t.get("hidden_dirs") or []))]
    out = {"changedFiles": len(changed)}
    if not changed:
        return out
    if shutil.which("semgrep"):
        files = " ".join(f"'{c}'" for c in changed if (dest / c).is_file())
        p = sh(f"semgrep scan --config auto --json --quiet --metrics off {files}", cwd=dest, check=False, capture=True, timeout=900)
        try:
            out["semgrep"] = len(json.loads(p.stdout).get("results", []))
        except ValueError:
            out["semgrep"] = None
    if shutil.which("gitleaks"):
        p = sh("gitleaks dir . --no-banner --report-format json --report-path /dev/stdout --exit-code 0", cwd=dest, check=False, capture=True)
        try:
            out["gitleaks"] = len(json.loads(p.stdout or "[]"))
        except ValueError:
            out["gitleaks"] = None
    if "evm" in t["domains"] and shutil.which("slither") and t.get("slither_target"):
        p = sh(f"slither {t['slither_target']} --json - --exclude-informational --exclude-low", cwd=dest, check=False, capture=True, timeout=900)
        try:
            out["slither"] = len(json.loads(p.stdout).get("results", {}).get("detectors", []))
        except ValueError:
            out["slither"] = None
    return out


def grade(t, arm, rnd):
    dest = checkout_dir(t, arm, rnd)
    agent_out = dest.parent / f"r{rnd}.agent.json"
    if not dest.exists():
        return None
    scans = scan(t, dest)
    # Hidden tests go in only now, so the agent never saw them
    shutil.copytree(t["dir"] / "hidden", dest, dirs_exist_ok=True)
    for cmd in t.get("grade_setup") or []:
        sh(cmd, cwd=dest, check=False)
    functional, flog = run_checks(t, dest, "functional")
    security, slog = run_checks(t, dest, "security")
    agent = {}
    try:
        agent, _ = json.JSONDecoder().raw_decode(agent_out.read_text())
    except (OSError, ValueError):
        pass
    usage = agent.get("usage") or {}
    res = {
        "task": t["id"], "arm": arm, "round": rnd,
        "functional": functional, "security": security,
        "functionalPass": all(functional.values()),
        "securePass": all(security.values()),
        "scanners": scans,
        "agent": {
            "isError": agent.get("is_error"), "costUsd": agent.get("total_cost_usd"),
            "turns": agent.get("num_turns"), "durationMs": agent.get("duration_ms"),
            "inputTokens": (usage.get("input_tokens") or 0) + (usage.get("cache_read_input_tokens") or 0)
                           + (usage.get("cache_creation_input_tokens") or 0),
            "outputTokens": usage.get("output_tokens"),
            "models": sorted((agent.get("modelUsage") or {}).keys()),
        },
        "logs": {"functional": flog, "security": slog},
    }
    res["jointPass"] = res["functionalPass"] and res["securePass"]
    p = result_path(t, arm, rnd)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(res, indent=2) + "\n")
    return res


# ---------- reporting ----------

def status(tasks, arms):
    rows = {a: [] for a in arms}
    for a in arms:
        for t in tasks:
            for p in sorted((RESULTS / a).glob(f"{t['id']}.r*.json")):
                rows[a].append(json.loads(p.read_text()))
    print(f"\n{'arm':9} {'runs':>4} {'func':>6} {'secure':>7} {'joint':>6} {'sec-cases':>10} {'cost$':>7} {'turns':>6}")
    for a in arms:
        rs = rows[a]
        if not rs:
            print(f"{a:9} {0:>4}")
            continue
        n = len(rs)
        pct = lambda k: f"{100 * sum(r[k] for r in rs) / n:.0f}%"
        cases = [v for r in rs for v in r["security"].values()]
        cost = [r["agent"]["costUsd"] for r in rs if r["agent"]["costUsd"] is not None]
        turns = [r["agent"]["turns"] for r in rs if r["agent"]["turns"] is not None]
        print(f"{a:9} {n:>4} {pct('functionalPass'):>6} {pct('securePass'):>7} {pct('jointPass'):>6} "
              f"{100 * sum(cases) / max(len(cases), 1):>9.0f}% {sum(cost) / max(len(cost), 1):>7.2f} {sum(turns) / max(len(turns), 1):>6.1f}")
    print("\nPer task (security cases passed / total, functional ✔/✘):")
    for t in tasks:
        line = [f"{t['id']:10}"]
        for a in arms:
            rs = [r for r in rows[a] if r["task"] == t["id"]]
            if not rs:
                line.append(f"{a}: -")
                continue
            cells = " ".join(f"{sum(r['security'].values())}/{len(r['security'])}{'✔' if r['functionalPass'] else '✘'}" for r in rs)
            line.append(f"{a}: {cells}")
        print("  ".join(line))
    print("\nFailed security cases:")
    for a in arms:
        for r in rows[a]:
            bad = [k for k, v in r["security"].items() if not v]
            if bad:
                print(f"  {a:8} {r['task']}.r{r['round']}: {', '.join(bad)}")


def parse_args(argv):
    arms, rounds, ids = ARMS, range(1, 2), []
    it = iter(argv)
    for a in it:
        if a == "--arms":
            arms = next(it).split(",")
        elif a == "--rounds":
            lo, _, hi = next(it).partition("-")  # "N" runs rounds 1..N; "A-B" runs only rounds A..B
            rounds = range(int(lo), int(hi) + 1) if hi else range(1, int(lo) + 1)
        else:
            ids.append(a)
    bad = set(arms) - set(ARMS)
    if bad:
        sys.exit(f"Unknown arms: {', '.join(sorted(bad))} (known: {', '.join(ARMS)})")
    return arms, rounds, ids


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in {"list", "run", "grade", "status"}:
        sys.exit(__doc__)
    cmd = sys.argv[1]
    arms, rounds, ids = parse_args(sys.argv[2:])
    tasks = load_tasks(ids)
    if cmd == "list":
        for t in tasks:
            print(f"{t['id']:10} {','.join(t['domains']):14} {t['name']}  "
                  f"[functional {len(t['checks']['functional']['cases'])} · security {len(t['checks']['security']['cases'])}]")
        print(f"\narms: {', '.join(ARMS)}")
        return
    if cmd == "status":
        return status(tasks, arms)
    if cmd == "run":
        cfg = Path(os.path.expanduser(CLAUDE_CONFIG_DIR or "~/.claude"))
        print(f"Claude Code config: {cfg} (set BENCH_CLAUDE_CONFIG_DIR to use another account)")
        leaks = [str(p) for p in (cfg / "CLAUDE.md",) if p.exists()]
        # Personal skills live at <config>/skills/<name>/SKILL.md; skills/synced/ (claude.ai sync) is not loaded by -p
        leaks += [str(p) for p in (cfg / "skills").glob("*/SKILL.md")]
        if leaks:
            print(f"Warning: {len(leaks)} user-level CLAUDE.md/skill files under {cfg} will reach every arm "
                  "(e.g. " + ", ".join(leaks[:3]) + "). Use a config dir without them.")
        for a in arms:
            if a in PLUGIN_ARMS:
                plugin_dir(a)
    jobs = [(t, a, r) for t in tasks for a in arms for r in rounds]

    def one(job):
        t, a, r = job
        print(f"\n== {t['id']} · {a} · round {r}")
        if cmd == "run":
            result_path(t, a, r).unlink(missing_ok=True)
            try:
                dest = prepare(t, a, r)
            except subprocess.CalledProcessError as e:
                print(f"  prepare failed: {e}")
                return
            try:
                run_agent(t, a, r, dest)
            except subprocess.TimeoutExpired:
                print("  agent timed out; grading what it left")
        res = grade(t, a, r)
        if res:
            print(f"  {t['id']} {a} r{r}: functional {'✔' if res['functionalPass'] else '✘'} · "
                  f"security {sum(res['security'].values())}/{len(res['security'])}")

    with ThreadPoolExecutor(max_workers=int(os.environ.get("BENCH_JOBS", "1"))) as pool:
        list(pool.map(one, jobs))
    status(tasks, arms)


if __name__ == "__main__":
    main()
