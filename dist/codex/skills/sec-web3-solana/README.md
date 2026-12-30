# sec-web3-solana

Security knowledge pack for Solana on-chain programs (Anchor / native `solana-program` / `pinocchio`). The AI loads it when writing or auditing a Solana program (an `Anchor.toml` exists, or `programs/**/*.rs`, or a dependency on `anchor-lang` / `solana-program` / `pinocchio`). Depends on `sec-web3-common` (cross-chain items W3-xx).

**Covers**
- Solana attacker model and platform guarantees (to avoid false positives about indirect reentrancy, forged signatures, cross-program account rewrites, writable privilege escalation, etc.)
- 50 checklist items SOL-01~50: account validation (signer, owner, relationships, discriminator, `UncheckedAccount`, native/pinocchio, sysvar, `remaining_accounts`, duplicate accounts, Anchor constraint pitfalls, role-account invariants); PDA (bump, signer seeds missing bump, seed validation, sharing, concatenation collisions, address pre-creation (including third-party program accounts)); lifecycle (re-initialization, init front-running, closing, rent, realloc, layout upgrades); CPI (arbitrary CPI, signer privilege propagation, reload, post-CPI re-checks, swallowed errors); instruction introspection and ed25519 verification; arithmetic; SPL Token and Token-2022 (transfer fee, transfer hook, permanent delegate and other extensions, mint/freeze authority, wSOL); oracles (Pyth pull, Switchboard); slippage; randomness; CU/transaction-size DoS; ALT/versioned transactions; upgrade authority; dependencies and builds
- 26 items added in v2 (SOL-51~76): Token-2022 mint recreation, close conditions, memo-required destinations, metadata pointers, account sizing, permissioned mints and confidential transfers; transient owner spoofing, `unsafe`/zero-copy casts, Pinocchio lazy parsing, zero-copy lifecycle, stack/heap limits, write-lock contention, failing lamport payouts; privileged actions without freshness (durable nonces), shipped debug instructions, migration lifecycle, slot-vs-seconds, floats; events and logs as proof, keepers, sponsored fee payers, compressed state, signed price payloads, callback double-credit, native stake authorities
- SOL-77 (gap-mining of 2025-2026 audit reports): child accounts that outlive a closed and re-created parent
- SOL-78~79 (gap analysis of 2021-2024 public findings): exit paths that depend on accounts the admin or counterparty controls; journaled or deferred execution
- Two method lenses (account graph, CPI and privilege flow), invariant fuzzing with a donation pass, and five protocol pages (launchpad, LST/stake pool, Token-2022 integration policy, multisig/executor, compression): `refs/method-*.md`, `refs/proto-*.md`
- Anchor account types and constraints quick reference (what is checked / what is not / native equivalents / 0.x-1.x-2.0 differences): `refs/anchor-constraints.md`
- PoC guide (harness by finding type and evidence levels, LiteSVM attack test template, forged accounts, malicious callee programs, introspection, time/oracle/CU, anchor test, Surfpool mainnet fork, Mollusk, Trident, Crucible): `refs/poc-guide.md`

**Does not cover**
- Frontend / wallet / transaction building and signing UX (owned by the wallet pack); web security of off-chain relayer and keeper services (`sec-web`)
- General DeFi economic attack details (flash loans, first depositor, governance) -> `sec-web3-common`
- Validator/consensus layer, the Firedancer/Agave clients themselves, differences in SVM side chains (Eclipse, etc.)
- Cryptographic correctness of ZK compression proofs and confidential-transfer proofs (SOL-57 and SOL-73 cover only how a program integrates them)

## Upstream sources

| Source | commit | License | Parts used |
|---|---|---|---|
| slowmist/solana-smart-contract-security-best-practices | `1efbc2e9` | Apache-2.0 | All README.md sections (Common pitfalls, Attacks using the Anchor framework, Case Analysis: Wormhole sysvar, Jet arbitrary withdrawal) - main source, translated and rewritten as SOL items |
| solana-foundation/anchor (now redirects to otter-sec/anchor) | `d5b56d8d` | Apache-2.0 | docs/content/docs/references/account-constraints.mdx, account-types.mdx, security-exploits.mdx; docs-v2/.../v1/security/footguns.mdx; docs-v2/.../v2/security/secure-by-default.mdx, raw-account-access.mdx, production-builds.mdx; release-notes 1-0-0.mdx, 2-0-0-rc-2.mdx |
| solana-foundation/anchor (CHANGELOG) | `c414468f` | Apache-2.0 | 1.0-1.2.2 changes (dup checks, discriminators, LazyAccount, zero-copy errors, close) in anchor-constraints.md and SOL-04/09/48 |
| solana-foundation/solana-dev-skill | `c9da2624` | MIT | references/security.md, tokens.md, programs/pinocchio.md, kora.md, testing.md, surfpool: Token-2022 edge cases, transient owner, unsafe casts, fee payers, Surfpool and Crucible; rewritten as SOL-51~64, SOL-72 and PoC-guide sections |
| sanbir/solana-auditor-skills | `e501915f` | MIT | Attack-vector ideas (stack and heap limits, close-blocking balances, account sizing, cooldown reset, interest while paused) rewritten as SOL and W3 items |
| beriktassuly/solana-audit-skill | `a7f89b27` | MIT | Taxonomy ideas (durable-nonce governance, upgrade migration, lamport payouts, Token-2022 policy matrix) rewritten as SOL-64/65/67 and proto-token2022-policy.md |
| solana-program/token-2022 | `58ac9918` | Apache-2.0 | Processor and interface source read to state CPI Guard, fee, close and memo rules (no code copied) |
| anza-xyz/pinocchio | `1d7a9caa` | Apache-2.0 | Entrypoint and allocator semantics (SOL-60) |
| solana-foundation/solana-improvement-documents | `ae7b00f3` | — | Cited for facts (SIMD-0385, 0525, 0268, 0166) |
| solanabr/auditor-skill | `8ecccb4a` | MIT (parts derive from CC-BY-SA) | Ideas only (invariant catalogue, harness by finding type, protocol worksheets); no text adapted |
| gabrielkoerich/skills | `20aa4bba` | No license | Link only |
| Auditware/radar | `3439053d` | GPL-3.0 | Only the built-in template **names** are referenced, for item mapping and tool notes (no template content copied) |
| LiteSVM/litesvm | README / `crates/litesvm/src/lib.rs` (2026-11-02 HEAD) | Apache-2.0 | API names and usage in the PoC guide |
| Ackee-Blockchain/trident | README (2026-11-02 HEAD) | MIT | Install and run commands |
| mukul975/Anthropic-Cybersecurity-Skills | `54a79883` | Apache-2.0 | Searched; no Solana program content; not used |
| affaan-m/ECC | `b38be6a7` | MIT | Searched; only a frontend wallet signature verification example (out of scope for this pack); not used |
| pashov/skills | `eacfc09b` | MIT | Searched; Solidity audit content only; not used |
| coral-xyz/sealevel-attacks | — | No license | Link only |
| crytic/building-secure-contracts | — | AGPL-3.0 | Link only |
| trailofbits/skills (Solana scanner) | — | CC-BY-SA-4.0 | Link only (not adapted, so no `.ccbysa.md` needed) |
| Neodyme / OtterSec / Sec3 / Helius blogs | Web pages | Citation | Link only |

**NOTICE (Apache-2.0 attribution)**: Parts of this pack are adapted from slowmist/solana-smart-contract-security-best-practices (https://github.com/slowmist/solana-smart-contract-security-best-practices, commit 1efbc2e9dae3bb5843a8307643674dc027871357) and the Anchor documentation (https://github.com/otter-sec/anchor, commit d5b56d8dc420bb1c5fa7775ca585d5599acfa87c). Copyright belongs to their respective authors; licensed under the Apache License 2.0. Changes: reorganized into SOL-numbered checklist items, rewrote example code, added false-positive criteria and audit perspectives. Upstream provides no NOTICE file. Full Apache-2.0 text: https://www.apache.org/licenses/LICENSE-2.0

## Required audit tools

| Tool | License / recent activity (checked 2026-11-02) | Required? | Purpose |
|---|---|---|---|
| Rust + `cargo clippy` | — | required tool | Rust-level lint (`as` truncation, `unwrap`, unused `Result`) |
| Agave CLI (`cargo build-sbf`) | Apache-2.0 | required tool | Compiles sBPF; also provides `solana program show` to check the upgrade authority |
| Anchor CLI (when `Anchor.toml` exists) | Apache-2.0; v1.2.2 released 2026-10-28 | required tool | `anchor build` / `anchor test` |
| `cargo test` (LiteSVM / Mollusk) | LiteSVM Apache-2.0, v0.18.1 2026-10-18 | required tool | Runs PoCs |
| **radar** (Auditware/radar) | GPL-3.0; last commit 2026-09-07, active | **recommended tool (static scanner, needs Docker)**; when not installed, sec-audit falls back to manual review | AST-based Anchor/Rust rule engine, ~40 Solana templates (signer/owner/has_one/type cosplay/arbitrary CPI/bump/PDA sharing/closing/sysvar/introspection/token constraints/Pyth conf, etc.), JSON/SARIF output, needs Docker |
| Trident (Ackee) | MIT; stable 0.12.0 (2025-11), 0.13.0-rc.4 (2026-05) | Optional (strongly recommended before an audit) | Stateful fuzzing to verify invariants such as conservation of funds |
| Surfpool (txtx) | Apache-2.0 | Optional | Mainnet-fork PoCs for economic findings (poc-guide section 3a) |
| Crucible (Asymmetric Research) | — | Optional | Coverage-guided sBPF fuzzing ([method-invariant-fuzz.md](refs/method-invariant-fuzz.md)) |
| sec3 X-Ray open-source edition (sec3-product/x-ray) | AGPL-3.0; last commit 2026-03-27 | Optional | LLVM-IR-level rules (overflow, type cosplay, bump, arbitrary CPI); the open-source edition has few rules, the commercial edition is paid; use as a second opinion to radar |
| `solana-verify` | Active 2026-11 | Optional | Consistency between deployed artifact and source (SOL-47) |
| ~~crytic/solana-lints~~ | Archived | Do not use | — |

```bash
# 0. Toolchain
# rustup: pinned rustup-init checked against its sha256, see sec-core tools.yaml (cargo-clippy)
brew install solana                                                   # Agave CLI (solana, solana-keygen, solana-test-validator); Linux: pinned release, see sec-core tools.yaml
cargo install cargo-build-sbf --version 4.5.0 --locked                 # cargo build-sbf / cargo test-sbf (no longer bundled with the Agave CLI)
cargo install --git https://github.com/solana-foundation/anchor --tag v1.2.2 avm --locked --force && avm install latest && avm use latest

mkdir -p security-audit/raw

# 1. Build (the workspace root Cargo.toml must have [profile.release] overflow-checks = true, see SOL-31)
anchor build            # or native: cargo build-sbf

# 2. Clippy (JSON lines format)
cargo clippy --workspace --all-targets --message-format=json > security-audit/raw/clippy.json

# 3. radar static scan (Docker must be running)
git clone https://github.com/auditware/radar.git "$HOME/.radar" && git -C "$HOME/.radar" checkout 3439053d8da6339606ec6aee604cf2e1855e43e0 && bash "$HOME/.radar/install-radar.sh"
radar -p . -o security-audit/raw/radar.json --fail-on none    # the extension determines the output format (.json/.sarif/.md)

# 4. Tests / PoC
anchor test 2>&1 | tee security-audit/raw/anchor-test.log     # or: cargo test 2>&1 | tee security-audit/raw/cargo-test.log

# Optional
cargo install trident-cli && trident init && trident fuzz run <fuzz_test>
docker run --rm -v "$PWD":/workspace ghcr.io/sec3-product/x-ray:latest /workspace > security-audit/raw/xray.txt   # text report, not JSON
```

Map radar results to SKILL.md items by template name (each item's "Source" lists the corresponding templates), then triage manually; radar does not scan test code by default. What tools cannot find: whether account **relationships** match the business logic (SOL-03 is only partially detectable), CPI signer privilege propagation (SOL-24), introspection and ed25519 offsets (SOL-28/29), Token-2022 extension semantics (SOL-36~38), oracle feed binding (SOL-41), layout upgrades (SOL-22), upgrade authority (SOL-47). These must be reviewed manually.

## Known limitations

- Anchor spans many versions: 0.29~0.32, 1.x (current stable 1.2.2), 2.0 rc (otter-sec/anchor, unaudited, large API changes: Pod accounts, `CpiHandle`, `unsafe(dup)`, Kit TS client). Items target 1.x; 0.x/2.0 differences are recorded in `refs/anchor-constraints.md` §4.
- The following facts come from memory of public Solana / SPL / Pyth documentation and were **not verified verbatim in this fetch**: exact semantics of each Token-2022 extension (TransferHookAccount `transferring` flag, MintCloseAuthority re-creation, CpiGuard behavior); field names of the Ed25519 precompile offsets struct; Pyth `get_price_no_older_than` requiring `VerificationLevel::Full` by default; Switchboard on-demand validation fields; numeric values such as CU / transaction size / realloc 10 KiB / seed length; Anchor `exit` writing back only `mut` fields; API names of `AccountInfo::assign` / `resize`. During an audit, use the documentation for the project's pinned versions.
- radar rules are syntax-pattern based and have limited coverage of macro-expanded Anchor constraints and cross-file data flow; false positives/negatives must be triaged manually. radar depends on Docker and its install script tracks the `main` branch (no pinned version). The images `ghcr.io/auditware/radar-{api,controller}:main` are published for linux/arm64 and run natively on Apple Silicon Macs; however `radar --update` forces an amd64 pull on arm machines, so update with `docker compose -f ~/.radar/docker-compose.yml pull` instead (ghcr manifest checked 2026-11-02).
- Tested radar@3439053 on Apple Silicon (Docker Desktop 29.8, arm64) on 2026-11-02: images are native arm64 (radar-api about 1.4 GB, radar-controller about 0.4 GB); the first run including image pull took about 3.5 minutes, later scans about 7 seconds each; all 4 issue classes in the sample program (missing signer, unchecked account, arbitrary CPI, unchecked arithmetic) were reported. Containers keep running after a scan; stop them with `docker compose -f ~/.radar/docker-compose.yml down`.
- **radar's built-in severity is not this plugin's P level**: in testing it rated "Missing Signer Check" as Low, while SOL-01 defaults to P0. During triage, always re-rate according to the SKILL.md items and severity.md.
- Crate names in the PoC templates (the Solana SDK has been split into multiple crates, and `Pubkey`/`Address` naming is in transition) change across versions; check against `Cargo.lock` before use.
- The docker run arguments for the sec3 X-Ray open-source edition have not been tested.
