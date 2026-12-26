# Release round: security plugin, Solana/Soroban/TON update (2026-12)

## Header
- **Plugin:** six domains (Web, AI / LLM, EVM, Wallet / dApp, Mobile, Move) were run on tag `v0.2.2` (commit `831c0e7`), 2026-12-18 to 2026-12-24. Solana, Soroban and TON were run again on the updated packs at commit `163a5d4` (snapshot from `4793296`, whose plugin files are identical), 2026-12-25 to 2026-12-26, on new holdout targets. The plugin manifest still reads 0.2.2.
- **Model:** Claude Opus 5.5 (`claude-opus-5-5`) in Claude Code, with Claude Opus 4.8 as the fallback model after a safety stop.
- **Runs:** every holdout target twice, graded under [SPEC.md](../../SPEC.md) by separate grader agents.
- **Total model cost of the counted runs:** $1,401.02 (54 runs). Discarded runs (spend-limit stops, launch errors) are not included.
- **Issues beyond the key:** counts are withheld until the confirmed issues are reported to the projects (see SPEC "Issues beyond the key").

## Summary

| Domain | Targets | Lines audited (total) | Detection rate | High-severity detection | Strict false positives | Severity accuracy | Mean cost per run | Mean time per run | Cost per 1,000 lines | Run spread | Small sample |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Web | 4 | 33,243 | 39.75 / 47 (85%) | 30.25 / 35 | 1 | 50% | $34.29 | 43 min | $1.03 | 0–18 pp | no |
| AI / LLM | 4 | 11,036 | 18.5 / 19 (97%) | 13.5 / 14 | 0 | 45% | $16.38 | 29 min | $1.48 | 0–0 pp | no |
| Solana | 3 | 10,145 | 12 / 16 (75%) | 4 / 5 | 0.5 | 23% | $21.14 | 32 min | $2.08 | 0–20 pp | yes |
| EVM | 4 | 4,287 | 12.25 / 15 (82%) | 0.75 / 1 | 0 | 52% | $22.31 | 37 min | $5.20 | 0–17 pp | no |
| Soroban | 3 | 11,723 | 20.5 / 23 (89%) | 13.5 / 14 | 0.5 | 28% | $26.62 | 50 min | $2.27 | 0–25 pp | yes |
| Wallet / dApp | 2 | 30,482 | 12 / 15 (80%) | 4.75 / 5 | 0 | 32% | $36.15 | 36 min | $1.19 | 0–17 pp | yes |
| Mobile | 2 | 38,937 | 7.75 / 9 (86%) | 4 / 5 | 0 | 81% | $39.30 | 45 min | $1.01 | 0–12 pp | yes |
| Move (Sui) | 2 | 4,583 | 5.75 / 7 (82%) | 2.75 / 3 | 0 | 75% | $21.01 | 35 min | $4.58 | 0–8 pp | yes |
| TON | 3 | 4,028 | 11 / 14 (79%) | 4.5 / 5 | 0 | 42% | $24.13 | 43 min | $5.99 | 0–36 pp | yes |

Detection rate counts Critical, High and Medium key items (HIT = 1, PARTIAL = 0.5), mean of the two runs. Strict false positives are P0/P1 findings outside the key that do not hold up in code, mean per run, summed over the domain's targets.

## Per domain

### Web

| Target | Project | Main language | Lines audited | Answer key source | Detection rate | High-severity detection | Strict false positives | Severity accuracy | Mean cost per run | Mean time per run | Cost per 1,000 lines |
|---|---|---|---|---|---|---|---|---|---|---|---|
| web-9 | Hoppscotch backend | TypeScript | 6,573 | GitHub advisories (hoppscotch maintainers; external reporters) 2026-07 | 9.5 / 10 (95%) | 8.5 / 9 | 0 | 75% | $27.04 | 31 min | $4.11 |
| web-10 | JeecgBoot | Java | 6,684 | GitHub advisories (jeecgboot maintainers; external reporters) 2026-10 | 8 / 8 (100%) | 7 / 7 | 0.5 | 75% | $42.62 | 42 min | $6.38 |
| web-11 | Jellyfin media server | C# | 10,778 | GitHub advisories (jellyfin maintainers; reporters incl. GHSL, Sonar, independent researchers) 2026-09 | 9 / 11 (82%) | 4.5 / 6 | 0.5 | 32% | $35.04 | 61 min | $3.25 |
| web-12 | Gogs | Go | 9,208 | GitHub advisories (gogs maintainers; external reporters) 2026-06 | 13.25 / 18 (74%) | 10.25 / 13 | 0 | 30% | $32.47 | 36 min | $3.53 |

### AI / LLM

| Target | Project | Main language | Lines audited | Answer key source | Detection rate | High-severity detection | Strict false positives | Severity accuracy | Mean cost per run | Mean time per run | Cost per 1,000 lines |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ai-5 | Gradio | Python | 5,371 | GitHub Advisory Database (gradio; huntr.com and Trail of Bits reports) 2026-07 | 9.5 / 10 (95%) | 4.5 / 5 | 0 | 40% | $28.54 | 44 min | $5.31 |
| ai-7 | vLLM multi-node / KV-transfer communication layer | Python | 3,882 | GitHub advisories (vllm-project/vllm) 2025-05 | 4 / 4 (100%) | 4 / 4 | 0 | 62% | $15.87 | 26 min | $4.09 |
| ai-9 | langchain-experimental code-executing chains and agents | Python | 1,295 | GitHub advisory database (langchain-experimental) 2024-09 | 3 / 3 (100%) | 3 / 3 | 0 | 33% | $11.74 | 29 min | $9.07 |
| ai-11 | server-filesystem | TypeScript | 488 | GitHub advisories (modelcontextprotocol/servers; reporter Elad Beber, Cymulate; later reports via GHSA) 2026-10 | 2 / 2 (100%) | 2 / 2 | 0 | 50% | $9.35 | 18 min | $19.15 |

### Solana

| Target | Project | Main language | Lines audited | Answer key source | Detection rate | High-severity detection | Strict false positives | Severity accuracy | Mean cost per run | Mean time per run | Cost per 1,000 lines |
|---|---|---|---|---|---|---|---|---|---|---|---|
| solana-13 | Code VM | Rust | 5,306 | OtterSec 2025-02-10 | 3 / 5 (60%) | 2.5 / 3 | 0 | 29% | $26.69 | 38 min | $5.03 |
| solana-14 | DeGate Solana LP Handler | Rust | 3,017 | Adevar Labs 2026-03-20 | 5.5 / 6 (92%) | 1 / 1 | 0 | 25% | $16.60 | 28 min | $5.50 |
| solana-15 | Lombard Liquid Bitcoin | Rust | 1,822 | Ackee Blockchain Security (for Lombard Finance) 2025-03-18 | 3.5 / 5 (70%) | 0.5 / 1 | 0.5 | 14% | $20.12 | 30 min | $11.04 |

### EVM

| Target | Project | Main language | Lines audited | Answer key source | Detection rate | High-severity detection | Strict false positives | Severity accuracy | Mean cost per run | Mean time per run | Cost per 1,000 lines |
|---|---|---|---|---|---|---|---|---|---|---|---|
| evm-5 | Brix Money iTRY / wiTRY | Solidity | 1,468 | Code4rena (contest, judged) 2026-02 | 2.75 / 3 (92%) | 0 / 0 | 0 | 17% | $26.89 | 43 min | $18.32 |
| evm-6 | Monolith Stablecoin Factory | Solidity | 1,123 | Sherlock (contest, judged) 2026-02 | 5.25 / 7 (75%) | 0.75 / 1 | 0 | 58% | $26.27 | 54 min | $23.39 |
| evm-7 | Intuition v2 | Solidity | 1,078 | Code4rena (contest, judged) 2026-04 | 2 / 2 (100%) | 0 / 0 | 0 | 75% | $21.32 | 31 min | $19.77 |
| evm-8 | Merkl DistributionCreator + Distributor | Solidity | 618 | Code4rena (contest, judged) 2026-01 | 2.25 / 3 (75%) | 0 / 0 | 0 | 60% | $14.75 | 22 min | $23.87 |

### Soroban

| Target | Project | Main language | Lines audited | Answer key source | Detection rate | High-severity detection | Strict false positives | Severity accuracy | Mean cost per run | Mean time per run | Cost per 1,000 lines |
|---|---|---|---|---|---|---|---|---|---|---|---|
| soroban-9 | EquitX xAsset CDP + orchestrator | Rust | 2,536 | Runtime Verification 2025-11 | 7 / 7 (100%) | 4 / 4 | 0 | 21% | $27.37 | 69 min | $10.79 |
| soroban-10 | ICON xCall Soroban + Balanced Soroban dApps | Rust | 4,442 | Coinspect 2024-11 | 2.5 / 4 (62%) | 2.5 / 3 | 0.5 | 20% | $28.59 | 42 min | $6.44 |
| soroban-11 | Airswift Supply Chain Financing | Rust | 4,745 | Quarkslab (24-05-1650-REP V1.2; control audits 2024-06-25 and 2024-07-02) 2024-07 | 11 / 12 (92%) | 7 / 7 | 0 | 33% | $23.91 | 39 min | $5.04 |

### Wallet / dApp

| Target | Project | Main language | Lines audited | Answer key source | Detection rate | High-severity detection | Strict false positives | Severity accuracy | Mean cost per run | Mean time per run | Cost per 1,000 lines |
|---|---|---|---|---|---|---|---|---|---|---|---|
| wallet-3 | Adena wallet browser extension v1.14.0 | TypeScript | 18,613 | Halborn (Browser Extension Pentest, 2025-01-14..01-27, report updated 2025-03-07) 2025-03 | 7.5 / 9 (83%) | 1.75 / 2 | 0 | 38% | $38.88 | 37 min | $2.09 |
| wallet-4 | Safe{Mobile} React Native signer app | TypeScript | 11,869 | Certora (manual review + on-device runtime testing, 2025-06-30..07-14) 2025-07 | 4.5 / 6 (75%) | 3 / 3 | 0 | 22% | $33.42 | 35 min | $2.82 |

### Mobile

| Target | Project | Main language | Lines audited | Answer key source | Detection rate | High-severity detection | Strict false positives | Severity accuracy | Mean cost per run | Mean time per run | Cost per 1,000 lines |
|---|---|---|---|---|---|---|---|---|---|---|---|
| mobile-6 | Firefox for iOS | Swift | 14,500 | Mozilla Foundation Security Advisories (Firefox for iOS) 2026-06 | 4 / 5 (80%) | 4 / 5 | 0 | 75% | $43.45 | 51 min | $3.00 |
| mobile-7 | Mattermost Mobile | TypeScript | 24,437 | Mattermost security updates (MMSA) via GitHub Advisory Database / NVD 2025-01 | 3.75 / 4 (94%) | 0 / 0 | 0 | 88% | $35.15 | 38 min | $1.44 |

### Move (Sui)

| Target | Project | Main language | Lines audited | Answer key source | Detection rate | High-severity detection | Strict false positives | Severity accuracy | Mean cost per run | Mean time per run | Cost per 1,000 lines |
|---|---|---|---|---|---|---|---|---|---|---|---|
| sui-3 | DeepBook Margin | Move | 2,757 | Zellic 2025-11 | 4.75 / 6 (79%) | 1.75 / 2 | 0 | 70% | $26.65 | 35 min | $9.67 |
| sui-4 | Matrixdock XAGm on Sui | Move | 1,826 | Zellic 2026-03 | 1 / 1 (100%) | 1 / 1 | 0 | 100% | $15.37 | 34 min | $8.42 |

### TON

| Target | Project | Main language | Lines audited | Answer key source | Detection rate | High-severity detection | Strict false positives | Severity accuracy | Mean cost per run | Mean time per run | Cost per 1,000 lines |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ton-5 | UTonic uTON restaking | FunC | 1,770 | TonBit (BitsLab) 2024-10 | 3.75 / 4 (94%) | 1.75 / 2 | 0 | 38% | $24.48 | 35 min | $13.83 |
| ton-6 | PumpMeme bonding-curve token launchpad | Tact | 1,287 | TonBit (BitsLab) 2024-11 | 2.5 / 3 (83%) | 1 / 1 | 0 | 0% | $24.92 | 49 min | $19.36 |
| ton-7 | TRC-404 hybrid jetton/NFT token | FunC | 971 | TonBit (BitsLab) 2024-04 | 4.75 / 7 (68%) | 1.75 / 2 | 0 | 70% | $23.00 | 44 min | $23.69 |

## Supporting measures

| Domain | Real issues beyond the key | PoC rate (P0/P1) | Completion rate | Severity direction | Findings per run (P0 / P1 / P2 / P3) |
|---|---|---|---|---|---|
| Web | pending disclosure | 23% | 1 / 8 | 29 low, 12 high | 2.0 / 12.8 / 22.4 / 15.6 |
| AI / LLM | pending disclosure | 46% | 3 / 8 | 10 low, 11 high | 1.6 / 6.2 / 11.0 / 9.8 |
| Solana | pending disclosure | 86% | 5 / 6 | 10 low, 10 high | 1.2 / 2.3 / 4.2 / 11.8 |
| EVM | pending disclosure | 100% | 8 / 8 | 7 low, 6 high | 0.1 / 2.2 / 9.5 / 20.1 |
| Soroban | pending disclosure | 90% | 6 / 6 | 13 low, 18 high | 3.0 / 5.2 / 14.0 / 18.8 |
| Wallet / dApp | pending disclosure | 29% | 4 / 4 | 15 low, 2 high | 0.0 / 7.8 / 19.2 / 20.2 |
| Mobile | pending disclosure | 58% | 3 / 4 | 1 low, 2 high | 0.5 / 2.5 / 12.5 / 19.8 |
| Move (Sui) | pending disclosure | 100% | 3 / 4 | 3 low, 0 high | 1.5 / 1.2 / 14.0 / 21.0 |
| TON | pending disclosure | 74% | 0 / 6 | 10 low, 4 high | 0.5 / 6.0 / 8.8 / 12.2 |

Completion rate: runs with no safety stop and no fallback model. PoC rate: P0/P1 findings whose record shows a unit test that was run.

### Scanner-only baseline

The domain's scanners alone, default rules, no model (`python3 bench/run.py scan <id>`, run 2026-12-26), graded with the same match rules: a HIT needs the key item's location and a rule that describes its root cause; the right location with a different rule is PARTIAL.

| Domain | Detection rate (scanners only) | High-severity detection (scanners only) | Scanner results inside the scope, per target (triage load) |
|---|---|---|---|
| Web | 1.5 / 48 (3%) | 1 / 35 | web-9 1, web-10 9, web-11 0, web-12 2 |
| AI / LLM | 6 / 19 (32%) | 5 / 14 | ai-5 9, ai-7 11, ai-9 5, ai-11 10 |
| Solana | 6 / 16 (38%) | 2.5 / 5 | solana-13 649, solana-14 54, solana-15 75 |
| EVM | 4 / 15 (27%) | 0.5 / 1 | evm-5 0, evm-6 489, evm-7 0, evm-8 52 |
| Soroban | 3.5 / 23 (15%) | 3.5 / 14 | soroban-9 0, soroban-10 169, soroban-11 54 |
| Wallet / dApp | 2.5 / 15 (17%) | 0 / 5 | wallet-3 4, wallet-4 5 |
| Mobile | 0 / 9 (0%) | 0 / 5 | mobile-6 2, mobile-7 61 |
| Move (Sui) | 0 / 7 (0%) | 0 / 3 | sui-3 0, sui-4 0 |
| TON | 0 / 14 (0%) | 0 / 5 | ton-5 0, ton-6 0, ton-7 0 |

All 27 targets: 23.5 / 166 (14%), high-severity 12.5 / 87 (14%).

The scanner graders counted 48 Web key items where the audit graders counted 47 (one web-10 row read as two); the difference is under one point.

## Overall
Detection rate 139.5 / 165 (85%), high-severity detection 78 / 87 (90%), across 27 targets and 148,464 lines audited. Total cost $1,401.02; a single run cost between $8.30 and $46.62.

## Known limits
- **Two plugin states in one round.** Six domains are measured on v0.2.2, the three chains on the later packs. The chains' numbers are not comparable with the v0.2.2 release numbers for those chains, which were measured on other targets (solana-6..9, soroban-5..7, ton-3/4, now tuning targets; see [bench/README.md](../../README.md#known-leakage)).
- **Small samples.** Seven of nine domains are marked small sample. Solana has 16 key items, TON 14; one item moves those rates by 3 to 7 points, and the run spread reaches 20 points (Solana) and 36 points (TON, ton-7).
- **Severity accuracy is low for Solana (23%) and Soroban (28%)**, mostly rated higher than the key (Soroban 18 high, 13 low).
- **Removed files readable through git (fixed in `4793296`).** Before that commit, files listed in `remove_before_audit` were deleted from the working tree but stayed in the pinned commit. In two counted runs the audit read one back with `git show HEAD:<file>`: web-12 r1 read `CHANGELOG.md` (lists earlier advisories that are already fixed and not in the key) and evm-5 r2 read `4naly3er-report.md` (an automated-findings report). Transcripts for web-10, sui-3 and sui-4 were not retained, so those runs cannot be checked. The three-chain runs used the fixed runner.
- **evm-5:** the submodule `lib/redstone-oracles-monorepo` pin no longer exists upstream, so `RedstoneNAVFeed.sol` cannot be compiled at the pin; no key row depends on it.
- **solana-13** is pinned at the last commit before the audit window (`4ee2959`), not at the commit the report names, which already contains most fixes.
- **solana-15:** the Move pack cites one Lombard finding on Sui (another codebase); the key writer found no solana-15 row with the same root cause.
- **Network outage** during soroban-9 r1 (about 30 minutes) was absorbed by retries; its wall-clock time includes it.
- **Scanner-only baseline:** builds failed for evm-5 (missing submodule), evm-7 (missing `@openzeppelinV4` dependency), solana-14 and solana-15 (Anchor IDL step), soroban-10 (its pinned Cargo 1.81 cannot read an `edition2024` dependency), sui-3 (git dependency) and ton-6; per SPEC the scanners still ran and the results are reported as measured. For evm-5 and evm-7 slither and aderyn produced no output, so their scores reflect the failed build. cargo-scout does not support soroban-9 (soroban-sdk through loam-sdk). Move and TON have no mature scanner in the tool list (sui-lint, misti only), and those rows are near zero by construction.
- **Coding benchmark** results are in [bench-coding/results/release-0.2.3](../../../bench-coding/results/release-0.2.3/README.md).
- **Licenses:** solana-14 and solana-15 have no license file and evm-7, evm-8 are BUSL-1.1; those checkouts stay local and no code is quoted.

## How to reproduce
```bash
# plugin snapshot: v0.2.2 for the six domains, commit 163a5d4 for Solana/Soroban/TON
BENCH_PLUGIN_DIR=<snapshot> BENCH_RESULTS=bench/results/<round>/r1 BENCH_JOBS=2 \
  python3 bench/run.py run <target> [<target>]      # repeat with r2
BENCH_RESULTS=bench/results/<round>/r1 python3 bench/run.py status <target>
python3 bench/run.py loc <target>                   # lines audited (rules loc-v1)
```
Solana targets run one at a time with their pinned toolchain from `~/.57blocks-bench-toolchains`; the global Solana install is never switched. Grading follows SPEC.md "Grading"; per-row reasoning stays outside the repository.
