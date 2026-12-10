# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.2.2] - 2026-12-10

### Added
- sec-mobile v2: 27 new items (MOB-58..84), among them log sinks reached through interpolation and `canOpenURL`, push payloads and forged notification extras, IPC deserialization, URI grant leaks, App Intents and Spotlight, links handed to system URL handlers, deep links that bypass the app lock, credentials attached by loose origin matching, WebView permission and popup callbacks, Capacitor/Cordova configuration, framework bridge methods, release signing, SDK consent order, review bypasses, in-app purchase verification, client-authoritative logic, Firebase/Supabase/Cognito rules and scanned input.
- sec-mobile: an attacker-start table that caps each finding's severity, an entry-map and data-flow audit lens, and bridge-surface and BaaS-rules steps. Three coding trigger rows from new probes.
- Benchmark: six mobile targets (Wire iOS, Element X Android, Notesnook, Firefox for iOS, Mattermost Mobile, LocalSend) with baseline and v2 results.

### Changed
- sec-mobile item bodies moved from `SKILL.md` into `refs/items-*.md`, with an index in `SKILL.md`; item IDs are unchanged.
- Two upstream sources added: `harshdhamaniya/mobile-security-skill` and `rahimdev4/app-store-audit-skill` (both MIT).

### Fixed
- Benchmark runner: `claude -p` runs now wait for background sub-agents (`CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0`) instead of exiting before `findings.json` is written.

## [0.2.1] - 2026-12-08

### Changed
- The repository is renamed to `57blocks/ai-security-audit`. Install with `claude plugin marketplace add 57blocks/ai-security-audit`; the old URL redirects, and the marketplace name `57blocks` and the plugin id `security@57blocks` are unchanged. The example reports site moved to https://57blocks.github.io/ai-security-audit/.

## [0.2.0] - 2026-12-04

### Added
- Open-source release under the Apache License 2.0, with `CONTRIBUTING.md`, `SECURITY.md`, issue and pull request templates, and CI that builds the plugin and checks that `dist/` is up to date.
- Demo GIF of `sec-check` in the README, and an example report: a full `sec-audit` run on the public Code4rena 2025-01 Pump Science contest code, mapped against the official audit (`examples/`).

### Changed
- The repository is now `57blocks/security-plugin`, and the plugin lives at the repository root instead of `security/`. Install commands use `57blocks/security-plugin`; the marketplace name `57blocks` and the plugin id `security@57blocks` are unchanged.

### Fixed
- Report template: P1 and P2 severity badges now meet WCAG AA contrast.

### Removed
- Internal planning documents and raw coding-benchmark probe outputs.

## [0.1.5] - 2026-12-01

### Added
- Codex support verified: every command was run on Codex, and `sec-audit` was benchmarked in every domain. Platform-specific blocks in the skills cover the differences between Claude Code, Codex and Cursor.

### Changed
- Documentation warns against running `sec-audit` on smart contracts with Codex, because OpenAI stops most contract audits as possible cybersecurity risk.

## [0.1.4] - 2026-11-30

### Added
- `sec-harden`: project-specific defense-in-depth checklist for infrastructure and operations (network, containers, untrusted-code sandboxes, IAM, secrets, data stores, logging, backup, monitoring, CI/CD) and, for Web3 projects, signing keys, off-chain services, upgrades, on-chain monitoring, wallets, dApp domains and external-audit readiness.

## [0.1.3] - 2026-11-25

### Added
- Coding-time per-domain trigger tables: short, specific must-dos that the agent self-checks when a change matches.
- Coding benchmark (`bench-coding/`) that measures whether the plugin reduces vulnerabilities while an agent builds features.

### Changed
- `sec-fix` re-renders and checks the reports after each fix.

## [0.1.2] - 2026-11-23

### Added
- `sec-audit` reports are rendered by script from structured data (`report-text.json`) into Markdown and HTML, with automatic report checks.
- Two scan levels and read groups for large scopes.

## [0.1.1] - 2026-11-20

### Added
- `sec-audit --max-agents` to cap the number of review sub-agents.

## [0.1.0] - 2026-11-19

First tagged version.

### Added
- Skills: `sec-init`, `sec-check`, `sec-audit`, `sec-fix`, `sec-sync-upstream`.
- Knowledge packs for web, EVM, Solana, Stellar Soroban, Move (Sui, Aptos, Initia), TON, wallets and dApps, AI / LLM / MCP, and mobile, plus Web3 protocol pages.
- `sec-audit` file and entry-point coverage in both reports, and sharding for scopes above 15,000 lines.
- Audit benchmark (`bench/`) against public projects with published professional audits.

[Unreleased]: https://github.com/57blocks/ai-security-audit/compare/v0.2.1...HEAD
[0.2.2]: https://github.com/57blocks/ai-security-audit/compare/v0.2.1...v0.2.2
[0.2.1]: https://github.com/57blocks/ai-security-audit/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/57blocks/ai-security-audit/compare/c039973...v0.2.0
[0.1.5]: https://github.com/57blocks/ai-security-audit/compare/v0.1.4...c039973
[0.1.4]: https://github.com/57blocks/ai-security-audit/compare/v0.1.3...v0.1.4
[0.1.3]: https://github.com/57blocks/ai-security-audit/compare/v0.1.2...v0.1.3
[0.1.2]: https://github.com/57blocks/ai-security-audit/compare/v0.1.1...v0.1.2
[0.1.1]: https://github.com/57blocks/ai-security-audit/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/57blocks/ai-security-audit/releases/tag/v0.1.0
