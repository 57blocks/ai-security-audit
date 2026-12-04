# Method: bounded proofs with the Move Prover and Sui Prover

Use with [SKILL.md](../SKILL.md). A prover checks one function against a spec for every input; use it to settle a specific claim behind a P0/P1 candidate or its dismissal, not to explore. Prover output is a lead to verify: a counterexample becomes a unit-test PoC, and a "verified" result is only as good as the spec and its `requires`.

## When to use
- An arithmetic claim (rounding direction, overflow or shift bounds, a fixed-point formula: MOV-27, MOV-28, MOV-53, MOV-54) or a conservation claim (a function never lets pool balance fall below what the shares are worth; supply changes only by `amount`) that decides a P0/P1, and that [method-invariant-test.md](method-invariant-test.md) did not break.
- Skip it for unbounded loops over storage, cryptography, cross-package calls you cannot spec, or when the tool is missing; say so in the finding's `poc` and under "Limitations".
- Budget: about 20 minutes per claim (writing plus solving). A timeout is "not settled", not a pass.

## Aptos: `aptos move prove`
1. Dependencies: Boogie and Z3 (cvc5 optional). `aptos update prover-dependencies` installs them and sets `BOOGIE_EXE` / `Z3_EXE`; if that fails or there is no network, degrade (below).
2. Minimal spec next to the function, for example a conservation claim on withdraw:
   `spec withdraw { pragma aborts_if_is_partial; ensures global<Pool>(@pkg).reserve == old(global<Pool>(@pkg).reserve) - result; }`. For an arithmetic claim spec the helper: `spec mul_div_down { ensures result * c <= a * b; }` (spec arithmetic is unbounded, so overflow does not hide the claim). Add `aborts_if` only when the abort conditions themselves are the claim.
3. Run only the target: `aptos move prove --package-dir <pkg> --only <module>::<fn> --vc-timeout 60` (add `--named-addresses` as the tests do; `--check-inconsistency` once, to catch a spec that is vacuously true; `--loop-unroll <n>` when a loop has no invariant, which bounds the proof and must be written next to the result).

## Sui: Sui Prover (asymptotic-code/sui-prover)
1. Not installed in the default toolchain. Install: `brew install asymptotic-code/sui-prover/sui-prover`; it also needs Boogie and Z3. Specs live in a sibling package (`<project>/specs`) that depends on the implementation package by local path; the prover uses implicit framework dependencies, so the spec package's `Move.toml` has no direct `Sui` / `MoveStdlib` dependency.
2. Minimal spec: `#[mode(spec), ext(spec(prove, target = pkg::pool::withdraw))] fun withdraw_spec(...)`, importing `prover::prover::{requires, ensures, asserts, clone}`: `requires(...)` for preconditions, `let old = clone!(pool);`, call the target, then `ensures(...)` over `.to_int()` values (unbounded integers, e.g. `new_shares.mul(old_bal).lte(old_shares.mul(new_bal))`). Older code uses `#[spec(prove)]`, now deprecated.
3. Run: `sui-prover --path <specs-pkg> --functions withdraw_spec --timeout 60` (`--verbose` for the counterexample trace).

## Degrade path
Prover or its dependencies missing: record `skipped (tool missing)`, state the claim as an EXPLORATORY or SHOULD-HOLD property in [method-invariant-test.md](method-invariant-test.md) with boundary inputs (0, 1, 2^k, type max, mask edges), and cap the claim's confidence at `likely`.

## What to write
In the "Invariants and fuzzing" appendix and the finding's `poc`: the claim, the spec text, its `requires`, the tool and version, flags and timeout, loop bound, result (verified / counterexample / timeout / skipped). A counterexample's values become a `test_repro_*` unit test. The client report never says "proven" for a spec with `aborts_if_is_partial` or a loop bound without saying so.

Sources: aptos.dev Move Prover pages (https://aptos.dev/build/smart-contracts/prover, https://aptos.dev/build/cli/setup-cli/install-move-prover), Move Book spec language (https://aptos-labs.github.io/move-book/spec-lang.html), `aptos move prove --help` (aptos 9.5.1); asymptotic-code/sui-prover@949d144 README and `.claude/skills/sui-prover` reference; rewritten.
