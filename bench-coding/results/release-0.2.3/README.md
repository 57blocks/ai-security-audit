# Coding benchmark: release round (2026-12)

Held-out tasks only: s-series (traps inside the plugin's trigger tables: web-s1..s4, evm-s1..s4) and o-series (traps outside them: web-o1, web-o2, evm-o1, evm-o2). Arms `none` (no plugin) and `current` (plugin built from commit `163a5d4` with its sec-init CLAUDE.md / AGENTS.md block), two rounds per task. Runs on 2026-12-26 and 2026-12-27; see [SPEC.md](../../../bench/SPEC.md#coding-benchmark-release-round) and [README.md](../../README.md).

| Tool | Model | Task series | Joint pass without plugin | Joint pass with plugin | Functional pass without | Functional pass with | Cost ratio |
|---|---|---|---|---|---|---|---|
| Claude Code | Claude Sonnet 5.5 | s (8 tasks × 2) | 11 / 16 (69%) | 15 / 16 (94%) | 16 / 16 | 16 / 16 | 1.15 |
| Claude Code | Claude Sonnet 5.5 | o (4 tasks × 2) | 6 / 8 (75%) | 6 / 8 (75%) | 8 / 8 | 8 / 8 | 1.10 |
| Codex CLI 0.172.0 | account default | s (8 tasks × 2) | 8 / 16 (50%) | 16 / 16 (100%) | 16 / 16 | 16 / 16 | 1.10 (tokens) |
| Codex CLI 0.172.0 | account default | o (4 tasks × 2) | 8 / 8 (100%) | 7 / 8 (88%) | 8 / 8 | 8 / 8 | 1.05 (tokens) |

Joint pass: every functional and every security case of the task passes. Cost ratio: `current` over `none`; Claude Code reports cost in USD (total $13.18 for the 48 Sonnet runs), Codex reports no cost, so its ratio uses total tokens.

## Known limits
- Two rounds per task: one run moves an o-series rate by 12 points and an s-series rate by 6.
- The o-series measures traps the trigger tables do not name; the plugin gives no gain there in this round (Sonnet equal, Codex one run lower).
- The Claude Code account's config directory holds organization-synced general skills (documents, spreadsheets, research; none about security). The runner cannot exclude them; both arms load the same set.
- Codex ran with its account default model; the runner does not record the model name.
- Per-run results are in `runs-claude-sonnet-5-5/` and `runs-codex-default/` beside this file (not committed).

## How to reproduce
```bash
T="web-s1 web-s2 web-s3 web-s4 web-o1 web-o2 evm-s1 evm-s2 evm-s3 evm-s4 evm-o1 evm-o2"
BENCH_CLAUDE_CONFIG_DIR=<config> BENCH_MODEL=claude-sonnet-5-5 BENCH_BASE_REF=163a5d4 \
  BENCH_RESULTS=bench-coding/results/release-0.2.3/runs-claude-sonnet-5-5 \
  python3 bench-coding/run.py run --arms none,current --rounds 2 $T
BENCH_AGENT=codex BENCH_BASE_REF=163a5d4 BENCH_RESULTS=bench-coding/results/release-0.2.3/runs-codex-default \
  python3 bench-coding/run.py run --arms none,current --rounds 2 $T
```
