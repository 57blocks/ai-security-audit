# Method: invariant fuzzing for Soroban contracts

Use with [SKILL.md](../SKILL.md) and the threat-model invariants from sec-audit Step 1. Stateful fuzzing explores call sequences nobody listed; it is the cheapest way to find bugs no item names. The SHOULD-HOLD / EXPLORATORY split matches sec-web3-evm's method page. Tooling follows the Stellar testing guides (fuzzing, property tests) and soroban-sdk `testutils::arbitrary`.

## When to run
- In a full audit, for each value-moving contract in scope, after the perspectives return and before Step 4, when `cargo test` works with the project's toolchain. Budget: at most 30 minutes of fuzzing in total.
- Skip and say so under "Limitations" when the project does not build, or when the contract needs external state that cannot be registered in the test `Env` (then consider [method-snapshot-fork.md](method-snapshot-fork.md)).

## Procedure
1. **Pick the properties** from the threat model and tag each **SHOULD-HOLD** (an accounting identity, a documented rule: `Σ balances == total_supply`, contract token balance ≥ Σ claims, a user's round trip never profits, health never improves by borrowing) or **EXPLORATORY** (expected but not documented). A SHOULD-HOLD violation is a candidate; an EXPLORATORY violation is a lead.
2. **Harness**: one `Env::default()`, the contracts registered as in the project's tests (real SAC via `register_stellar_asset_contract_v2` for tokens), 3–5 actors from `Address::generate`, and `env.mock_all_auths()` (the fuzz run tests accounting, not auth; auth is lens 6). Model each operation as an enum variant with bounded primitive arguments: an actor index into the actor list and plain `u32`/`i64`/`i128` amounts, with `#[derive(Arbitrary)]` from `soroban_sdk::testutils::arbitrary::arbitrary`. SDK types (`Address`, `Vec`, `Map`, `Bytes`) implement `SorobanArbitrary`, not `Arbitrary`, so a struct holding them does not derive; when an operation needs one, generate `<T as SorobanArbitrary>::Prototype` and convert it with `into_val(&env)`. and between operations advance the ledger (`set_sequence_number`, `set_timestamp`, sometimes keeping the same timestamp, SOR-73). Call through `try_*` and treat `Err(Ok(contract_error))` as an allowed rejection; `Err(Err(_))` (a panic or host error) on an input the contract should accept is itself a lead (SOR-31, SOR-36).
3. **Run** the cheapest option that works:
   - `proptest` inside `cargo test` (stable Rust, no extra setup): a `proptest!` over `Vec<Op>` with 64–256 cases.
   - `cargo +nightly fuzz run <target>` (cargo-fuzz; the contract crate needs `crate-type = ["lib", "cdylib"]`; on macOS add `--sanitizer=thread`), or `cargo afl` on stable, for longer runs on the properties that matter.
4. **Shrink and reproduce**: turn each violation's minimal sequence into a `test_repro_*` unit test with the same ledger moves. The repro is the PoC.

## What to write
The internal report appendix "Invariants and fuzzing": each property, its tag, the operations, cases or run time, the result (held / violated → C id) and tool versions. The client report lists the SHOULD-HOLD properties that held, with run counts, never "proven".
