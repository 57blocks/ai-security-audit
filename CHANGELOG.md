# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Security
- Install commands no longer pipe a downloaded script into a shell. Foundry, rustup, Agave `cargo build-sbf`, Sui, Aptos and Acton now install through Homebrew, `cargo install --locked` with a pinned version, or a pinned GitHub release checked against its sha256 or build attestation (`gh attestation verify`) before unpacking. avm is pinned to an Anchor tag and radar to a commit. Applies to `tools.yaml`, the README install tables and the EVM, Solana, Move and TON pack READMEs.
- Fixes from a sec-audit of the plugin's own scripts, runners and workflows (2 High, 11 Medium; each with regression tests):
  - Outputs under `security-audit/` are never written through symlinks; `coverage.py inventory` refuses to start when the audited repository committed any link there, and sec-audit checks for links first.
  - An earlier accepted-risk or false-positive decision read from the project's `findings.json` that closes a finding found again is listed in the report and tickets for the client to confirm, and needs its reason.
  - `install-cursor.sh` accepts only plain file names from its manifest and refuses symlinked `.cursor` directories and files.
  - `check_report.py` fails when gitleaks did not run (`--no-gitleaks` to proceed deliberately); the built-in patterns now cover Slack webhooks, Twilio, age and Shopify keys.
  - Redaction and suppression-marker regexes no longer take exponential, cubic or quadratic time on crafted lines.
  - Scripts that read the audited project follow symlinks only inside it and skip devices, pipes and files over 5 MB.
  - Earlier open findings are kept (notRevalidated) when no coverage summary exists; records with an unknown status are kept and listed.
  - `bench scan` runs scanners that build or load target code (cargo clippy/scout, slither, Gradle, Move builds) only with `BENCH_SCAN_BUILD=1`; `bench/clean.py` runs git only against the checkout's own `.git` with fsmonitor off.
  - Report and ticket Markdown escapes backticks and brackets, so text from an audited repository cannot become HTML or links.
  - A finding's status is validated, and closed statuses need their owner, reason or verification.

## [0.2.4] - 2026-12-30

### Added
- Four example reports compared with published professional audits: LitmusChaos ChaosCenter (7ASecurity), Phi protocol (Code4rena 2024-08), Walrus Move contracts (OtterSec) and Solana Record Service (Zenith), in `examples/`. Findings still present in the projects' current code are withheld while they are disclosed to the maintainers.
- W3-120 (twin paths that must agree: enter/exit unwinding, alternate execution paths sharing the executed flag, inherited public functions bypassing wrapper bookkeeping, predicates after removal, sentinels at creation and consumption, limits for every holder, owner-only functions with no wrapper in the owning contract, migrations releasing old locks, tokenized ownership) and W3-121 (loop caches never updated, setters whose validation reopens closed windows, unchecked caller-supplied result arrays, hand-written math formulas checked at known values). W3-17 sweeps every division and catches `10**decimals` truncation and unscaled price ratios; SOL-33 covers holder helpers that skip the token account's mint; MOV-34 covers uncapped strings in shared objects; the launchpad page covers atomic flash-loan graduation. From the misses of the public-audit example targets.
- sec-audit leaves the machine as it found it: everything the audit starts (scanner services, live-mode containers and servers, local forks, validators and nodes, SSRF listeners) is recorded in `security-audit/raw/started.txt` and stopped before the final reply, also after a safety stop or `--finalize`; anything already running is left alone. radar's `run` command now stops the four containers it starts (api, celery worker, rabbitmq, postgres) when they were not running before, whatever radar's exit status.
- Coverage-gap analysis against public findings: independent agents collected 1,044 High/Critical/Medium findings from 2020–2024 reports, advisories, contests and post-mortems (web 161, mobile 161, wallet/dApp 149, Solana 147, Move 152, EVM 159, TON 115; benchmark targets excluded), classified each against the packs (covered 68% web, 63% mobile, 52% wallet/dApp, 67% Solana, 59% Move, 47% EVM, 55% TON) and grouped the rest into principles, which were added: new items WEB-132–135, MOB-85–88, WAL-85–88, SOL-78–79, MOV-70–71, EVM-124, W3-118–119, TON-61, plus extensions to more than a hundred existing items and the protocol pages. The corpus projects are listed in `bench/gap-corpus-projects.md` and are excluded from future holdouts.
- sec-audit change audits (`--changes <base>..<head>` or a patch file, `refs/change-mode.md`): changed functions read in full first with callers and callees, unchanged readers of new types, versions and optional inputs checked, a required `change-map` appendix, the range named in the report's Scope; `scope.changes` in findings.json.
- sec-audit threat model lists each security feature with the adversary it exists to stop; dismissals that rest on "the attacker would already hold that" go to the dismissal review when a feature in scope answers that adversary.
- Checklist reasoning from four public audits the plugin under-detected (SukukFi, Crestal Network, Wikimedia OATHAuth, Realms): fulfilled-but-unclaimed redemptions that move later losses onto remaining holders (W3-70), phase and allowlist gates on every entry point (W3-86), ids derived from hashed fields that collide (W3-68), self-registration into a list other users trust (W3-01), mandatory decryption and owner binding for encryption at rest (WEB-47), OTP guesses checked against many factors and limits kept in caches that fail open (WEB-16), disabling 2FA within a reauthentication window (WEB-76), WebAuthn credential key strength (WEB-78), versioned account loaders (SOL-04) and transfer fees applied on the path actually taken (SOL-36).

### Changed
- Severity under-rating corrected (key items rated one level low in the example round): permanently blocking a chosen user's exit or account, or wiping other users' earned rewards, is P1 griefing; taking others' accrued rewards at will is rated like theft; a wrong stored value, a reverting function, a control that does not work or stranded tokens are functional impact (P2, not `[SEV-no-impact]`); a routine admin action that strands user funds is P2; a fee in the wrong unit keeps P2; a transfer outside the user's authorised bounds is at least P1; relying on the product's own records and controls is not a victim action, and bypassing a control the product enforces is VI:H.
- Severity calibration against benchmark over-rating (13 High findings rated P0, 25 Medium findings rated P1 across the 0.2.3 release round and the example runs): griefing where the attacker gains nothing is P2 by default, P1 only for unrecoverable freezes of others' principal, blocked time-windowed flows or long protocol-wide outages; racing a deployment or initialization is P2 when the team's own setup call fails or the takeover is visible before users arrive (`[SEV-deploy-race]`); web3 fund loss that needs a victim action beyond the product's normal approvals is at most P1; W3-35 rates a sandwich of a user's own swap P2 and pooled or protocol-owned swaps P1.
- Benchmark grading follows the report's scale: where the scale has no Critical level (Code4rena, Sherlock, CodeHawks, Cantina competitions), a key High matches a P0 or P1 finding.

## [0.2.3] - 2026-12-28

### Added
- Value-accounting method for contract audits (`sec-web3-common/refs/method-value-accounting.md`): one row per value write with amount source, fees in each check, units, rounding, bounds, freshness and counterparts, plus Solana, Soroban and TON specifics. Used by perspective 2 in Solana and Soroban and as TON lens 7.
- sec-audit: downgrade tags in `severityRationale` (`[SEV-…]`), dismissal categories, a dismissal-and-downgrade review by a fresh sub-agent, `--finalize` to rebuild `findings.json` and the reports from finding files, and a second reading of the one or two groups with the most value writes in contract audits.
- `check_report.py` rejects downgrades without a tag and dismissals without a category.
- New and extended checklist reasoning from benchmark misses: identity re-checks after executed instructions (SOL-26), packed instruction-argument structs (SOL-59), wrapped size arithmetic (SOL-31), shorter rewrites of serialized lists (SOL-21), init-time parameters reset by close and re-init (SOL-77), signer stripping per authority type and admin signers that can only act through the program they call back into (SOL-24), variant branches (W3-86), threshold 0 before the signer set is installed (W3-05), unbounded swap price limits (W3-35), re-keyed external accounts (W3-41), bridge refund paths, Soroban reply binding and `require_auth` on a passed-in sender, NFT approvals and offer references, TON notification handlers (TON-59) and forward fees (TON-17), cap ranges, owed balances, per-asset conservation and shortfall branches in value accounting.
- TON lending-pool protocol page (`sec-web3-ton/refs/proto-lending-pool.md`).
- Release benchmark: specification (`bench/SPEC.md`), lines-audited measurement, scanner-only baseline (`run.py scan`), pinned chain toolchains per target, new holdouts (solana-13..15, soroban-9..11, ton-5..7), the release-round results (`bench/results/release-0.2.3/`) and the coding benchmark release table (`bench-coding/results/release-0.2.3/`).

### Changed
- sec-audit writes one report, `report.md` / `report.html`, in place of the client and internal reports: every P0/P1 in full, as detailed as findings.json (with proof, fix diff, severity rationale and CVSS; `check_report.py` rejects P0/P1 wording that cuts detail), each field under its own heading with an indented body, its text cut into paragraphs, labelled lines and lists, each P2 in one short paragraph (`brief` in report-text.json), each P3 as one table row. The audit's working records (scanner triage, dismissed candidates, threat model, review appendices, per-finding item and severity rationale) move to `audit-trail/appendices.md`. `check_report.py` applies its audit-internals check to the whole report; `--client-report`, `client.detail` and `client.share` are gone. report-text.json takes a flat shape with a `trail` object; the older `client` / `internal` shape is still read. On three release-round audits the report is 26–41% of the old internal report's words (ton-6: 20,764 → 8,584).
- Skills simplified for the current model after a prompt audit; item ownership between perspectives cleaned up; pack descriptions name the plugin.
- False-positive rules: a guard missing on one path counts only when that path gains the attacker something (W3-86, SOL-24); feature-gated checks are P3 when the deployed build has them (SOL-66); a trigger that rests on an uncomputed fee or threshold is P2 `needs-verification`; "no exploit today" does not apply to undeployed builds.
- W3-35 has a P2 variant when the loss is limited to the caller's own swap.
- Benchmark grading: P0/P1 findings that match Low/Info key rows or acknowledged issues are neither real issues beyond the key nor false positives.

### Fixed
- The HTML report no longer carries a second copy of its body inside an HTML comment (the template's comment named the body placeholder).
- Benchmark runner: files listed in `remove_before_audit` are also removed from the checkout's git history, so an audit cannot read them back with `git show`; Soroban PoCs share one cargo target directory; `findings.json` is assembled when a run ends with finding files only.
- Scanner baseline: cargo-scout runs without the target's `RUSTUP_TOOLCHAIN` and per crate when there is no workspace manifest; android-lint is skipped when no Android SDK is installed.

### Removed
- A client name that appeared in an example in `sharding.md` and `render_report.py` (also removed from the repository history).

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

[Unreleased]: https://github.com/57blocks/ai-security-audit/compare/v0.2.4...HEAD
[0.2.4]: https://github.com/57blocks/ai-security-audit/compare/v0.2.3...v0.2.4
[0.2.3]: https://github.com/57blocks/ai-security-audit/compare/v0.2.2...v0.2.3
[0.2.2]: https://github.com/57blocks/ai-security-audit/compare/v0.2.1...v0.2.2
[0.2.1]: https://github.com/57blocks/ai-security-audit/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/57blocks/ai-security-audit/compare/499db74...v0.2.0
[0.1.5]: https://github.com/57blocks/ai-security-audit/compare/v0.1.4...499db74
[0.1.4]: https://github.com/57blocks/ai-security-audit/compare/v0.1.3...v0.1.4
[0.1.3]: https://github.com/57blocks/ai-security-audit/compare/v0.1.2...v0.1.3
[0.1.2]: https://github.com/57blocks/ai-security-audit/compare/v0.1.1...v0.1.2
[0.1.1]: https://github.com/57blocks/ai-security-audit/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/57blocks/ai-security-audit/releases/tag/v0.1.0
