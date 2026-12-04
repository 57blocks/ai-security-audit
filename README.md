<p align="center">
  <img src="security/assets/banner.svg" alt="57blocks Security Plugin" width="100%">
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-blue" alt="License: Apache-2.0"></a>
  <img src="https://img.shields.io/badge/version-0.1.5-0ea5e9" alt="version 0.1.5">
  <img src="https://img.shields.io/badge/Claude%20Code-supported-34d399" alt="Claude Code">
  <img src="https://img.shields.io/badge/Codex-verified%20(web)-34d399" alt="Codex verified (web)">
  <img src="https://img.shields.io/badge/Cursor-untested-lightgrey" alt="Cursor">
  <a href="CONTRIBUTING.md"><img src="https://img.shields.io/badge/PRs-welcome-brightgreen" alt="PRs welcome"></a>
</p>

<p align="center">
  <b>English</b> · <a href="security/README.zh-CN.md">简体中文</a>
</p>

# 57blocks Security Plugin

**A security plugin for AI coding agents — Claude Code, Codex and Cursor.** It keeps a secure-coding baseline in force while the AI writes code, and before delivery it audits the whole project and produces ranked P0–P3 findings, fixes and client-ready reports.

It covers **web apps and APIs**, **smart contracts** (Solidity / EVM, Solana, Stellar Soroban, Move on Sui / Aptos, TON), **wallets and dApps**, **LLM apps, agents, RAG and MCP servers**, and **mobile apps** (Flutter, React Native, iOS, Android).

> [!WARNING]
> **Do not run `sec-audit` on smart contracts with Codex.** OpenAI's provider stops most contract audits as "possible cybersecurity risk". Use Claude Code for contract audits. Everything else works on Codex. Details in the [plugin docs](security/README.md).

## Why

AI writes most code now, and the security quality of that code varies. The most expensive incidents — stolen funds, data leaks, account takeover — usually come from a handful of well-known mistakes that nobody checked. This plugin turns "is it safe?" into a ranked list of what **must** be fixed (P0/P1) and what can wait (P2/P3), backed by scanners and evidence instead of opinion.

## Features

- **Secure coding while the AI writes code.** A short always-on rule plus per-domain trigger tables of easy-to-miss must-dos (oracle circuit breakers, pull payments, signature replay, prompt-injection boundaries…). The agent self-checks matching changes and fixes P0/P1 on the spot.
- **Pre-commit check.** `sec-check` reviews the current diff and returns a P0–P3 list with fixes.
- **Full-project audit.** `sec-audit` runs the scanners for each domain (semgrep, gitleaks, osv-scanner, slither, …), reviews the code from several perspectives in parallel, verifies every P0/P1 adversarially (with PoC tests where possible), and writes `findings.json` plus internal and client HTML/Markdown reports.
- **Guided fixes.** `sec-fix SEC-001` fixes one finding, re-runs the related tests and PoC, and updates the report. Only a named person can accept the risk of an unfixed P0/P1.
- **Hardening checklist.** `sec-harden` produces a project-specific defense-in-depth checklist for infrastructure, CI/CD, secrets and, for Web3, signing keys, upgrades and on-chain monitoring.
- **Calibrated severity.** OWASP Risk Rating for web, Immunefi classification for contracts, tuned against professionally audited projects.
- **Measured.** Benchmarked against public projects with published audits: across 18 targets every Critical/High in the answer keys was found except one partial match, with no strict P0/P1 false positives ([results](security/bench/results/README.md)).

## Quick start

### 1. Install

**Claude Code**
```bash
claude plugin marketplace add 57blocks/security-plugin
claude plugin install security@57blocks
```

**Codex**
```bash
git clone https://github.com/57blocks/security-plugin.git ~/57blocks-security-plugin
codex plugin marketplace add ~/57blocks-security-plugin
codex plugin add security@57blocks
```

**Cursor**
```bash
git clone https://github.com/57blocks/security-plugin.git ~/57blocks-security-plugin
sh ~/57blocks-security-plugin/security/scripts/install-cursor.sh /path/to/your/project
```

Updating, scanner requirements and platform notes: see [Installation](security/README.md#installation) and [Requirements](security/README.md#requirements).

### 2. Use

These are skills you invoke **inside the agent's chat**, not shell commands (Claude Code form shown; Cursor uses `/sec-audit`, Codex `$security:sec-audit`):

```text
/security:sec-init             # once per project: enable the always-on security rules
/security:sec-check            # before a commit or PR: check the current diff
/security:sec-audit            # before delivery: full audit, P0–P3 report
/security:sec-fix SEC-001      # fix findings one by one, then re-run sec-audit
/security:sec-harden           # infrastructure and operations hardening checklist
```

Add `language=zh` to `sec-init` for replies and reports in Simplified Chinese.

## Supported domains

| Domain | Coverage |
|---|---|
| Web | Django, FastAPI, Flask, Express, NestJS, Next.js, Spring, ASP.NET Core, Rails, Laravel, Go and more |
| Web3 | EVM / Solidity, Solana (Anchor, native, Pinocchio), Stellar Soroban, Move (Sui, Aptos, Initia), TON (FunC, Tact, Tolk), plus DeFi protocol pages (DEX, lending, vaults, bridges, stablecoins, governance…) |
| Wallet / dApp | Key handling, EIP-712 signing display, approval phishing, RPC and supply chain |
| AI | LLM apps, agents, RAG, MCP servers: prompt injection, tool abuse, output handling, data exfiltration |
| Mobile | Flutter, React Native / Expo, iOS, Android, following OWASP MASVS |

Per-domain knowledge packs are listed in [security/README.md](security/README.md#supported-domains).

## Documentation

- [Plugin guide](security/README.md) — full usage, severity levels, requirements, design principles
- [Benchmark](security/bench/README.md) and [results](security/bench/results/README.md)
- [Knowledge pack format](security/docs/pack-format.md)
- [Upstream sources](security/sources.yaml) and [third-party notices](security/THIRD_PARTY_NOTICES.md)

## Repository layout

```text
.
├── .claude-plugin/marketplace.json   # Claude Code marketplace (name: 57blocks)
├── .agents/plugins/marketplace.json  # Codex marketplace
└── security/
    ├── src/skills/<name>/            # single source: SKILL.md (for the AI), README.md (for people)
    ├── dist/                         # built packages for claude-code / codex / cursor (committed)
    ├── scripts/                      # build and Cursor install scripts
    ├── bench/                        # audit benchmark: targets, answer keys, runner, results
    └── bench-coding/                 # coding benchmark: does the plugin reduce vulnerabilities while building features
```

## Contributing

Contributions are welcome — new knowledge-pack items, framework coverage, benchmark targets and bug reports. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Security

To report a vulnerability in the plugin itself, please follow [SECURITY.md](SECURITY.md) instead of opening a public issue.

## Disclaimer

AI-assisted auditing does not replace a professional security audit. High-value smart contracts and systems should still be audited externally. The plugin is provided "as is", without warranty of any kind; see the license.

## License

[Apache License 2.0](LICENSE). Knowledge packs contain content rewritten from open-source projects; their licenses and attributions are listed in [THIRD_PARTY_NOTICES.md](security/THIRD_PARTY_NOTICES.md).

Built and maintained by [57blocks](https://57blocks.com).
