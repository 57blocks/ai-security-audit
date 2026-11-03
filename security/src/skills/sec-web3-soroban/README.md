# sec-web3-soroban

Security knowledge pack for Stellar Soroban smart contracts (Rust + `soroban-sdk`). The AI loads it when writing or auditing Soroban contracts (`Cargo.toml` depends on `soroban-sdk`, or `contracts/**/*.rs`). Depends on `sec-web3-common` (cross-chain general items).

**Covers**
- Soroban attacker model and platform guarantees (to avoid false positives about reentrancy, delegatecall, standard authorization replay, etc.)
- 48 checklist items SOR-01~48: authorization (`require_auth`, authorization tree, `__check_auth`, CAP-71 delegation), initialization/upgrade/admin, storage types and TTL, i128 arithmetic, error handling, DoS and resource limits, external calls, SEP-41 / SAC tokens, slippage, randomness, oracles, events, dependency pinning
- PoC guide (testutils, pitfalls of `mock_all_auths`, `env.auths()` / `mock_auths` assertions): `refs/poc-guide.md`
- Pre-audit readiness (invariants, STRIDE, cargo-fuzz, Sunbeam / Komet, Audit Bank): `refs/pre-audit-readiness.md`

**Does not cover**
- Frontend / wallet / transaction building (network passphrase, simulation, trustline prompts) -> web and wallet packs
- Account and multisig configuration for classic Stellar operations (non-contract), anchors (SEP-6/24/31)
- General DeFi economic attack details (flash loans, first depositor, governance attacks) -> `sec-web3-common`
- Dedicated review of ZK verifiers and cross-chain bridge contracts

## Upstream sources

| Source | commit | License | Parts used |
|---|---|---|---|
| stellar/stellar-dev-skill | `313832e9` | Apache-2.0 | skills/smart-contracts/security.md (threat model, platform guarantees, 11 vulnerability classes, checklist, tools and audits), development.md (storage/TTL, authorization tree, custom accounts, constructors, tokens/SAC, upgrades, resource limits), testing.md (authorization tests, fuzz, fork, mutation), SKILL.md (release profile) - main source, translated and rewritten |
| coinfabrik/scout-audit | `f99a7982` | MIT | docs/docs/detectors/soroban/*.md: detector names and issue descriptions mapped to SOR items; README (installation, output formats, default nightly toolchain) |
| OpenZeppelin/stellar-contracts | `ddc327eb` | MIT | packages/access (ownable two-step transfer, access_control), packages/contract-utils/src/upgradeable (migration/schema warnings), pausable (warning that the low-level functions contain no auth) |
| Certora, "Your Roadmap to a Soroban Security Audit" | Web page, accessed 2026-11-02 | Cited and rewritten | Invariants, STRIDE, fuzz, Sunbeam, CI toolchain |
| Veridise, "Soroban Security Checklist: Prepare for Your Audit" | Web page, accessed 2026-11-02 | Cited and rewritten | Vec/Map inputs, panic_with_error for easier fuzzing, contract dependencies, unbounded data in instance, scattered storage |
| developers.stellar.org Threat Modeling How-To Guide | Web page, accessed 2026-11-02 | Cited and rewritten | Four-question method, STRIDE numbering |
| stellar.org Soroban Audit Bank | Web page, accessed 2026-11-02 | Cited and rewritten | Eligibility, process, fees |
| sorobansecurity.com (now redirects to stellarsecurityportal.com) | Web page | Link only | Further reading (page is dynamically loaded; body could not be fetched) |

**NOTICE (Apache-2.0 attribution)**: Parts of this pack are adapted from stellar/stellar-dev-skill (https://github.com/stellar/stellar-dev-skill, commit 313832e98b7606feba2cb0b03c4f9542b2d0c4c3). Copyright belongs to its authors; licensed under the Apache License 2.0. Changes: reorganized into SOR-numbered checklist items, rewrote example code, and added audit perspectives. Upstream provides no NOTICE file. Full Apache-2.0 text: https://www.apache.org/licenses/LICENSE-2.0

## Required audit tools

```bash
# 1. Build (artifact < 128KB; the release profile must include overflow-checks = true)
rustup target add wasm32v1-none
cargo install --locked stellar-cli
stellar contract build

# 2. Unit / property tests (Env::default() already enables mainnet resource limits)
cargo test

# 3. Scout static analysis (needs a rustup-managed toolchain; Scout 0.3.17's default detector toolchain is nightly-2025-09-18,
#    installed automatically on first run; if that fails, install the matching nightly and components manually per its docs)
cargo install cargo-scout-audit --locked
cargo scout-audit --output-format json        # also supports html, sarif, md, etc.
# Docker option (linux/amd64): coinfabrik/scout:0.3.17

# Optional
cargo install --locked cargo-fuzz && cargo +nightly fuzz run <target>
cargo install --locked cargo-mutants && cargo mutants
```

Map Scout results by detector name to the items in SKILL.md marked "Scout detector: xxx", then triage manually. Scout cannot find business-logic authorization errors (SOR-02/03/04/09/10), TTL design errors (SOR-21/23/24), or token semantics issues (SOR-36~42); these must be reviewed manually.

## Known limitations

- The Soroban protocol and SDK evolve quickly (protocol 23 automatic restore, 26 `extend_ttl_with_limits` / 256-bit checked arithmetic, 27 CAP-71 delegation); items are based on material from the SDK 25-28 era. Network resource limits are adjusted by validator vote; take quoted values from `stellar network settings`.
- testutils API names in the PoC templates (e.g. `register_stellar_asset_contract_v2`, `set_auths`, the restriction of `mock_all_auths` on non-root authorization) may change across SDK versions; check against the project's pinned version before use.
- Oracle interfaces such as Reflector and their timestamp units were not verified one by one in this pack; SOR-45 requires confirming them against the documentation of the oracle in use.
- sorobansecurity.com now redirects to stellarsecurityportal.com, which is dynamically rendered; its vulnerability database content was not fetched and was not used for rewriting.
- Audit Bank fees and process numbers come from the official site accessed on 2026-11-02 and may change.
