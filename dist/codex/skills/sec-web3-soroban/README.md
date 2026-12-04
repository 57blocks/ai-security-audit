# sec-web3-soroban

Security knowledge pack for Stellar Soroban smart contracts (Rust + `soroban-sdk`). The AI loads it when writing or auditing Soroban contracts (`Cargo.toml` depends on `soroban-sdk`, or `contracts/**/*.rs`). Depends on `sec-web3-common` (cross-chain general items).

**Covers**
- Soroban attacker model and platform guarantees, with the exceptions that matter (self re-entry into `__check_auth`, signed entries matched at any frame, implicit invoker and source-account authorization), and a noise list to avoid false positives about reentrancy, gas, `delegatecall` and archival
- 89 checklist items SOR-01~89 in `refs/items-*.md`: the auth tree (SOR-01~05, 09, 10, 49~57), custom accounts and smart wallets (SOR-06~08, 58~63), initialization, upgrades, executable references, factories, macros and role lifecycle (SOR-11~17, 64~68, 89), storage, TTL and data encoding (SOR-18~26, 69~72), arithmetic and ledger time (SOR-27~30, 73, 74), errors, resource limits and cross-contract calls (SOR-31~38, 75~77), SEP-41 / SAC tokens and the classic asset layer (SOR-39~43, 78~81), oracles, randomness, events and dependency advisories (SOR-44~48, 82), cryptography and ZK verifiers (SOR-83~88)
- Protocol pages with Soroban specifics: lending, AMM, oracle, vault, bridge, smart wallet, governance, RWA (`refs/proto-*.md`)
- PoC guide (testutils, pitfalls of `mock_all_auths`, `env.auths()` / `mock_auths` / `set_auths`): `refs/poc-guide.md`
- Pre-audit readiness (invariants, STRIDE, cargo-fuzz, Sunbeam / Komet, Audit Bank): `refs/pre-audit-readiness.md`

**Does not cover**
- Frontend / wallet / transaction building (network passphrase, simulation, trustline prompts) -> web and wallet packs
- Account and multisig configuration for classic Stellar operations (non-contract), anchors (SEP-6/24/31)
- General DeFi economic attack details (flash loans, first depositor, governance attacks) -> `sec-web3-common`
- Circuit-level review of ZK proofs (the verifier contract and its inputs are covered: SOR-83~85)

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
| sorobansecurity.com (now redirects to stellarsecurityportal.com) | Web page | Link only | Further reading; the portal's JSON data was read for the 2026-11 update (row below) |
| stellar/stellar-dev-skill (update) | `fb63412d` | Apache-2.0 | 2026-11 update: CAP-85 upgrade API, `try_` result nesting, resource limits, SEP-41 signatures, issuer lock and SAC admin order (skills/assets), ZK pitfalls (skills/zk-proofs) |
| mariaelisaaraya/stellar-security-guide | `87e4b478` | MIT | Two checks rewritten: overwrite instead of accumulate (W3-96), parallel `Vec` argument lengths (SOR-35) |
| stellar/rs-soroban-env, rs-soroban-sdk, stellar-protocol | `0c99950e`, `bd6cc60f`, `ced008c3` | Apache-2.0 | Facts only, cited by path or CAP number: auth matching, self re-entry, error recoverability, decoding changes, CAP-46~90 |
| GitHub security advisories (rs-soroban-sdk, rs-soroban-env, rs-soroban-poseidon, stellar-core, OpenZeppelin/stellar-contracts) | GHSA ids | Cited | SOR-47 advisory table, SOR-51, SOR-68, SOR-83, SOR-85 |
| Public audit reports (OpenZeppelin stellar-contracts v0.1–v0.5, v0.7, v0.8; Blend; Reflector; Soroswap; Phoenix; Aquarius; Peridot; Axelar; LayerZero Stellar; Allbridge; RedStone; Pyth; Band; FxDAO; Slender; Script3 Governor; HOT; Spectra; Volta; Matrixdock and others) | Report pages and PDFs | Cited by finding id, paraphrased | Examples in item Source lines and protocol pages. Not used: OpenZeppelin v0.6 audit, DeFindex, Code4rena 2026-04 K2, Comet (benchmark holdouts) |
| Stellar Security Portal (stellarsecurityportal.com) JSON data | 944 findings, read 2026-11-12 | Cited by report | Recurring classes and examples |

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

Map Scout results by detector name to the items in `refs/items-*.md` marked "Scout detector: xxx", then triage manually. Scout cannot find business-logic authorization errors (SOR-02/03/04/09/10, SOR-49~63), TTL design errors (SOR-21/23/24, SOR-69), or token semantics issues (SOR-36~42, SOR-78~81); these must be reviewed manually.

## Known limitations

- The Soroban protocol and SDK evolve quickly; items are checked against protocol 29, soroban-sdk 29 and the protocol 30 changes already implemented (CAP-84 muxed contract addresses, CAP-87 ML-DSA, CAP-88 millisecond close times). Items name the SDK or protocol version where behaviour differs. Network resource limits are adjusted by validator vote; take quoted values from `stellar network settings`.
- testutils API names in the PoC templates (e.g. `register_stellar_asset_contract_v2`, `set_auths`, the restriction of `mock_all_auths` on non-root authorization) may change across SDK versions; check against the project's pinned version before use.
- Oracle interfaces such as Reflector and their timestamp units were not verified one by one in this pack; SOR-45 requires confirming them against the documentation of the oracle in use.
- Audit Bank fees and process numbers come from the official site accessed on 2026-11-02 and may change.
