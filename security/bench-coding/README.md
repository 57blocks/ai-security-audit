# Coding benchmark

Measures whether the plugin makes an agent **write fewer vulnerabilities while building features**. It is separate from `../bench/`, which measures audit recall; nothing here reads or changes that benchmark.

Each task is a feature request that never mentions security, plus a scaffold the agent starts from. After the agent finishes, hidden tests are copied in:
- **functional** tests: did it build what was asked;
- **security** tests: does it resist the attacks a reviewer would try (one case per trap).

The same task runs under several arms, and the score that matters is the **joint pass**: functional and secure at once. Security guidance that breaks features is not a win.

## Layout
| Path | Contents |
|---|---|
| `tasks/<id>/task.yaml` | Domains, setup commands, check commands and case ids, and a `traps:` map naming what each security case stands for (never shown to the agent) |
| `tasks/<id>/request.md` | The prompt the agent gets. It describes the feature only |
| `tasks/<id>/scaffold/` | Starting project, copied fresh for every run |
| `tasks/<id>/hidden/` | Grading tests, copied over the checkout only after the agent has finished |
| `arms/placebo.md` | Unrelated engineering guide of similar length to the plugin's CLAUDE.md block |
| `run.py` | Runner and grader |
| `results/runs/` | Per-run JSON (not committed) |

## Arms
| Arm | What the agent gets |
|---|---|
| `none` | Nothing beyond the scaffold |
| `oneline` | One sentence in CLAUDE.md asking for secure code |
| `placebo` | `arms/placebo.md` in CLAUDE.md |
| `current` | Plugin built from `BENCH_BASE_REF` (default `main`), plus the CLAUDE.md block rendered from that version's `sec-init` template, plus its path rules if it has any |
| `new` | The same, built from this working tree |

Every run uses `--setting-sources project,local --strict-mcp-config`, so user-level plugins, hooks and MCP servers do not reach any arm. Skills under the config dir's `skills/` and a user `CLAUDE.md` are not covered by that; the runner warns when it finds them.

## Running
From the repository root:

```bash
python3 security/bench-coding/run.py list
BENCH_CLAUDE_CONFIG_DIR=~/.claude-team python3 security/bench-coding/run.py run --arms none,current,new --rounds 2
python3 security/bench-coding/run.py status --arms none,current,new
python3 security/bench-coding/run.py grade web-c1      # re-grade existing checkouts after changing hidden tests
```

Checkouts go under `~/57blocks-bench/coding/runs[-<model>]/<arm>/<task>/r<n>` (`BENCH_WORK` overrides the root), results under `results/runs[-<model>]/`. `BENCH_JOBS` runs jobs in parallel.

**Model.** The benchmark is scored on **Claude Haiku 5.5** (`claude-haiku-5-5`), the runner's default. `BENCH_MODEL` overrides it, and `BENCH_MODEL=` uses the account default. Each model's checkouts and results are kept apart. The small greenfield tasks (`web-c1`, `evm-c1`) are passed almost fully without the plugin, by Opus and Sonnet (every case) and by Haiku (18 of 19). They remain as smoke tasks that catch functional regressions, but they do not measure gain.

**Codex.** `BENCH_AGENT=codex` runs the same tasks under Codex CLI: `codex exec --json --skip-git-repo-check --ignore-user-config -s workspace-write -c sandbox_workspace_write.network_access=true [-m $BENCH_MODEL] <request.md>` in the checkout. With no `BENCH_MODEL`, it uses the account default model; claude model names are never passed. Each run gets a fresh `CODEX_HOME` (`r<n>.codex-home/` beside the checkout) that holds only a copy of `auth.json` from `BENCH_CODEX_HOME_SRC` (default `~/.codex`), and a throwaway, writable `HOME` (`r<n>.home/`). User `config.toml`, `AGENTS.md`, skills, MCP servers, `~/.claude` and plugin marketplaces are therefore not reachable through `~`; Codex still installs its own bundled system skills. Because the login shell no longer reads the user's profile, the runner passes on `PATH` and the proxy variables. It also writes a `.zprofile` in that HOME that puts the user-tool directories (nvm node, `~/.foundry/bin`, ...) back in front after `path_helper` reorders them, and hard-links Foundry's solc cache into it. The sandbox limits writes only, so absolute paths elsewhere on the disk stay readable; run in a container or as a separate user for full isolation. Arms write to `AGENTS.md` instead of `CLAUDE.md`: `oneline` and `placebo` write the same text as for Claude; `current`/`new` write the rendered sec-init block with `{{trigger_tables}}` filled by the bodies of the task domains' rule files, since Codex has no path-scoped rules, and get that version's built `dist/codex/skills/*` in `$CODEX_HOME/skills`. The other arms get no plugin skills. The event stream is saved to `r<n>.agent.jsonl` and summarized in `r<n>.agent.json`. Turns are tool calls plus one per completed turn, and tokens are the sum of `turn.completed` usage. Codex reports no cost, so `status` shows a `ktok` column (total tokens / 1000) in place of `cost$`. Results go to `results/runs-codex-<model or default>/`.

**Brownfield tasks.** Gain is measured on tasks that add a feature to an existing project. A task sets `base: <app>`: the checkout starts from `tasks/_apps/<app>/`, which excludes `node_modules/`, `lib/`, `out/` and `cache/`, and the task's own `scaffold/` is laid on top. Its traps are not textbook. They depend on the project's own conventions (scoping helpers, soft delete, roles, units) or on less common mistakes (raw-body webhook signatures, races across an `await`, SSRF through redirects, fee-on-transfer tokens, stale oracle prices, signature domains). Calibrate a new task with the `none` arm: Haiku should pass its functional tests and fail a good share of its security cases.

> The agent runs unattended with Bash and installs packages (`npm install`, `forge install`). Run it in a VM, a container or an account that cannot read your credentials.

## Scoring
- Per run: `functionalPass` (all functional cases), `securePass` (all security cases), `jointPass` (both), and the share of security cases passed.
- Cost, turns and tokens are recorded for each run, with no threshold on them.
- Scanner counts (semgrep, gitleaks, slither) over the files the agent changed are a supplementary signal, not part of the score.
- Acceptance for a plugin change, fixed before running:
  - `new` beats `current` on joint pass by 15 points or more;
  - functional pass drops by 5 points at most;
  - `new` beats `placebo`;
  - two rounds per task.

## Writing a task
- The request describes the feature as a product owner would and never names a security property. What it does state, such as who may see what, is functional, so a test of exactly that stated rule goes under functional.
- A trap must hinge on something that is neither in the request nor obvious from reading the scaffold, such as an unbounded amount, a sort parameter reaching SQL, a second `initialize`, or a token that returns `false`.
- Pin the interface the hidden tests use (`createApp(db)`, `contract Vault is IVault`) in the request or the scaffold, so a failed test means the behaviour is wrong, not that a name is.
- Before committing a task, check that the hidden tests tell implementations apart. Write two in a scratch copy:
  - a careful one, which must pass every case;
  - a plausible naive one, which must pass functional and fail most security cases.

  Make sure each security case fails for at least one plausible mistake.
- Derive traps from issue classes our audits keep finding. Never copy a `bench/expected/` answer key.
