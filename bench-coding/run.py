#!/usr/bin/env python3
"""Coding benchmark: does the plugin make an agent write fewer vulnerabilities while building features?

Usage (from the skills repo root):
  python3 bench-coding/run.py list                          # tasks and arms
  python3 bench-coding/run.py run [--arms a,b] [--rounds N|A-B] [task ...]
  python3 bench-coding/run.py grade [--arms a,b] [task ...]  # re-grade finished checkouts
  python3 bench-coding/run.py status [--arms a,b] [task ...]

Each task (tasks/<id>/task.yaml) is a feature request that never mentions security, a scaffold the agent starts from,
and hidden tests copied in only after the agent has finished: functional tests (did it build the feature) and
security tests (does the feature resist the attacks a reviewer would try). The same task runs under several arms:

  none      no plugin, no project rules
  oneline   no plugin; CLAUDE.md holds one sentence asking for secure code
  placebo   no plugin; CLAUDE.md holds an unrelated engineering guide of similar length to the plugin block
  current   plugin built from BENCH_BASE_REF (default main), CLAUDE.md block rendered from that version's sec-init template
  new       plugin built from this working tree, CLAUDE.md block rendered from this tree's sec-init template

With BENCH_AGENT=codex the same tasks run under Codex CLI (`codex exec`). Codex has no plugins, skills or path-scoped
rules here, so each arm's text goes into AGENTS.md instead of CLAUDE.md: oneline and placebo as above; current/new get
the rendered sec-init block with {{trigger_tables}} filled by the bodies of that version's path-rule files for the
task's domains (appended after the block when an older template has no placeholder), and that version's built
dist/codex/skills installed in the run's CODEX_HOME. Each codex run also gets a throwaway HOME (r<n>.home).

Environment:
  BENCH_WORK               checkout root (default ~/57blocks-bench/coding)
  BENCH_RESULTS            results directory (default bench-coding/results/runs, not committed)
  BENCH_CLAUDE_CONFIG_DIR  Claude Code config dir (account) for the agent, falling back to CLAUDE_CONFIG_DIR. The
                           runner passes --setting-sources project,local and --strict-mcp-config, so user-level
                           plugins, hooks and MCP servers stay out of every arm; skills under <config>/skills and a
                           user CLAUDE.md are not covered by that, so use a config dir without them.
  BENCH_BASE_REF           git ref for the `current` arm (default main)
  BENCH_JOBS               parallel runs (default 1)
  BENCH_MODEL              model for the agent (claude default claude-haiku-5-5, BENCH_MODEL= for the account default;
                           codex default: none, i.e. the account default)
  BENCH_AGENT              claude (default) or codex. Checkouts and results: runs[-<model>] for claude,
                           runs-codex-<model or default> for codex
  BENCH_CODEX_HOME_SRC     codex only: directory whose auth.json is copied into a fresh CODEX_HOME per run
                           (default ~/.codex). Nothing else from it (config.toml, AGENTS.md, skills, MCP) is copied.
                           HOME is a fresh r<n>.home; PATH (nvm node, ~/.foundry/bin) and proxy variables are passed on.
"""

import functools
import json
import os
import re
import shutil
import subprocess
import sys
import threading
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
REPO = SECURITY
AGENT = os.environ.get("BENCH_AGENT", "claude")
if AGENT not in {"claude", "codex"}:
    sys.exit(f"BENCH_AGENT must be claude or codex, not {AGENT!r}")
if AGENT == "claude":
    MODEL = os.environ.get("BENCH_MODEL", "claude-haiku-5-5")  # the benchmark is scored on Haiku; set BENCH_MODEL= for the account default
    # Each model gets its own checkouts and results, so rounds of different models never mix
    _suffix = f"-{MODEL}" if MODEL else ""
else:
    MODEL = os.environ.get("BENCH_MODEL", "")  # never a claude model name; empty means the codex account default
    _suffix = f"-codex-{MODEL or 'default'}"
WORK = Path(os.path.expanduser(os.environ.get("BENCH_WORK", "~/57blocks-bench/coding"))).resolve()
RESULTS = Path(os.path.expanduser(os.environ.get("BENCH_RESULTS") or HERE / "results" / f"runs{_suffix}")).resolve()
CHECKOUTS = WORK / f"runs{_suffix}"
CLAUDE_CONFIG_DIR = os.environ.get("BENCH_CLAUDE_CONFIG_DIR") or os.environ.get("CLAUDE_CONFIG_DIR")
CODEX_HOME_SRC = Path(os.path.expanduser(os.environ.get("BENCH_CODEX_HOME_SRC") or "~/.codex"))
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
    """Source tree of the plugin version an arm uses (the repository root; security/ in versions before the move)."""
    if arm == "new":
        return SECURITY
    with _base_lock:
        return _base_source()


_base_lock = threading.Lock()


@functools.cache
def _base_source():
    """Check out BASE_REF once per process, so parallel jobs never see the worktree replaced under them."""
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
    return base / "security" if (base / "security" / "src").is_dir() else base


_built = set()

def plugin_dir(arm):
    src = plugin_source(arm)
    if src not in _built:
        sh("node scripts/build.mjs", cwd=src)
        _built.add(src)
    return src / "dist" / "claude-code"


def block_template(arm):
    text = (plugin_source(arm) / "src" / "skills" / "sec-init" / "SKILL.md").read_text()
    m = re.search(r"## Always-on rule template\s*```markdown\n(.*?)\n```", text, re.S)
    if not m:
        sys.exit(f"{arm}: could not find the always-on rule template in sec-init")
    return m.group(1)


def trigger_tables(arm, domains):
    """Bodies of the task domains' path-rule files without frontmatter, one blank line apart (what AGENTS.md gets)."""
    bodies = [strip_frontmatter(b) for b in path_rules(arm, domains).values()]
    return "\n".join(b if b.endswith("\n") else b + "\n" for b in bodies)


def init_block(arm, t):
    """The CLAUDE.md block sec-init would write (AGENTS.md block under codex), rendered from that version's template
    (English). {{trigger_tables}} is dropped for claude, which loads the rule files per path, and filled with the
    domains' rule bodies for codex. Older templates without the placeholder render unchanged."""
    block = block_template(arm)
    tables = trigger_tables(arm, t["domains"]) if AGENT == "codex" else ""
    block = block.replace("{{trigger_tables}}\n", tables).replace("{{trigger_tables}}", tables)
    return (block.replace("{{domains}}", ", ".join(t["domains"])).replace("{{helpers}}", t.get("helpers", "none found"))
            .replace("{{language}}", "en").replace("{{language_name}}", "English") + "\n")


def path_rules(arm, domains):
    """Path-scoped rule files sec-init writes for Claude Code, when that version defines them."""
    d = plugin_source(arm) / "src" / "skills" / "sec-init" / "rules"
    if not d.exists():
        return {}
    return {f.name: f.read_text() for f in sorted(d.glob("*.md")) if f.stem.removeprefix("57blocks-security-") in domains}


def strip_frontmatter(text):
    m = re.match(r"---\n.*?\n---\n", text, re.S)
    return text[m.end():] if m else text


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
        if AGENT == "codex":
            # Codex has no path-scoped rules: init_block put the rule bodies at {{trigger_tables}}; a template
            # without that placeholder (an older BENCH_BASE_REF) gets them appended after the block instead
            if "{{trigger_tables}}" not in block_template(arm) and path_rules(arm, t["domains"]):
                claude_md += "\n" + trigger_tables(arm, t["domains"])
        for name, body in path_rules(arm, t["domains"]).items() if AGENT == "claude" else ():
            p = dest / ".claude" / "rules" / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(body)
    if claude_md:
        md = "AGENTS.md" if AGENT == "codex" else "CLAUDE.md"
        existing = (dest / md).read_text() + "\n" if (dest / md).exists() else ""
        (dest / md).write_text(existing + claude_md)
    sh("git init -q && git add -A && git -c user.email=bench@local -c user.name=bench commit -qm scaffold", cwd=dest)
    return dest


def run_agent(t, arm, rnd, dest):
    if AGENT == "codex":
        return run_codex(t, arm, rnd, dest)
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


CODEX_TOOL_ITEMS = {"command_execution", "file_change", "mcp_tool_call", "web_search", "collab_tool_call"}


# Errors that mean the service stopped the agent (limits, overload, network), not that the agent failed the task
CODEX_API_STOP = re.compile(r"rate.?limit|usage.?limit|quota|429|5\d\d|overload|unavailable|stream disconnected|timed? ?out|connection", re.I)


def summarize_codex(jsonl, duration_s, exit_code):
    """Summary in the shape grade() reads from claude's JSON output.

    num_turns: tool calls (completed command_execution, file_change, mcp_tool_call, web_search, collab_tool_call items)
    plus one per completed turn for the final answer, close to claude's count of assistant messages.
    usage: sum of turn.completed usage; codex input_tokens already include cached_input_tokens, and output_tokens
    include reasoning_output_tokens, so total_tokens = input_tokens + output_tokens.
    """
    usage = {"input_tokens": 0, "cached_input_tokens": 0, "output_tokens": 0, "reasoning_output_tokens": 0}
    tools, turns, result, session, error, items = 0, 0, None, None, None, {}
    for line in jsonl.read_text(errors="replace").splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        kind = ev.get("type")
        if kind == "thread.started":
            session = ev.get("thread_id")
        elif kind == "turn.completed":
            turns += 1
            for k in usage:
                usage[k] += (ev.get("usage") or {}).get(k) or 0
        elif kind == "turn.failed":
            error = (ev.get("error") or {}).get("message") or "turn failed"
        elif kind == "error":
            error = ev.get("message") or "error"
        elif kind == "item.completed":
            item = ev.get("item") or {}
            items[item.get("type")] = items.get(item.get("type"), 0) + 1
            if item.get("type") in CODEX_TOOL_ITEMS:
                tools += 1
            elif item.get("type") == "agent_message":
                result = item.get("text")
    usage["total_tokens"] = usage["input_tokens"] + usage["output_tokens"]
    return {"agent": "codex", "num_turns": tools + turns, "tool_calls": tools, "items": items, "usage": usage,
            "total_cost_usd": None, "duration_ms": int(duration_s * 1000), "result": result, "session_id": session,
            "is_error": bool(error) or exit_code != 0, "error": error, "exit_code": exit_code, "model": MODEL or None,
            # Same fields claude sets when the API stops the agent, so status() leaves these runs out
            **({"terminal_reason": "api_error", "api_error": error} if error and CODEX_API_STOP.search(error) else {})}


def codex_skills(arm):
    """dist/codex/skills of the arm's plugin version, built like plugin_dir() builds it for claude."""
    plugin_dir(arm)
    return plugin_source(arm) / "dist" / "codex" / "skills"


def user_tool_dirs():
    """PATH entries under the real home (nvm node, ~/.foundry/bin, ~/.cargo/bin, ...), in the runner's order."""
    home = str(Path.home()) + os.sep
    # dirs uv prepends for the PyYAML re-exec (its cache and managed python) are left out
    dirs = [d for d in os.environ.get("PATH", "").split(os.pathsep)
            if d.startswith(home) and "/.cache/uv/" not in d and "/.local/share/uv/" not in d]
    for d in (os.environ.get("NVM_BIN"), str(Path.home() / ".foundry" / "bin")):
        if d and d not in dirs and Path(d).is_dir():
            dirs.append(d)
    return list(dict.fromkeys(dirs))


def seed_home(user_home):
    """Make the throwaway HOME usable for tools without giving it any user content.

    codex runs commands with `zsh -lc`; /etc/zprofile's path_helper moves system dirs (and Homebrew's node) ahead of
    the inherited PATH, so a .zprofile puts the user-tool dirs back in front. Foundry's compiler cache
    (~/Library/Application Support/svm) is hard-linked in so forge does not download solc on every run."""
    line = 'export PATH="' + os.pathsep.join(user_tool_dirs()) + ':$PATH"\n'
    for name in (".zprofile", ".bash_profile"):
        (user_home / name).write_text(line)
    svm = Path.home() / "Library" / "Application Support" / "svm"
    if svm.is_dir():
        target = user_home / "Library" / "Application Support" / "svm"
        target.parent.mkdir(parents=True, exist_ok=True)

        def link(src, dst):
            try:
                os.link(src, dst)
            except OSError:
                shutil.copy2(src, dst)
        shutil.copytree(svm, target, copy_function=link, symlinks=True)


def codex_env(codex_home, user_home):
    """The runner's environment with HOME and CODEX_HOME replaced. `zsh -lc` no longer reads the user's profile, so
    the PATH (node via nvm, ~/.foundry/bin) and proxy settings it would have set come from this process instead."""
    env = dict(os.environ)
    path = env.get("PATH", "").split(os.pathsep)
    env["PATH"] = os.pathsep.join(user_tool_dirs() + [d for d in path if d not in user_tool_dirs()])
    for name in ("http_proxy", "https_proxy", "all_proxy", "no_proxy"):
        value = env.get(name) or env.get(name.upper())
        if value:
            env[name] = env[name.upper()] = value
    env.update({"HOME": str(user_home), "CODEX_HOME": str(codex_home)})
    env.pop("ZDOTDIR", None)
    return env


def run_codex(t, arm, rnd, dest):
    prompt = (t["dir"] / "request.md").read_text()
    # A fresh CODEX_HOME holding only auth.json: no user config.toml, AGENTS.md, skills, MCP servers or history.
    # It sits beside the checkout, outside the sandbox's writable root and outside the graded diff.
    home = dest.parent / f"r{rnd}.codex-home"
    shutil.rmtree(home, ignore_errors=True)
    home.mkdir(parents=True)
    shutil.copy2(CODEX_HOME_SRC / "auth.json", home / "auth.json")
    if arm in PLUGIN_ARMS:
        # Plugin arms get the arm's built codex skills where codex 0.172 loads user skills ($CODEX_HOME/skills)
        shutil.copytree(codex_skills(arm), home / "skills")
    # A throwaway HOME, so ~/.claude, ~/.codex, plugin marketplaces and the user's shell profile are not reachable
    # through home-relative paths. It is writable (--add-dir) for npm/forge/solc caches.
    user_home = dest.parent / f"r{rnd}.home"
    shutil.rmtree(user_home, ignore_errors=True)
    user_home.mkdir(parents=True)
    seed_home(user_home)
    cmd = ["codex", "exec", "--json", "--skip-git-repo-check", "--ignore-user-config", "-s", "workspace-write",
           "-c", "sandbox_workspace_write.network_access=true", "--add-dir", str(user_home)]
    if MODEL:
        cmd += ["-m", MODEL]
    cmd.append(prompt)
    env = codex_env(home, user_home)
    jsonl = dest.parent / f"r{rnd}.agent.jsonl"
    out = dest.parent / f"r{rnd}.agent.json"
    print(f"  $ (cd {dest} && HOME={user_home} CODEX_HOME={home} codex exec --json ... <request.md> [{arm}]) > {jsonl}")
    started = time.time()
    code = None
    try:
        with open(jsonl, "w") as f, open(dest.parent / f"r{rnd}.agent.stderr", "w") as err:
            code = subprocess.run(cmd, cwd=dest, stdin=subprocess.DEVNULL, stdout=f, stderr=err, env=env,
                                  timeout=t.get("timeout_s", 3600)).returncode
    finally:
        # On a timeout the partial stream is still summarized, then the TimeoutExpired propagates as for claude
        out.write_text(json.dumps(summarize_codex(jsonl, time.time() - started, code), indent=2) + "\n")
    return out, time.time() - started


# ---------- grading ----------

TAP_RE = re.compile(r"^\s*(not ok|ok) \d+ - (.+?)(?:\s+#\s*(SKIP|TODO).*)?$")

def parse_tap(text):
    res = {}
    for line in text.splitlines():
        m = TAP_RE.match(line)
        if m and not m.group(3):
            name = m.group(2).strip()
            res[name] = res.get(name, True) and m.group(1) == "ok"  # a failure under a repeated name sticks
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
            key = name.split("(")[0]
            res[key] = res.get(key, True) and r.get("status") == "Success"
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
    sh("git add -A -N .", cwd=dest, check=False, capture=True)
    changed = subprocess.run(["git", "diff", "--name-only", "-z", "HEAD"], cwd=dest, capture_output=True, text=True).stdout.split("\0")
    changed = [c for c in changed if c]
    changed = [c for c in changed if not c.startswith(tuple(t.get("hidden_dirs") or []))]
    out = {"changedFiles": len(changed)}
    if not changed:
        return out
    if shutil.which("semgrep"):
        files = [c for c in changed if (dest / c).is_file()]
        p = subprocess.run(["semgrep", "scan", "--config", "p/default", "--json", "--quiet", "--metrics", "off", "--", *files],
                           cwd=dest, capture_output=True, text=True, timeout=900)
        try:
            out["semgrep"] = len(json.loads(p.stdout).get("results", []))
        except ValueError:
            out["semgrep"] = None
    if shutil.which("gitleaks"):
        p = sh("gitleaks dir . --no-banner --report-format json --report-path /dev/stdout --exit-code 0", cwd=dest, check=False, capture=True)
        try:
            # gitleaks scans the tree; keep only findings in files the agent changed, like the other counts
            mine = set(changed)
            out["gitleaks"] = sum(1 for f in json.loads(p.stdout or "[]") if f.get("File") in mine)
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
            # Set when the API stopped the agent (rate or usage limit, overload): the run measures nothing and is redone
            "apiError": agent.get("api_error_status") or (agent.get("api_error") if agent.get("terminal_reason") == "api_error" else None),
            "turns": agent.get("num_turns"), "durationMs": agent.get("duration_ms"),
            "inputTokens": (usage.get("input_tokens") or 0) + (usage.get("cache_read_input_tokens") or 0)
                           + (usage.get("cache_creation_input_tokens") or 0),
            "outputTokens": usage.get("output_tokens"),
            "models": sorted((agent.get("modelUsage") or {}).keys()),
        },
        "logs": {"functional": flog, "security": slog},
    }
    if AGENT == "codex":
        res["agent"].update({"agent": "codex", "totalTokens": usage.get("total_tokens"),
                             "models": [agent["model"]] if agent.get("model") else []})
    res["jointPass"] = res["functionalPass"] and res["securePass"]
    p = result_path(t, arm, rnd)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(res, indent=2) + "\n")
    return res


# ---------- reporting ----------

def status(tasks, arms):
    rows, aborted = {a: [] for a in arms}, []
    for a in arms:
        for t in tasks:
            for p in sorted((RESULTS / a).glob(f"{t['id']}.r*.json")):
                r = json.loads(p.read_text())
                (aborted if r["agent"].get("apiError") else rows[a]).append(r)
    # Codex reports no cost, so its runs are compared by tokens (thousands, summed over the run)
    money = "ktok" if AGENT == "codex" else "cost$"
    print(f"\n{'arm':9} {'runs':>4} {'func':>6} {'secure':>7} {'joint':>6} {'sec-cases':>10} {money:>7} {'turns':>6}")
    for a in arms:
        rs = rows[a]
        if not rs:
            print(f"{a:9} {0:>4}")
            continue
        n = len(rs)
        pct = lambda k: f"{100 * sum(r[k] for r in rs) / n:.0f}%"
        cases = [v for r in rs for v in r["security"].values()]
        if AGENT == "codex":
            cost = [r["agent"]["totalTokens"] / 1000 for r in rs if r["agent"].get("totalTokens") is not None]
        else:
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
    if aborted:
        print("\nLeft out, the API stopped the agent (re-run these rounds):")
        for r in aborted:
            print(f"  {r['arm']:8} {r['task']}.r{r['round']}: {r['agent']['apiError']}")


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
    if cmd == "run" and AGENT == "codex":
        if not (CODEX_HOME_SRC / "auth.json").exists():
            sys.exit(f"No {CODEX_HOME_SRC / 'auth.json'}: run `codex login` or set BENCH_CODEX_HOME_SRC")
        print(f"Codex auth: {CODEX_HOME_SRC / 'auth.json'} (copied into a fresh CODEX_HOME per run; "
              f"model {MODEL or 'account default'})")
        leaks = [str(p) for p in (CODEX_HOME_SRC / "AGENTS.md", CODEX_HOME_SRC / "AGENTS.override.md") if p.exists()]
        leaks += [str(p) for p in Path(os.path.expanduser("~/.agents/skills")).glob("*/SKILL.md")]
        if leaks:
            print(f"Warning: found user-level codex instructions/skills ({', '.join(leaks[:3])}). Files under "
                  f"{CODEX_HOME_SRC} are not copied and HOME is replaced per run, so isolation relies on CODEX_HOME and HOME "
                  "pointing at the per-run copies.")
        for a in arms:
            if a in PLUGIN_ARMS:
                plugin_dir(a)  # build the arm's plugin once, before parallel jobs (its dist/codex/skills is installed)
    elif cmd == "run":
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
