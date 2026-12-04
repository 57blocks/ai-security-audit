# Method: bounded proofs with Halmos

Use with [SKILL.md](../SKILL.md). Halmos runs Foundry tests symbolically: a `check_*` test either holds for every input within the bounds or returns a counterexample. Use it to settle a specific claim, not to explore.

## When to use
- A rounding, overflow, unit or comparison claim on a formula (W3-17–21, EVM-28/29/84, EVM-112) that a fuzz test did not break but that decides a P0/P1 candidate or its dismissal.
- An equivalence claim: an assembly or optimized function against its Solidity reference (EVM-82–86).
- Skip it when the function makes external calls Halmos cannot model, loops over unbounded storage, or uses cryptography; say so in the finding's `poc`.

## Procedure
1. Write `function check_<property>(uint256 a, uint256 b) public` in `test/poc/`, with `vm.assume` for the preconditions and an `assert` for the property (for a counterexample hunt: assert the bug does not happen).
2. Run `halmos --function check_<property> --loop 4 --solver-timeout-assertion 60000`.
3. A counterexample is concrete input: turn it into a normal `test_` PoC with those values. "Pass" means no counterexample within the loop bound and timeout; write the bounds next to the result. A timeout is "not settled", not a pass.

Record each check, its bounds and its result in the "Invariants and fuzzing" appendix and in the finding's `poc`.
