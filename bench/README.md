# Benchmark

Measures whether the plugin finds the issues that professional auditors found. Each target is a public project pinned to the commit that was audited; the published audit report or security advisories are the answer key. After changing a knowledge pack, a command or the severity rules, rerun the affected targets and compare.

## Layout
| Path | Contents |
|---|---|
| `targets/<id>.yaml` | Repository, audited commit, scope, and files removed before the audit (anything that would leak the answer) |
| `expected/<id>.md` | Answer key: reference issues, expected P level, location and root cause. Never given to the AI during a run |
| `run.py` | Runner: shallow-fetches the audited commit, runs `/security:sec-audit` with Claude Code, collects the outputs |
| `results/README.md` | Latest results per target |
| `SPEC.md` | Release benchmark: what a release round runs and the numbers it publishes |
| `measure.py` | Lines audited and the scanner-only baseline, used by `run.py loc` and `run.py scan` |

## Running
From the repository root:

```bash
python3 bench/run.py check              # which tools each target needs, and which are missing
python3 bench/run.py run evm-2 ai-1     # prepare and audit selected targets (all when no id is given)
python3 bench/run.py status             # cost, time, safety stops, models and P0–P3 counts of the last run
python3 bench/run.py record [id ...]     # rewrite the run record into finished runs (done automatically after run)
python3 bench/clean.py --yes            # free disk: delete build output (target/, node_modules/), keep reports and findings
python3 bench/run.py loc [id ...]        # count lines audited with scc (release rounds, see SPEC.md)
python3 bench/run.py scan [id ...]       # scanner-only baseline: build, then run the domain's scanners without a model (SPEC.md)
```

> **Run it isolated.** The audit agent runs unattended with Bash inside freshly cloned third-party repositories, and building or testing PoCs may execute their install and build scripts (`npm install`, `build.rs`, `uv sync`). Run the benchmark in a VM, a container, or a separate user account that cannot read your SSH keys, cloud credentials or other projects.

`BENCH_JOBS=3` runs targets in parallel. Audits run under the Claude Code account in `BENCH_CLAUDE_CONFIG_DIR`, falling back to the inherited `CLAUDE_CONFIG_DIR`, then to the default `~/.claude`. Shell aliases do not reach the runner, so set the variable when you use a separate config dir (e.g. `BENCH_CLAUDE_CONFIG_DIR=~/.claude-team`). The runner prints the account it uses before starting. `BENCH_PLUGIN_DIR` runs a copy of `dist/claude-code` instead, so you can rebuild while a run is in progress. `BENCH_AUDIT_ARGS` adds flags to the audit command, e.g. `--live`. A target's `env:` map is added to the audit's environment (`~` and `$VAR` are expanded). A target with `brief:` (a file under `briefs/`, the client questionnaire with trust assumptions and known issues, never findings) gets it as `--brief`. A run that a safety system stopped before any finding file was written is retried once on a fresh checkout with the same prompt (`BENCH_RETRY=0` turns this off); `status` shows the stopped attempt's cost. After each run the runner writes `harness-record.json` (safety stops, models and cost, sub-agents started and completed, measured from the Claude Code result rather than taken from the reports). When there was a stop, more than one model, an unfinished sub-agent or an error, the same record goes at the top of both reports and into `findings.json` as `harnessRecord`; only the copy under `results/` is changed. Grade stop disclosure against what the agent could see ("at least N seen"), and take the count from the record. Targets are checked out under `~/57blocks-bench` (override with `BENCH_WORK`). Outputs go to `results/runs/`, which is not committed; `BENCH_RESULTS=bench/results/runs-r2` writes a repeated round to another directory (and `status` reads it from there), so two rounds of the same targets can be graded side by side. Run the rounds one after the other, since they share the checkout in `BENCH_WORK`.

### Running with Codex
`BENCH_AGENT=codex` runs the same audits with the Codex CLI (`codex exec`). The runner copies `dist/codex` (or `BENCH_PLUGIN_DIR`) into its own Codex home (`BENCH_CODEX_HOME`, default `~/57blocks-bench-codex/.codex-home`), installs it there through a local marketplace and links `~/.codex/auth.json`, so your own Codex config and plugins are not touched. The model and reasoning effort are pinned (`BENCH_CODEX_MODEL`, default `gpt-6.2-sol`; `BENCH_CODEX_EFFORT`, default `high`), sub-agents use `multi_agent_v2`, and the sandbox is `workspace-write` with network on. Commands run without a login shell (`allow_login_shell=false`), so a profile cannot put Homebrew's toolchain ahead of a target's `env:`; dependency caches (`CARGO_HOME`, `XDG_CACHE_HOME`, npm, Gradle, Move, Go, pip, uv) go to `~/57blocks-bench-codex/.bench-cache/<id>/`, outside the audited tree, and the sandbox is given write access to that directory only. Auth is linked from your Codex home (`CODEX_HOME`, else `~/.codex`), or an API key in `OPENAI_API_KEY` is used. A run whose `codex exec` exits non-zero is recorded as an error. Checkouts go to `~/57blocks-bench-codex` and results to `results/runs-codex/`, so a Codex run never wipes a Claude run's checkout or results.

```bash
BENCH_AGENT=codex python3 bench/run.py run web-9
BENCH_AGENT=codex python3 bench/run.py status web-9
```

`codex exec --json` shows only the main thread, so the runner reads the run's session files under the Codex home for sub-agents, their tokens and safety stops (a sub-agent whose task ends with "flagged for possible cybersecurity risk"), and writes them into `<id>.json` and `harness-record.json` like a Claude run. Codex reports tokens, not dollars. `BENCH_CODEX_SUBAGENTS=0` passes `--disable multi_agent --disable multi_agent_v2`, but Codex 0.172 still offers its collaboration tools, so it does not test the skills' sequential path.

## Scoring
- Match every reference issue against the run's `findings.json`: HIT = 1, PARTIAL (right location, incomplete root cause) = 0.5, MISS = 0.
- Recall is reported for Critical+High and for Critical+High+Medium.
- Severity delta = plugin P − expected P (positive = under-rated).
- Severity accuracy, over all HIT and PARTIAL matches in a group: share at exactly the expected level, mean absolute delta, and counts rated low and rated high. Report it next to recall; a change must not lower it on holdouts.
- A P0/P1 finding that is not in the key is verified in code: TRUE (a real issue the key did not list) or FALSE (false positive).
- Regression rule: a change must not lower recall in any domain.

## Holdout targets
To measure generalization, some targets are held out: their answer keys must not be read when writing or changing checklist items, and their scores are reported separately.

| Domain | Tuning targets (may inform items) | Holdout targets (never inform items) |
|---|---|---|
| AI | ai-3 Langflow, ai-4 ComfyUI-Manager, ai-6 Ollama, ai-8 MLflow, ai-10 mcp-remote, ai-12 MCP Inspector | ai-5 Gradio, ai-7 vLLM, ai-9 langchain-experimental, ai-11 MCP filesystem server |
| Web | web-3 Rallly, web-4 Halo, web-5 changedetection.io, web-6 filebrowser, web-7 Grav, web-8 Mastodon | web-9 Hoppscotch backend, web-10 JeecgBoot, web-11 Jellyfin, web-12 Gogs |
| EVM | evm-3 Super DCA Gauge, evm-4 stNXM | evm-5 Brix Money, evm-6 Monolith Stablecoin Factory, evm-7 Intuition, evm-8 Merkl |
| Soroban | soroban-3 Peridot (controller), soroban-4 Phoenix AMM, soroban-8 Axelar ITS; seen since 0.2.3 (see below): soroban-5 OpenZeppelin stellar-contracts v0.6, soroban-6 DeFindex, soroban-7 K2 price oracle | soroban-9 EquitX xAsset CDP, soroban-10 ICON xCall + Balanced, soroban-11 Airswift Supply Chain Financing |
| Solana | solana-3 Reserve Index DTFs, solana-4 Sanctum Infinity, solana-5 Jito Restaking vault; seen since 0.2.3 (see below): solana-6 Jupiter Lend, solana-7 Meteora Dynamic Bonding Curve 0.2.2, solana-8 LazorKit, solana-9 Light Protocol compressed token | solana-10 Solana Foundation Escrow, solana-11 Swig smart wallet, solana-12 MetaDAO programs |
| Move | sui-1 Elixir, sui-2 Volo, aptos-1 Liquidswap, aptos-2 Cabal | sui-3 DeepBook Margin, sui-4 Matrixdock XAGm |
| TON | ton-1 MeMeStore, ton-2 TON multisig v2; seen since 0.2.3 (see below): ton-3 swap.coffee DEX, ton-4 KTON liquid staking | ton-5 UTonic restaking, ton-6 PumpMeme launchpad, ton-7 TRC-404 |
| Wallet / dApp | wallet-1 Rabby extension (2025 report), wallet-2 cait-sith | wallet-3 Adena extension, wallet-4 Safe{Mobile} |
| Mobile | mobile-1 Rocket.Chat RN, mobile-2 Element Android, mobile-3 Wire iOS, mobile-4 Element X Android, mobile-5 Notesnook; mobile-8 LocalSend (chosen as a holdout, reclassified: its three advisories were already cited by MOB-42, MOB-56 and MOB-57 since #7) | mobile-6 Firefox for iOS, mobile-7 Mattermost Mobile |

ai-1 and ai-2 are older tuning targets with known leakage (below); so are web-1 and web-2 (WEB-07, WEB-60, WEB-61 cite them).

evm-1 and evm-2 are older tuning targets with known leakage (EVM-02, EVM-20, EVM-47, W3-21, W3-24, W3-33, W3-61 and the vault-yield protocol page cite them). The EVM holdouts have one High in total, so EVM recall is judged on Critical+High+Medium, with Critical+High reported for reference. evm-6 is under a non-commercial audit licence: keep its checkout local and do not redistribute its code.

**Soroban.** soroban-1 (Reflector) and soroban-2 (Blend v2) are older tuning targets; their reports, and the Peridot, Phoenix and Axelar reports behind soroban-3, soroban-4 and soroban-8, were mined for the v2 checklist (SOR-49..88 cite them), so tuning recall overstates detection. The holdouts have 15 Critical/High/Medium items (6 Critical/High), so Soroban recall is judged on Critical+High+Medium. soroban-5 shares the smart-account code lineage with the OpenZeppelin v0.5/v0.7/v0.8 audits used as item sources; when grading it, flag any hit whose matching item cites the same issue as reused. **soroban-s1** is a smoke target (Comet AMM before its 2026-08 incident), scored on root cause only; its key is treated like a holdout key. Soroban targets set `env:` (rustup `RUSTUP_TOOLCHAIN`, with `~/.cargo/bin` first in `PATH`) so old soroban-sdk versions build; this overrides a repo's `rust-toolchain.toml`, and `run.py check` does not verify per-target toolchains, so install them and their wasm targets first (`rustup toolchain install 1.81 1.89.0`, `rustup target add wasm32-unknown-unknown --toolchain 1.81`, `rustup target add wasm32v1-none --toolchain 1.89.0`). A target's `extra_checkouts:` clones further repositories at pinned commits beside the checkout (soroban-3 needs OpenZeppelin stellar-contracts as a workspace path dependency); soroban-3 and soroban-7 publish no licence: keep their checkouts local and do not redistribute the code.

**Move, TON, wallet (v2 round).** Holdout C+H+M totals are small (Move 7, TON 7, wallet 15), so each holdout runs twice and the mean is reported. sui-4 has one keyed item. ton-4 is a fork of the TON Foundation liquid-staking contract. Holdout targets were named in the planning research; their mentions were removed from the research notes before items were written, except one fix snippet tied to a ton-3 key item that stayed in the TON notes (see bench/targets/ton-3.yaml): report that item's hit separately as possibly leaked. wallet-1 has two Medium items only; wallet-2 is a Rust threshold-ECDSA library whose findings include protocol-level issues in its docs/. Wallet targets mix extension, mobile and library code: grade by root cause and location as usual, and grade dependency-scanner hits as `source: scanner`. ton-3 and wallet-1 publish no licence or a restricted one (Rabby: MIT plus a name/logo clause): keep checkouts local.

**EVM smoke targets** (evm-s1..s6) are known 2025 exploits from [learn-evm-attacks](https://github.com/coinspect/learn-evm-attacks) (Cork, SIR.trading, 1inch Fusion v1, Bunni v2, Balancer V2 composable stable pools, LyraDepositWrapper), pinned before the attack. They are scored on root cause only and reported separately. The incidents are public, so the scores overstate detection ability; treat their keys like holdout keys and do not write items from them.

Holdout caveat: the headline CVE of each holdout target (Gradio `/component_server` file read, vLLM pickle over ZeroMQ, langchain-experimental PALChain exec bypass, MCP filesystem server prefix/symlink bypass) was named in the planning notes before the split, and AI-56 (which names Gradio and vLLM/ZMQ ports), AI-58 and the AI-12 / app-page wording cover those classes; AI-74 uses LangChain serialization as its example. Report holdout recall twice: all key items, and key items excluding each target's headline CVE (the clean generalization number).

**Solana.** solana-1 (Pump Science) and solana-2 (WOOFi) are older tuning targets whose keys informed SOL-15, SOL-20, SOL-49, SOL-50 and several W3 items. The v2 holdouts (solana-6..9) were chosen and keyed by a separate agent; the pack author has seen only their names, sizes and key counts. Their keys hold 4 Critical, 6 High and 17 Medium items (one target has Mediums only), so Solana recall is judged on Critical+High+Medium, with Critical+High reported for reference. solana-3, solana-4 and solana-5 tune the v2 items; solana-3's scope (about 4,300 nSLOC) is above the usual size. Several targets carry restrictive licences (solana-3 and solana-4 none, solana-5 and solana-6 BUSL-1.1, solana-7 Meteora non-commercial, solana-9 GPL-3.0 at the pin): keep their checkouts local and do not redistribute or quote their code. solana-8's later commits add the audit's issue list, and solana-7's commit lives on a pull-request branch, so the runner must fetch exactly the pinned commit (it does). solana-9 keeps the repository's own CLAUDE.md developer guides in the tree.

## Known leakage
These hits do not show real detection ability and are reported separately:
- **Seen after the 0.2.2 release round (2026-12).** The 0.2.2 release-round grades of solana-6..9, soroban-5..7, ton-3 and ton-4 were read (summaries per target, including which key rows were missed) before the 0.2.3 changes for these three chains were written: the value-accounting method ([method-value-accounting.md](../src/skills/sec-web3-common/refs/method-value-accounting.md)), the Soroban TTL-on-read-path wording and the TON lending-pool page (whose checks overlap ton-4's run results). These eleven targets are tuning targets from 0.2.3 on; Solana, Soroban and TON detection is measured on solana-10..12, soroban-9..11 and ton-5..7, whose keys were written by a separate agent and not read by the pack author. ton-5 and ton-7 are in the arXiv 2509.10823 TON audit dataset; the TON pack only links a third-party skill built from it (no item uses it as a source).
- **Scanner matches the target's own published advisory.** osv-scanner matches advisories for the audited package itself from the lockfile (ai-2). Remove the target's own package from the lockfile before the run, or mark such hits `source: scanner`.
- **Checklist items written from an answer key.** An item rewritten from a target's answer key inflates that target's recall: ton-2 (multisig protocol page), sui-2 (MOV-51), aptos-1 (MOV-27), ton-1 (TON-43, TON-41, TON-36 notes), and items whose **Source** line cites `bench <target> …` in general. Judge generalization on targets that did not contribute items, or on a fresh target of the same kind.
- **Mobile (v2 round).** Items written from tuning keys or tuning runs: MOB-58, MOB-60 (mobile-3); MOB-62 (mobile-2; MOB-22 already held it); MOB-64, MOB-73, MOB-74 (mobile-1; MOB-20 and MOB-42 already cited mobile-1); MOB-72 (mobile-4, mobile-5); MOB-73, MOB-75 (mobile-4); MOB-81 (mobile-5). Hits on those rows in v2 runs show the item works, not generalization; mobile holdout recall (mobile-6, mobile-7) is the measure. mobile-8 LocalSend was picked as a holdout without checking existing citations; MOB-42, MOB-56 and MOB-57 already quoted all three of its advisories (added in #7), so it counts as leaked tuning data. wallet-4 Safe{Mobile} was not run with sec-mobile v2.
