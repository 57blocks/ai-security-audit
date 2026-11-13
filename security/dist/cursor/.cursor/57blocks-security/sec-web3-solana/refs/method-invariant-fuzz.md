# Method: invariant fuzzing for Solana programs

Use with [SKILL.md](../SKILL.md) and the threat-model invariants from sec-audit Step 1. Stateful fuzzing finds call sequences nobody listed. The SHOULD-HOLD / EXPLORATORY split matches the EVM and Soroban method pages. Trident and Crucible are optional; when neither is installed, use proptest with LiteSVM, or record `skipped` under "Limitations".

## When to run
- In a full audit, for each value-moving program in scope, after the perspectives return and before Step 4, when the program builds (`anchor build` / `cargo build-sbf`). Budget: at most 30 minutes in total.
- Skip a property whose outcome is decided by an untrusted CPI target; fuzz the program with the callee replaced by a worst-case stub instead.

## Procedure
1. **Pick properties** from the threat model and tag each SHOULD-HOLD (vault token balance ≥ Σ user claims; share price never falls except through a documented loss; a round trip never profits; each one-way conversion (assets→shares, SOL→LST, price→amount) equals the exact rational result rounded in the protocol's favour, checked against a `u128`/big-rational reference for every direction separately, because a round-trip check can pass while one direction rounds the wrong way (W3-18); total supply equals the sum of balances the program tracks; an LST exchange rate never falls outside slashing) or EXPLORATORY. A SHOULD-HOLD violation is a candidate; an EXPLORATORY one is a lead.
2. **Harness**: LiteSVM with the built `.so`, real SPL Token / Token-2022 programs, 3–5 funded actors, and the instructions built directly (not through the TS client's account resolution). Model each operation as an enum with an actor index and bounded amounts; between operations advance the clock and slot (`set_sysvar::<Clock>`, `warp_to_slot`).
3. **Donation pass**: before and between operations, send 1 unit of each token to every program-owned token account and a few lamports to every PDA, then run the full instruction set. Exact-balance checks, close paths and share math that break under donations are candidates (SOL-20, SOL-52, SOL-64, W3-22).
4. **Run** the cheapest option that works: `proptest` over `Vec<Op>` with 64–256 cases inside `cargo test`; Trident for longer stateful runs; Crucible for coverage-guided sBPF fuzzing when installed.
5. **Shrink and reproduce**: turn each violation's minimal sequence into a `test_repro_*` LiteSVM test. That test is the PoC.

## What to write
The internal report appendix "Invariants and fuzzing": each property, its tag, the operations, cases or run time, the result (held / violated → candidate id) and tool versions. The client report lists the SHOULD-HOLD properties that held, with run counts, never "proven".
