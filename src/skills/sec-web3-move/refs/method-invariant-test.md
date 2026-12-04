# Method: property and multi-sender tests in Move unit tests

Use with [SKILL.md](../SKILL.md) and the threat-model invariants from sec-audit Step 1. Move has no stateful fuzzer in the default toolchain, but randomized unit tests and scripted multi-sender sequences find the call orders and boundary inputs nobody listed. The SHOULD-HOLD / EXPLORATORY split matches sec-web3-evm's method page. Test output is a lead to verify, never a finding by itself.

## When to run
- In a full audit, for each value-moving module in scope, after the perspectives return and before Step 4, when `sui move test` / `aptos move test` passes on the project's own tests. Budget: at most 30 minutes in total.
- Skip and say so under "Limitations" when the package does not build or its tests need state the test framework cannot create.

## Procedure
1. **Pick the properties** and tag each **SHOULD-HOLD** (an accounting identity or documented rule: pool balance ≥ Σ claims, supply changes only by minted/burned amounts, a round trip never profits, rounding favours the pool: MOV-27, MOV-54) or **EXPLORATORY** (expected, not documented). A SHOULD-HOLD violation is a candidate; an EXPLORATORY violation is a lead.
2. **Sui, random inputs**: `#[random_test] fun prop_x(amount: u64, who: address, flag: bool, ops: vector<u8>)` gets generated primitive, `address` and vector arguments. Bound them inside the test (`amount % MAX + 1`). Run `sui move test prop_ --rand-num-iters 500`; a failure prints its seed, and `sui move test prop_x --seed <seed>` replays it (`--seed` and `--rand-num-iters` cannot be combined).
3. **Sui, multi-sender sequences**: `test_scenario::begin(admin)`, then `next_tx(&mut s, user)` per step; `take_shared<T>` / `return_shared`, `take_from_sender` / `return_to_sender`, `take_from_address`; `coin::mint_for_testing`, `clock::create_for_testing` + `increment_for_testing`; `next_epoch` for epoch logic. Drive a `vector<u8>` from `#[random_test]` as the op sequence (op = byte % N, actor = byte % 3) to mix deposit/withdraw/claim/liquidate across 3 senders, asserting the property after each step. Include the PTB orders from lens 6: repeated calls in one transaction (MOV-58), hot-potato receipts repaid with another pool's coin (MOV-29).
4. **Aptos**: no randomized-test attribute. Write a `#[test]` that loops over inputs from a deterministic PRNG in `u128` (`x = (x * 6364136223846793005 + 1442695040888963407) % (1 << 64)`) seeded by a constant, plus explicit boundary values (0, 1, type max, 2^k). Use signers from `#[test(admin = @0xA, alice = @0xB)]`, `timestamp::set_time_has_started_for_testing(&aptos_framework)` then `timestamp::update_global_time_for_test(micros)`; create accounts and stores with the helpers the project's own tests use (test-only helper names vary across framework versions; grep the pinned framework). Loops hit the default instruction bound: run `aptos move test --filter prop_ -i 10000000`.
5. **Reproduce**: turn each violation into a `test_repro_*` test with the concrete values and sender order (from the seed's replay or the PRNG iteration index). The repro is the PoC ([poc-guide.md](poc-guide.md)).

## What to write
The internal report appendix "Invariants and fuzzing": each property, its tag, operations and senders, iterations or seed, the result (held / violated → C id) and tool versions. The client report lists the SHOULD-HOLD properties that held, with iteration counts, never "proven"; claims that need a proof go to [method-prover.md](method-prover.md).

Sources: `sui move test --help` and a local `#[random_test]` run (sui 1.79.0), `sui::test_scenario`, `sui::clock`, `sui::coin` in MystenLabs/sui@46f1856 (sui-framework); `aptos move test --help` (aptos 9.5.1), `aptos_framework::timestamp` in aptos-labs/aptos-core@a314375; rewritten.
