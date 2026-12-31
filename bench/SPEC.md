# Release benchmark specification

This file defines the numbers 57blocks publishes about the plugin: on the website (57blocks.com/security), in the README and in release notes. A published number must come from a release round run under this specification. Numbers from development rounds (`bench/results/compare-*`) are for tuning the plugin and are not published as headline results.

The development benchmark is described in [README.md](README.md); this file reuses its runner, answer keys and match rules, and fixes what a release round runs and reports.

## Terms

| Term | Meaning |
|---|---|
| Answer key | The issues a published professional audit or security advisory lists for a project at a pinned commit (`expected/<id>.md`). |
| Holdout target | A target whose answer key was never read while writing or changing rules, and whose advisories no rule cites. The plugin has not "seen the exam". |
| Tuning target | A target whose answer key informed rules. Its scores are optimistic and are never published as headline results. |
| Release round | One run of every holdout target, twice, on one released plugin version, graded under this file. |

## Test set

All holdout targets listed in [README.md](README.md#holdout-targets), no others. Tuning targets, smoke targets and reclassified targets (for example mobile-8) are not part of a release round.

| Domain | Holdout targets | Key items (Critical + High + Medium) | Of which Critical + High |
|---|---|---|---|
| Web | web-9, web-10, web-11, web-12 | 47 | 35 |
| AI / LLM | ai-5, ai-7, ai-9, ai-11 | 19 | 14 |
| Solana | solana-13, solana-14, solana-15 | 16 | 5 |
| EVM | evm-5, evm-6, evm-7, evm-8 | 15 | 1 |
| Soroban | soroban-9, soroban-10, soroban-11 | 23 | 14 |
| Wallet / dApp | wallet-3, wallet-4 | 15 | 5 |
| Mobile | mobile-6, mobile-7 | 9 | 5 |
| Move (Sui) | sui-3, sui-4 | 7 | 3 |
| TON | ton-5, ton-6, ton-7 | 14 | 5 |
| **Total** | **27 targets** | **165** | **87** |

From 0.2.3 the Solana, Soroban and TON holdouts are replaced (their earlier holdouts were read while writing 0.2.3 rules; see README Known leakage); the other six domains keep the 0.2.2 test set. Low items in an answer key are not counted anywhere. A domain is marked **small sample** when it has fewer than 4 holdout targets or fewer than 10 key items; the mark is shown next to every number for that domain.

Before a target is added to the test set, grep `src/skills` for its advisory and report IDs; a target already cited by a rule is a tuning target.

## Run conditions

- **Plugin:** one released version, the same for every run (for example `0.2.2`), built from the release tag. `BENCH_PLUGIN_DIR` points at that build.
- **Agent and model:** Claude Code with the default Claude Opus model. The model ID and any fallback model come from `harness-record.json`.
- **Command:** `/security:sec-audit` with default flags (full level, no `--live`). A target with a `brief:` gets it as in development rounds.
- **Runs:** two independent runs per target, on fresh checkouts (`BENCH_RESULTS=bench/results/release-<version>/r1` and `.../r2`).
- **Retries:** a run that a safety system stopped before any finding file was written is retried once (the runner's default). A run that ends on the account session limit is discarded and rerun; it is not graded.
- **Window:** all runs of a round finish within 14 days.
- **Toolchains:** a target's `toolchain:` (Solana release, Anchor version) is put first in `PATH` from `~/.57blocks-bench-toolchains/`, with rustup's cargo before Homebrew's; nothing switches the global Solana or avm version. Solana targets run one at a time (`BENCH_JOBS=1`), because an agent that calls `anchor` or `agave-install` can still switch global state.

## Grading

- Each run is graded by a separate agent that has not seen the plugin's rules being written, using the match rules in [README.md](README.md#scoring): HIT = 1, PARTIAL = 0.5, MISS = 0.
- The grader returns numbers per target and per run, plus item IDs. Per-row reasoning for holdouts stays outside the repository, so later rule changes cannot be written from it.
- Strict false positives are checked in code by the grader.
- Before a P0/P1 finding outside the Critical/High/Medium rows is counted as a real issue or a false positive, the grader checks it against every row of the key, including Low, Info and Warning rows, and against issues the report lists as acknowledged. A match there is recorded as a low-row match and counted in neither metric. The grader's per-run output carries three lists: `extra_p0p1_true`, `extra_p0p1_false`, `low_row_matches`.
- Before "Real issues beyond the key" is published, the confirmed issues are merged across the two runs and re-rated under severity.md (see "Issues beyond the key").

## Metrics

Every domain reports all seven metrics. No cell is left empty: when a denominator is small, the real fraction is shown (for example `1 / 1`) together with the small-sample mark.

| # | Metric | Definition | Shown as |
|---|---|---|---|
| 1 | **Detection rate** (headline) | Key items with Critical, High or Medium severity that the plugin found, mean of the two runs | `found / total` and percent |
| 2 | **High-severity detection** | The same, Critical and High only | `found / total` |
| 3 | **Strict false positives** | P0/P1 findings that match no row of the key (any severity) and do not hold up in code, mean per run, summed over the domain's targets | number |
| 4 | **Severity accuracy** | Share of HIT and PARTIAL matches whose P level equals the key's expected level (a key High from a scale with no Critical level matches P0 or P1; README "Scoring") | percent |
| 5 | **Cost and time** | Mean model cost (USD) and wall-clock minutes per run | `$` and `min` |
| 6 | **Lines audited** | Code lines in the target's audit scope, measured as below | number |
| 7 | **Cost per 1,000 lines** | Mean cost per run divided by lines audited, times 1,000 | `$` |

Supporting measures, reported per domain next to the seven metrics:

| Measure | Definition |
|---|---|
| **Real issues beyond the key** | P0/P1 findings that match no row of the key (any severity, including Low and Info) and no acknowledged issue, confirmed in code. Published as the number of distinct issues over both runs after re-rating, by level, as a count only (see "Issues beyond the key" below). |
| **PoC rate** | Share of P0/P1 findings whose record shows a PoC or test that was run and reproduced the issue. |
| **Completion rate** | Share of runs that finished with no safety stop, no fallback model and every planned sub-agent completed. |
| **Severity direction** | Among matches not at the expected level, how many were rated too low and how many too high. |
| **Findings per run** | Mean count of P0, P1, P2 and P3 findings per run. |

Also recorded per run but not published: safety stop counts, sub-agents started and completed, fallback model usage, model IDs.

The **run spread** is the difference between the two runs' detection on each target; the domain table shows the range.

## Issues beyond the key

Confirmed P0/P1 findings outside the key may be real vulnerabilities the project does not know about.
- Only counts are published. No finding text, location or PoC goes into the repository, the website or release notes.
- Before a count is published, each confirmed issue that is still present in the project's latest release is reported to the project through its security policy (SECURITY.md or GitHub private advisory). The round's header states the disclosure status.
- Issues already fixed in the project's latest release may be described after the count is published, with no exploit code.

## Scanner-only baseline

To show what the plugin adds over the tools it runs, the same 27 targets are scanned with the domain's scanners alone, no model involved. `python3 bench/run.py scan <id>` runs it ([measure.py](measure.py) holds the tool list).
- **Build first.** With `BENCH_SCAN_BUILD=1` (set it only in a VM, container or an account without access to your credentials), the target's `build:` command runs before the scanners, as the audit would build the project; slither, aderyn and cargo-based scanners need compiled code and installed dependencies. A failed build is recorded and the scanners still run. Without it, the scanners that build or load the target's code or fetch its dependencies (cargo clippy, cargo scout-audit, slither, the Gradle wrapper, Sui and Aptos Move builds) are skipped and listed as skipped, so a baseline run without it understates those domains.
- **Tools:** the finding-producing scanners for the target's domain in `src/skills/sec-core/tools.yaml`, with their public default rulesets, on the whole target root as the audit runs them. Build, test, fuzzing and live-mode tools are left out, and so are the plugin's own semgrep rules (wallet domain) and aig-mcp-scan, which is an LLM agent rather than a scanner. A tool whose condition does not hold, or that is not installed, is listed as skipped. Tool versions and the list of skipped tools go in the round header.
- **Environment:** the target's `env:`, with rustup's `~/.cargo/bin` first in `PATH` so a project's `rust-toolchain.toml` is honoured.
- **Recorded per tool:** exit code, time, result count, results inside the audit scope, and parts of the code the tool could not analyse (for example crates that failed to compile).
- **Grading:** the same grader and match rules. A scanner result counts as a HIT only if it points at the key item's location and its rule describes the item's root cause; a result at the right location with a different rule counts as PARTIAL.
- **Reported:** detection rate and high-severity detection per domain, next to the plugin's, and the number of scanner results inside the scope per target (the triage load).
- Domains with no mature scanner (for example Move or FunC) are reported as measured, even when the result is near zero, with a note.

## Measuring lines audited

`python3 bench/run.py loc <id>` measures it on a fresh checkout; `run` also measures it before the audit starts ([measure.py](measure.py), rules `loc-v1`).
- **Tool:** `scc` (version recorded in the round header), the **Code** count: lines that are not blank and not comments. Minified and generated files are dropped (`--no-min-gen`). Move, Tact, Tolk and FunC, which scc does not know, are counted by `measure.py` with the same rule.
- **Files:** every file under the target's `scope:` entries (the whole root when there is none) at the pinned commit, after the files listed for removal are deleted.
- **Excluded directories** at any depth: dependencies and build output (`node_modules`, `vendor`, `target`, `dist`, `build`, `out`, …), tests (`test`, `tests`, `__tests__`, `spec`, `e2e`, `fixtures`, `mocks`, …), and `lib` in EVM projects (Foundry and Hardhat dependencies).
- **Excluded files:** tests and scripts by name (`*.test.ts`, `*_test.go`, `test_*.py`, `*.t.sol`, `*.s.sol`, `*Test.java`, …), generated code (`*.pb.go`, `*.g.dart`, `*.d.ts`, …).
- **Excluded languages:** documentation and data, including Markdown, JSON, YAML, TOML, XML and CSV. CI workflows and other YAML configuration are therefore not counted.
- The count is written to `<id>.loc.json` with the per-language breakdown and any scope path that does not exist. The `loc:` and `nsloc:` values in `targets/*.yaml` are estimates for planning and are not published.

## Reported output

`bench/results/release-<version>/README.md` with these sections, in this order:

1. Header: plugin version and commit, model, run dates, total cost.
2. Summary table, one row per domain, fixed columns: Domain · Targets · Lines audited (total) · Detection rate · High-severity detection · Strict false positives · Severity accuracy · Mean cost per run · Mean time per run · Cost per 1,000 lines · Run spread · Small sample.
3. Per-domain tables, one row per target, fixed columns: Target · Project · Main language · Lines audited · Answer key source · Detection rate · High-severity detection · Strict false positives · Severity accuracy · Mean cost per run · Mean time per run · Cost per 1,000 lines.
4. Supporting measures table and scanner-only baseline table, one row per domain.
5. Overall line: detection rate and high-severity detection across all 27 targets, total lines audited, total cost of the round, and the cost range per run (lowest and highest single run).
6. Known limits, as one list.
7. How to reproduce.

The website, README and release notes quote only numbers from the latest release round file and link to it.

## Sample reports

After grading, one report per domain may be published under `examples/` and on the website when all of these hold:
- the run had no safety stop and no fallback model;
- the target's license allows publishing findings about it, and the report quotes no code from a restrictive license;
- the report is the run with the higher detection of the two.
- every confirmed issue beyond the key in that report is fixed in the project's latest release, or has been reported to the project and its disclosure window (90 days unless the project agrees otherwise) has passed; otherwise the report waits.

Each published report states the target type (holdout), the official audit it is compared with, and that the project did not commission or endorse it. Tuning-target reports (for example Pump Science) may stay published, labeled "Tuning target".

## Coding benchmark (release round)

Run with [bench-coding](../bench-coding/README.md) on the same plugin version:

- **Tasks:** held-out series only: s-series (traps inside the trigger tables) and o-series (traps outside them).
- **Tools and models:** Claude Code with Sonnet, and Codex with its default model.
- **Arms:** `none` and `current`, the released plugin; two rounds per task.
- **Metrics:**
  - joint pass rate (functional and secure at once) per arm;
  - functional pass rate per arm;
  - cost ratio, `current` over `none`.
- **Output:** a table in `bench-coding/results/release-<version>/README.md` with fixed columns: Tool · Model · Task series · Joint pass without plugin · Joint pass with plugin · Functional pass without · Functional pass with · Cost ratio.
