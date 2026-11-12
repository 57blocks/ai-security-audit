# Soroban pre-audit readiness

Use together with [../SKILL.md](../SKILL.md). Applies when we (57blocks), as the developer, prepare a project for audit; or when, as the auditor, we assess whether a client project is "auditable". Rewritten from Certora "Your Roadmap to a Soroban Security Audit", Veridise "Soroban Security Checklist: Prepare for Your Audit", the developers.stellar.org Threat Modeling How-To Guide, the stellar.org Audit Bank page, and stellar/stellar-dev-skill@313832e9 security.md / testing.md (Apache-2.0).

## 1. Materials to hand to the auditor

- [ ] Scope: repository + commit hash + list of contracts (including dependency contracts pulled in by `contractimport!`) + line count
- [ ] Architecture document: each contract's responsibilities, call relationships between contracts, data flows, trust boundaries
- [ ] Trust assumptions: who the admin / roles are, what each can do, maximum loss if compromised; external dependencies (oracles, SAC issuers, bridges)
- [ ] Invariant list (section 2)
- [ ] STRIDE threat model (section 3)
- [ ] Tests: `cargo test` all green, coverage report, fuzz / proptest targets (section 4)
- [ ] Static analysis: `cargo scout-audit --output-format json` results with a disposition for each finding
- [ ] Deployment and upgrade process: build commands, WASM hash, upgrade/migration steps, emergency pause runbook
- [ ] Time reserved for fixes: at least 1-2 weeks of fix time after the audit report, to avoid rushing to launch

## 2. Invariant checklist

Write them in natural language first, then turn them into proptest / fuzz assertions; later they can serve directly as Sunbeam / Komet specs.

**Conservation of funds**
- `sum of user accounting balances <= token.balance(contract)` (for SAC assets, clawback can break this - there must be a handling strategy)
- Depositing and immediately withdrawing everything must not profit the user: `withdraw(deposit(x)) <= x`
- `total_shares == sum of shares[user]`; `total_assets` changes only when assets flow in/out
- mint / burn can only be triggered by authorized roles; the change in `total_supply` equals mint - burn

**Authorization**
- Every state transition that reduces `balance[u]` must have `u`'s authorization (or that of a spender `u` authorized, with sufficient and unexpired allowance)
- Only the admin (as stored) can change the admin, fees, oracle, or upgrade
- After initialization the `Admin` key is never missing

**State machine**
- Claimed / executed / voted flags, once set, are never reset (and are not in temporary storage)
- While paused, every funds entry point fails except allowlisted "exit" paths
- Lending: a position can be liquidated only when `health_factor < 1`; health does not decrease after liquidation

**Availability**
- The resource consumption of every entry point under worst-case input is < the network limits (verifiable with `Env::default()` tests)
- Instance entry size is bounded and independent of the number of users

**Upgrades**
- All old data is readable after an upgrade; the new WASM still exports `upgrade`; `schema_version` increases monotonically

## 3. STRIDE threat model (using the four-question method from the Stellar docs)

Stellar's Threat Modeling How-To uses four questions:

1. **What are we working on?** - Describe the use cases in prose and draw a data flow diagram: external entities (user wallets, keepers, oracles, frontend), processes (each contract), data flows (calls, events), data stores (instance/persistent/temporary), trust boundaries.
2. **What can go wrong?** - Write **at least one entry for each** of the six STRIDE categories, numbered like `Spoof.1`, `Tamper.2`.
3. **What are we going to do about it?** - Give a disposition for each entry (code change, or process/documentation note).
4. **Did we do a good enough job?** - Re-check whether the data flow diagram is still accurate, whether dispositions are sufficient, and whether new issues have appeared; redo after major architecture changes.

Example table for Soroban contracts (a starting point; replace per project):

| ID | Category | Threat | Disposition | Related items |
|---|---|---|---|---|
| Spoof.1 | Spoofing | Caller passes someone else's address as `from` / `admin` | `require_auth` on the stored address; re-authenticate at every layer | SOR-01/02/03 |
| Spoof.2 | Spoofing | Forged token / oracle contract with the same interface | Address allowlist | SOR-37 |
| Spoof.3 | Spoofing | Smart wallet `__check_auth` verifies the wrong message / does not validate delegated signers | Validate `signature_payload`, compare against the registry | SOR-06/08 |
| Tamper.1 | Tampering | Front-running `initialize` or unauthorized WASM upgrade | `__constructor`; upgrade auth + timelock | SOR-11/12 |
| Tamper.2 | Tampering | Storage key collision overwrites admin | `#[contracttype]` key enum | SOR-25 |
| Tamper.3 | Tampering | Sandwich transactions move the price | `min_out` / `deadline` | SOR-43 |
| Repud.1 | Repudiation | Admin actions emit no events, so no accountability afterwards | Emit events for every privileged action + on-chain monitoring | SOR-46 |
| Info.1 | Information Disclosure | Storing PII or "secrets" on-chain (all storage is public) | Do not store sensitive data on-chain; commit-reveal | SOR-44 |
| DoS.1 | Denial of Service | Unbounded lists / instance bloat make functions fail permanently | Caps, pagination, fine-grained keys | SOR-19/20/34 |
| DoS.2 | Denial of Service | Frozen recipient / missing trustline blocks settlement | Pull pattern | SOR-36/40 |
| DoS.3 | Denial of Service | Critical state deleted or archived when TTL expires | Storage type choice + extension | SOR-18/22 |
| EoP.1 | Elevation of Privilege | Single-step admin transfer to a wrong address / pause without auth | Two-step transfer; auth on pause | SOR-15/17 |
| EoP.2 | Elevation of Privilege | Intermediate layer consumes the user's pre-signed authorization | Outer `require_auth` | SOR-03 |

## 4. Testing and fuzzing

**Unit tests**: success and failure paths (`try_*`) of every public function; zero, maximum, negative values, empty state; authorization assertions (`env.auths()` / `mock_auths`, see [poc-guide.md](poc-guide.md)); event assertions; TTL behavior; interaction with real dependency WASM. Commit `test_snapshots/`; diffs can reveal unexpected behavior changes.

**cargo-fuzz**: every `#[contracttype]` implements `SorobanArbitrary` under the `testutils` feature and can be used directly as fuzz input.

```bash
rustup install nightly
cargo install --locked cargo-fuzz
cargo fuzz init           # add soroban-sdk features = ["testutils"] in fuzz/Cargo.toml
cargo +nightly fuzz run fuzz_deposit
```

```rust
// fuzz/fuzz_targets/fuzz_deposit.rs
#![no_main]
use libfuzzer_sys::fuzz_target;
use soroban_sdk::{testutils::Address as _, Address, Env};
use my_contract::{Contract, ContractClient};

fuzz_target!(|input: (i128, i128)| {
    let env = Env::default();
    env.mock_all_auths();
    let admin = Address::generate(&env);
    let id = env.register(Contract, (admin,));
    let c = ContractClient::new(&env, &id);
    let u = Address::generate(&env);
    let _ = c.try_deposit(&u, &input.0);
    let _ = c.try_withdraw(&u, &input.1);
    // Invariants: user balance is never negative; contract accounting <= actual token balance
});
```

Key points:
- Use `panic_with_error!` / `Result` for expected errors; otherwise the fuzzer treats every bare `panic!` as a crash (Veridise checklist).
- `mock_all_auths` in fuzzing is for exploring state; **authorization itself** must be covered by the unit tests from section 2.
- Turn discovered issues into `proptest!` regression cases in CI. For token contracts, see brson/soroban-token-fuzzer.
- `cargo install --locked cargo-mutants && cargo mutants` checks whether the tests catch code mutations.
- Fork tests: `stellar snapshot create --address C... --output json --out snapshot.json`, `Env::from_ledger_snapshot_file("snapshot.json")`.

## 5. Static analysis and formal verification

| Tool | Purpose | Notes |
|---|---|---|
| Scout (CoinFabrik) | Static detection (unsafe-unwrap, unprotected-update-current-contract-wasm, dos-unbounded-operation and 30+ other detectors) | `cargo scout-audit --output-format json`; can feed CI / SARIF |
| OpenZeppelin Security Detectors SDK | Built-in detectors (auth_missing, unchecked_ft_transfer, TTL extension) + a framework for custom ones | Good for writing project-specific rules |
| Certora Sunbeam | Formal verification; specs written with Rust macros (`cvlr_assert!`, etc.), **verifies the compiled WASM directly** | Usually not included in the first Audit Bank audit; can be added in follow-up milestone audits |
| Komet (Runtime Verification) | Property testing + formal verification based on KWasm semantics | Write property tests in Rust; can be upgraded to proofs |

Before formal verification, turn the invariants from section 2 into executable assertions - they are the direct source of the specs.

## 6. Preparing for the SDF Audit Bank

- **Eligibility**: projects funded by the Stellar Community Fund (SCF), of type financial protocol, high-dependency data service, or high-traffic dApp; usually apply after the SCF Build testnet stage, close to mainnet launch.
- **Readiness review**: stable code, complete documentation; complete the Audit Readiness Checklist and follow security best practices; provide a STRIDE-based threat model (section 3).
- **Process**: readiness review -> matched with an audit firm within about two weeks (OtterSec, Veridise, Runtime Verification, CoinFabrik, Certora, Zellic, Code4rena, etc.) -> scheduled 3-6 weeks after matching -> audit lasts 2-8 weeks.
- **Fees**: 5% prepaid for the first audit, the rest covered by SDF; the 5% is refundable if all Critical/High/Medium findings are fixed within 20 business days after the initial report. The second and third interim audits are 20% and 50% self-paid respectively; reaching TVL milestones (e.g. $10M, $100M) earns free follow-up audits, which may include formal verification or contest audits.
- Numbers and rules change; check https://stellar.org/grants-and-funding/soroban-audit-bank before applying.

**Pre-submission self-check (tools and process)**
- [ ] `cargo test` all green, `stellar contract build` artifact < 128KB, release profile includes `overflow-checks = true`
- [ ] `cargo scout-audit` has no undisposed Critical / Medium findings
- [ ] Checklist SOR-01~88 (index in SKILL.md, items in refs/items-*.md) self-reviewed item by item with conclusions recorded, plus the protocol page for the project type
- [ ] Authorization tests do not rely solely on `mock_all_auths` as proof
- [ ] Threat model, invariants, and trust assumption documents complete
- [ ] Deployed WASM reproducible from source (SEP-55 metadata / build attestation)

## 7. After launch

- Bug bounty: Immunefi hosts Stellar core and OpenZeppelin on Stellar programs; use them as a reference for setting up the project's own bounty.
- Monitoring: OpenZeppelin Monitor (self-hosted, supports Stellar) to watch admin events, large flows, upgrades; RPC events are usually retained for only about 7 days, so long-term auditing needs a self-built indexer.
- TTL monitoring and extension jobs for critical entries; emergency pause runbook drills.
