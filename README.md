<p align="center">
  <img src="assets/banner.svg" alt="57blocks Security" width="100%">
</p>

<p align="center">
  <b>English</b> · <a href="README.zh-CN.md">简体中文</a>
</p>

<p align="center">
  <a href="https://github.com/57blocks/ai-security-audit/actions/workflows/ci.yml"><img src="https://github.com/57blocks/ai-security-audit/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-blue" alt="License: Apache-2.0"></a>
  <img src="https://img.shields.io/badge/version-0.2.4-0ea5e9" alt="version 0.2.4">
  <img src="https://img.shields.io/badge/Claude%20Code-supported-34d399" alt="Claude Code">
  <img src="https://img.shields.io/badge/Codex-verified%20(web)-34d399" alt="Codex verified (web)">
  <img src="https://img.shields.io/badge/Cursor-untested-lightgrey" alt="Cursor">
  <img src="https://img.shields.io/badge/severity-P0%E2%80%93P3-f59e0b" alt="P0–P3">
</p>

# 57blocks Security

An open-source security plugin for AI coding agents. It keeps a security baseline in force while the AI writes code, and before delivery it audits the whole project and produces P0–P3 findings, fixes and client-ready reports. It works with Claude Code and Codex (not for smart-contract audits, see below); Cursor support is built but not yet tested.

> [!WARNING]
> **Do not run `sec-audit` on smart contracts with Codex.** OpenAI stops almost every contract audit as "possible cybersecurity risk": in our tests 8 of 15 were stopped within minutes, before any finding was written, and most of the rest lost part of the review. Use Claude Code for contract audits (EVM, Solana, Soroban, Move, TON) and for the audit before an external audit. Everything else (`sec-init`, coding-time rules, `sec-check`, `sec-fix`, `sec-harden`, and `sec-audit` on web, AI and mobile code) works on Codex.

## Installation

### Claude Code

Install:
```bash
claude plugin marketplace add 57blocks/ai-security-audit
claude plugin install security@57blocks
```
Update:
```bash
claude plugin marketplace update 57blocks
```

### Codex

Install:
```bash
git clone https://github.com/57blocks/ai-security-audit.git ~/ai-security-audit
codex plugin marketplace add ~/ai-security-audit
codex plugin add security@57blocks
```
Update (Codex runs an installed copy, so `git pull` alone does not change it):
```bash
git -C ~/ai-security-audit pull
codex plugin add security@57blocks
```
On Codex, run `sec-audit` on smart contracts with Claude Code instead (see the warning above).

### Cursor

Install (per project):
```bash
git clone https://github.com/57blocks/ai-security-audit.git ~/ai-security-audit
sh ~/ai-security-audit/scripts/install-cursor.sh /path/to/your/project
```
Update:
```bash
git -C ~/ai-security-audit pull
sh ~/ai-security-audit/scripts/install-cursor.sh /path/to/your/project
```

### First run

In the agent chat inside your project (Claude Code form shown; see [Usage](#usage) for Cursor and Codex):

```text
/security:sec-init     # once: enable the always-on security rules
/security:sec-audit    # full audit with a P0–P3 report
```

The coding-time rules and `sec-check` need no tools. `sec-audit` runs scanners such as gitleaks, osv-scanner and semgrep; see [Requirements](#requirements) for what to install.

## See it in action

<p align="center"><img src="assets/demo-sec-check.gif" alt="sec-check in Claude Code: a Solidity change with a reentrancy bug and a missing access check is reported as P0 and P1, with exploit paths and fixes" width="100%"></p>

`/security:sec-check` on an uncommitted Solidity change, in Claude Code (recorded in real time, thinking sped up): it reports the reentrancy as **P0** and the unprotected setter as **P1**, each with the exploit path and a fix.

**Example reports.** Full `sec-audit` runs on public code that already has a published professional audit, compared finding by finding ([all examples](examples/README.md)):

| Example | Domain | Official audit | Official Critical/High/Medium found |
|---|---|---|---|
| [Pump Science](https://57blocks.github.io/ai-security-audit/solana-pump-science/report-client.html) ([comparison](examples/solana-pump-science/README.md)) | Solana (Anchor) | [Code4rena 2025-01](https://code4rena.com/reports/2025-01-pump-science) | 5/5, plus a committed private key the official report does not list |
| [LitmusChaos ChaosCenter](https://57blocks.github.io/ai-security-audit/web-litmuschaos/report.html) ([comparison](examples/web-litmuschaos/README.md)) | Web (Go, Kubernetes manifests) | [7ASecurity 2024](https://7asecurity.com/reports/pentest-report-litmuschaos.pdf) | 7/7 |
| [Phi protocol](https://57blocks.github.io/ai-security-audit/evm-phi/report.html) ([comparison](examples/evm-phi/README.md)) | EVM (Solidity) | [Code4rena 2024-08](https://code4rena.com/reports/2024-08-phi) | 14.5/15 |
| [Walrus Move contracts](https://57blocks.github.io/ai-security-audit/sui-walrus/report.html) ([comparison](examples/sui-walrus/README.md)) | Sui Move | [OtterSec 2025-03](https://github.com/sui-foundation/security-audits/blob/main/docs/mysten_walrus_contracts_audit_final.pdf) | 8/9 |
| [Solana Record Service](https://57blocks.github.io/ai-security-audit/solana-record-service/report.html) ([comparison](examples/solana-record-service/README.md)) | Solana (pinocchio, Token-2022) | [Zenith 2025-09](https://github.com/solana-foundation/solana-record-service/blob/master/audits/2025-zenith-solana-foundation-solana-record-service-audit.pdf) | 8.5/10 |

Partial matches count 0.5. Findings beyond the official reports that are still present in the projects' current code are withheld while they are disclosed to the maintainers.

**Release benchmark.** On 27 holdout targets with published professional audits, not read while writing the rules and each audited twice, the plugin found 85% of the Critical/High/Medium issues (90% of Critical/High), against 14% for the same domains' scanners alone, with at most one strict P0/P1 false positive per domain. Solana (75%) and TON (79%) are the weakest domains, and severity is often one level off. [Full results and method](#benchmark).

## Why

AI writes most of our code now, and the security quality of that code varies. The most expensive problems — stolen funds, data leaks, account takeover — usually come from a handful of well-known mistakes that nobody checked before delivery. This plugin puts a security layer after the project is built and turns "is it safe?" into a ranked list of what **must** be fixed (P0/P1) and what can wait (P2/P3).

## What it does

| Stage | What happens | Skill to invoke (in the agent chat) |
|---|---|---|
| **While coding** | A short always-on rule plus a per-domain trigger table: a few lines of specific, easy-to-miss must-dos (oracle circuit breakers, pull payments, NFKC handles…). Claude Code and Cursor load the table with the matching files; Codex gets it in `AGENTS.md`. When a change matches a line, the AI ends with a self-check of those lines and fixes P0/P1 on the spot. | `sec-init` once per project; `sec-check` before a commit or PR |
| **Before delivery** | Full-project audit: runs the scanners for each domain, reviews the code from several perspectives in parallel, verifies every P0/P1 adversarially (PoC tests where possible), and writes findings plus an internal report and a client report. | `sec-audit` |
| **Fixing** | Fixes one finding at a time, re-runs the related tests and PoC, and updates the report status. Risk can be accepted only by a named person. | `sec-fix SEC-001` |
| **Hardening** | Project-specific defense-in-depth checklist for the infrastructure and operations around the code (network, containers, untrusted-code sandboxes, IAM, secrets, data stores, logging, backup, monitoring, CI/CD) and, for Web3 projects, signing keys, off-chain services, Stellar, upgrades, on-chain monitoring, wallets, dApp domains and external-audit readiness. Each item is marked met / not met / needs confirmation with evidence. | `sec-harden` |

## Supported domains

| Domain | Coverage | Knowledge pack |
|---|---|---|
| **Web** | Backend, frontend, APIs. Frameworks: Django / FastAPI / Flask, Express / NestJS / Fastify, Next.js / React, Spring, legacy Java (Struts2, Shiro, Fastjson), ASP.NET Core, Rails, Laravel, Symfony / ThinkPHP / Yii / WordPress, Go | [sec-web](src/skills/sec-web/README.md) |
| **Web3 — common** | Cross-chain issues (access control, upgrades, oracles, precision, reentrancy, signature replay, MEV) and protocol pages: DEX/AMM, lending, vault/yield, staking, bridge, stablecoin, governance, multisig, airdrop/launchpad, NFT | [sec-web3-common](src/skills/sec-web3-common/README.md) |
| **Web3 — EVM** | Ethereum and EVM chains, Solidity | [sec-web3-evm](src/skills/sec-web3-evm/README.md) |
| **Web3 — Solana** | Anchor, native and Pinocchio programs | [sec-web3-solana](src/skills/sec-web3-solana/README.md) |
| **Web3 — Stellar** | Soroban smart contracts | [sec-web3-soroban](src/skills/sec-web3-soroban/README.md) |
| **Web3 — Move** | Sui, Aptos, Initia | [sec-web3-move](src/skills/sec-web3-move/README.md) |
| **Web3 — TON** | FunC, Tact, Tolk | [sec-web3-ton](src/skills/sec-web3-ton/README.md) |
| **Wallet / DApp** | Wallets, DApp frontends, relayers: key handling, signing display (EIP-712), approval phishing, RPC and supply chain | [sec-wallet-dapp](src/skills/sec-wallet-dapp/README.md) |
| **AI** | LLM apps, agents, RAG, MCP servers: prompt injection, tool abuse, output handling, data exfiltration | [sec-ai-llm](src/skills/sec-ai-llm/README.md) |
| **Mobile** | Flutter, React Native / Expo, iOS (Swift), Android (Kotlin), following OWASP MASVS | [sec-mobile](src/skills/sec-mobile/README.md) |

## Requirements

**Agent:** Claude Code, Codex or Cursor. Claude Code and Codex run audit perspectives in parallel with sub-agents; Cursor runs them one after another.

**On Codex** every command has been run and `sec-audit` has been benchmarked in every domain ([results](bench/results/compare-codex/README.md)). Web, AI and mobile audits score close to Claude Code, but OpenAI stops one to three review sub-agents in many runs, and the code they owned goes unreviewed (the report says so under Limitations). Smart-contract audits are mostly stopped outright; see the warning above. Cursor has not been tested yet.

**Isolated environment for `sec-audit`.** An audit builds the project, installs its dependencies and runs its tests and PoCs, so code from the audited repository runs on the machine. Run audits in a virtual machine, a container or a separate user account with no access to your own credentials, wallets or other projects, especially for code you do not trust.

**Scanners for `sec-audit`.** The coding-time rules and `sec-check` need no tools. `sec-audit` checks for tools before it starts:
- A missing **required** tool stops the audit and prints the install command.
- A missing **recommended** tool lets the audit continue with a manual fallback, noted under *Limitations* in the report.
- A **conditional** tool is only needed when its condition matches the project.

Install commands below are for macOS. Linux commands and the exact checks are in [tools.yaml](src/skills/sec-core/tools.yaml). No install command pipes a downloaded script into a shell: each one uses a package manager, a pinned version or tag, or a pinned release download checked against its sha256 or build attestation.

| Domain | Tool | Level | Install (macOS) |
|---|---|---|---|
| All | gitleaks | required | `brew install gitleaks` |
| All | osv-scanner | required | `brew install osv-scanner` |
| Web, Wallet/DApp, AI, Mobile | semgrep | required | `brew install semgrep` |
| EVM | slither | required | `pipx install slither-analyzer` |
| EVM | forge (Foundry) | required | `brew install foundry` |
| Soroban | cargo-scout-audit | required | `cargo install cargo-scout-audit` |
| Soroban | stellar-cli | required | `brew install stellar-cli` |
| Solana | cargo-clippy | required | `rustup component add clippy` |
| Solana | cargo build-sbf (Agave) | required | `brew install solana && cargo install cargo-build-sbf --version 4.5.0 --locked` |
| Solana | anchor (via avm) | when `Anchor.toml` exists | `cargo install --git https://github.com/solana-foundation/anchor --tag v1.2.2 avm --locked --force && avm install latest && avm use latest` |
| Solana | radar (needs Docker) | recommended | `git clone https://github.com/auditware/radar.git "$HOME/.radar" && git -C "$HOME/.radar" checkout 3439053d8da6339606ec6aee604cf2e1855e43e0 && bash "$HOME/.radar/install-radar.sh"` |
| Move (Sui) | sui | when the package uses the Sui framework | `brew install sui` |
| Move (Aptos) | aptos | when the package uses AptosFramework | `brew install aptos` |
| Move (Initia) | initiad | recommended, when the package uses initia_std | build from `initia-labs/initia` at the project's version tag |
| TON | misti | when `*.tact` exists | `npm install -g @nowarp/misti` |
| TON | souffle | recommended, when `*.tact` exists | `brew install souffle` |
| TON | blueprint | when `package.json` depends on `@ton/blueprint` | `npm install` (project-local) |
| Mobile | mobsfscan | required | `pipx install mobsfscan` |
| Mobile | flutter | when `pubspec.yaml` exists | `brew install --cask flutter` |
| Mobile | Android Lint | recommended, native Android or Flutter with Gradle | `brew install --cask android-commandlinetools && brew install openjdk@17` |
| Mobile | MobSF (needs Docker) | recommended | `docker pull opensecurity/mobile-security-framework-mobsf:latest` |
| AI | SkillSpector | recommended, when the repo has skills, agent config or `.mcp.json` | `uv tool install git+https://github.com/NVIDIA/skillspector.git` |
| AI | modelscan | recommended, when model files (`.pt`, `.pkl`, `.h5`…) exist | `pipx install modelscan` |
| AI | promptfoo | recommended, when a test environment is available | `npm install -g promptfoo` |

## Usage

These are **skills you invoke inside the AI agent's chat**, not terminal commands — there is nothing to run in a shell. Type them where you talk to Claude Code, Cursor or Codex, and the agent carries out the steps (reading code, running the scanners, writing the reports).

| Platform | How to invoke | Example |
|---|---|---|
| Claude Code | slash command with the plugin prefix | `/security:sec-audit` |
| Cursor | slash command | `/sec-audit` |
| Codex | `$` mention, or ask in plain words | `$security:sec-audit`, or "run sec-audit" |

Start by invoking `sec-init` once in each project; it writes the always-on rules to `CLAUDE.md`, `AGENTS.md` or `.cursor/rules/`. The table uses the Claude Code form.

**Language.** Everything is in English by default. Initialize with `/security:sec-init language=zh` to get replies, check results, audit reports and finding text in Simplified Chinese for that project; IDs, severity labels, code and JSON keys stay as they are. Run `/security:sec-init language=en` to switch back.

| Skill (in the agent chat) | When | Output |
|---|---|---|
| `/security:sec-init [language=zh]` | Once per project; again when the project adds a domain or changes language | Always-on security rules for the project, and its output language (default English) |
| `/security:sec-check` | Before a commit or PR | P0–P3 list for the current diff, with fixes (read-only) |
| `/security:sec-audit [paths…]` | Before delivery or at a milestone | `security-audit/findings.json`, one report `report.md` / `.html` (P0/P1 in full, P2 in brief, P3 one line each; rendered by script from `report-text.json`) and the audit's working records in `audit-trail/`; file and entry-point coverage in the report. Scopes above 15,000 lines are split into shards (`--max-shards`, `--max-agents`, `--coverage-threshold`) |
| `/security:sec-fix SEC-001` | After an audit | Fix, verification, and updated report status |
| `/security:sec-fix SEC-002 accept "reason" by <name>` | When a P0/P1 cannot be fixed before delivery | Risk acceptance recorded and listed in the client report |
| `/security:sec-harden [paths…]` | Before delivery, before an external audit, or when the infrastructure changes | `security-audit/hardening/hardening.json`, `report-internal.html`, `report-client.html`; asks what the repo cannot show; links open items to `sec-audit` findings |
| `/security:sec-sync-upstream` | Maintainers, monthly | Suggested updates from upstream security sources |

A typical delivery flow, typed in the Claude Code chat:

```text
/security:sec-audit            # audit, read the P0/P1 list in the reply
/security:sec-fix SEC-001      # fix findings one by one
/security:sec-audit            # re-run; the reports show the new status
```

## Severity

| Level | Meaning | Before delivery |
|---|---|---|
| **P0** Critical | Direct, irreversible loss with no special conditions: stolen or frozen funds, unauthorized access to other users' data at scale, RCE, leaked keys | Must fix |
| **P1** High | Serious loss under some conditions, privilege escalation, long-term DoS | Must fix |
| **P2** Medium | Needs several steps or privileges; missing defense in depth | Should fix |
| **P3** Low / Info | Best practice | Optional |

Web findings follow the OWASP Risk Rating Methodology and contract findings follow the Immunefi Vulnerability Severity Classification. The full rules, including calibration, are in [severity.md](src/skills/sec-core/severity.md). A P0 or P1 that is not fixed must be accepted in writing by a person, never by the AI.

## Design principles

- **Lightweight.** Skills and rules only. No hooks, no CI integration, no service to run.
- **One source, three platforms.** Everything is written once in `src/` and built into Claude Code, Codex and Cursor packages.
- **Load only what applies.** A short always-on rule set routes to domain knowledge packs, which load only when matching code is touched.
- **Tools are mandatory for audits.** Scanners give a reproducible baseline. Missing required tools stop the audit; missing recommended tools are reported, never silently skipped.
- **Evidence over opinion.** Every P0/P1 needs a location, an exploit path and an impact, and is challenged by a second, adversarial pass. Contracts get PoC tests where possible. Without evidence, a finding is downgraded and marked needs-verification.
- **Calibrated severity.** Severity rules are tuned against professionally audited projects, so a P0 means a P0.
- **Read-only audits, human sign-off.** `sec-audit` never changes code. Fixes go through `sec-fix`, and only a named person can accept the risk of an unfixed P0/P1.
- **Credited knowledge.** Checklists are rewritten from open security skills, audit reports and standards, with every source pinned to a commit in [sources.yaml](sources.yaml) and listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Benchmark

The plugin is measured against public projects with published professional audits or security advisories:

1. The code is pinned to the commit that was audited, and the official findings (Critical, High, Medium) become the answer key.
2. The plugin runs a full `sec-audit` with no hints.
3. A separate grading agent matches findings against the key: a full match scores 1, a partial match 0.5. A **strict false positive** is a P0/P1 that is not in the key and does not hold up as a real issue.

Targets whose answer keys informed the rules are tuning targets; their scores are optimistic and are not shown here. The **holdout** targets below had not been read while writing the rules used in this round, and were graded blind (after grading, their misses were added to the rules, so the next round uses new holdouts). Each was audited twice with Claude Code and Claude Opus 5.5; the numbers are the mean of the two runs. Release round of 2026-12 ([full results](bench/results/release-0.2.3/README.md), rules in [bench/SPEC.md](bench/SPEC.md)):

| Domain | Holdout targets | Critical + High + Medium found | Critical + High found | Scanners alone (C + H + M) | Strict P0/P1 false positives per run | Mean cost per run |
|---|---|---|---|---|---|---|
| Web | 4 | 39.75 / 47 (85%) | 30.25 / 35 | 3% | 1 | $34 |
| AI / LLM apps | 4 | 18.5 / 19 (97%) | 13.5 / 14 | 32% | 0 | $16 |
| Solana | 3 | 12 / 16 (75%) | 4 / 5 | 38% | 0.5 | $21 |
| EVM | 4 | 12.25 / 15 (82%) | 0.75 / 1 | 27% | 0 | $22 |
| Stellar Soroban | 3 | 20.5 / 23 (89%) | 13.5 / 14 | 15% | 0.5 | $27 |
| Wallet / dApp | 2 | 12 / 15 (80%) | 4.75 / 5 | 17% | 0 | $36 |
| Mobile | 2 | 7.75 / 9 (86%) | 4 / 5 | 0% | 0 | $39 |
| Move (Sui) | 2 | 5.75 / 7 (82%) | 2.75 / 3 | 0% | 0 | $21 |
| TON | 3 | 11 / 14 (79%) | 4.5 / 5 | 0% | 0 | $24 |
| **All** | **27** | **139.5 / 165 (85%)** | **78 / 87 (90%)** | **14%** | | |

Six domains were run on v0.2.2; Solana, Soroban and TON were run again on new holdouts with the packs in this repository. "Scanners alone" runs the domain's static scanners with default rules and no model, graded the same way. A full audit took 29–50 minutes on average per domain.

**Coding benchmark.** When an agent builds features whose traps the plugin's trigger tables cover, the share of runs that pass both the functional and the security tests rose from 69% to 94% with Claude Sonnet 5.5 and from 50% to 100% with Codex, with no change in functional pass rate and 5–15% more cost ([results](bench-coding/results/release-0.2.3/README.md)). For traps outside those tables there was no gain.

Known gaps: severity matches the official rating in about half of the matches for web, EVM and AI, and in a quarter to a third for Solana, Soroban and wallet audits (mostly rated one level higher); Solana and TON recall is the lowest; most domains have two to four holdout targets, so one key item moves a rate by several points; without the chain's toolchain an audit falls back to static review; on Codex most smart-contract audits are stopped by the provider. Real issues the audits found beyond the official reports are being reported to the projects; their count is published after disclosure.

Per-target grades, including the weak ones, are in [bench/results](bench/results/README.md); how to run and score is in [bench/README.md](bench/README.md). Selected runs are published as readable [example reports](examples/README.md).

## Repository layout

```text
.
├── .claude-plugin/marketplace.json   # Claude Code marketplace (name: 57blocks)
├── .agents/plugins/marketplace.json  # Codex marketplace
├── src/skills/<name>/     # single source: SKILL.md (for the AI), README.md (for people), refs/
├── dist/                  # built packages: claude-code / codex / cursor (committed)
├── scripts/build.mjs      # builds dist/ and validates READMEs, names and links
├── scripts/install-cursor.sh
├── sources.yaml           # upstream sources, pinned commits, licenses
├── docs/                  # knowledge pack format and coverage matrices
├── bench/                 # audit benchmark: targets, answer keys, runner, results
├── examples/              # example reports compared with official audits (published on GitHub Pages)
├── bench-coding/          # coding benchmark: does the plugin reduce vulnerabilities while building features
└── THIRD_PARTY_NOTICES.md
```

## Contributing

- See [CONTRIBUTING.md](CONTRIBUTING.md) for the full guide, and [CHANGELOG.md](CHANGELOG.md) for release notes.
- Edit files under `src/`, run `npm run build` at the repository root, and commit `src/` and `dist/` together.
- Write new knowledge packs following [docs/pack-format.md](docs/pack-format.md), and register them in the `sec-core` routing table and in `sources.yaml`.
- After changing a pack or the severity rules, rerun the affected [benchmark](bench/README.md) targets.

## Limitations

- Without hooks, the coding-time self-check depends on the AI following the rules and can be skipped. `sec-audit` is the backstop.
- When recommended tools are missing (for example Docker-based radar or MobSF), the audit falls back to manual review and says so in the report.
- AI-assisted auditing does not replace a professional audit. High-value contracts should still be audited externally.

## Security

To report a vulnerability in the plugin itself, follow [SECURITY.md](SECURITY.md) instead of opening a public issue.

## License

[Apache License 2.0](LICENSE). Third-party content and attributions are listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
