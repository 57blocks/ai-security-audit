# Method: invariant fuzzing with Foundry

Use with [SKILL.md](../SKILL.md) and the threat-model invariants from sec-audit Step 1. Invariant tests explore call sequences nobody thought of; they are the cheapest way to find bugs no checklist item names. The SHOULD-HOLD / EXPLORATORY split is adapted from pashov/skills fizz (MIT), rewritten.

## When to run
- In a full audit, for each value-moving contract in scope, after the perspectives return and before Step 4, when `forge build` works. Budget: at most 30 minutes of fuzzing in total.
- Skip and say so under "Limitations" when the project does not build, or when the contracts need external state that cannot be mocked (then consider [method-fork.md](method-fork.md)).

## Procedure
1. **Pick the properties** from the threat model invariants and tag each:
   - **SHOULD-HOLD**: follows from the docs, an ERC MUST clause or an exact accounting identity (`Σ balances == totalSupply`, `totalAssets ≥ Σ claims`, "a user's round trip never profits"). A violation is a candidate finding.
   - **EXPLORATORY**: a property you expect but cannot cite. A violation is a lead to trace by hand, not a finding.
2. **Write a handler** contract that wraps each external function with bounded inputs (`bound`), a small set of actors (`vm.prank` over 3–5 addresses), and ghost variables that track what the property needs (deposited, withdrawn, minted). Use `targetContract(address(handler))` and `targetSelector` so the fuzzer calls only the handler.
3. **Write the invariants** as `invariant_*` functions asserting the properties against the ghost variables and contract state.
4. **Run**: `forge test --mt invariant_ --fuzz-runs 256` with `[invariant] runs = 256, depth = 100, fail_on_revert = false` in a profile (more runs for the properties that matter). Forge is the default. Medusa or Echidna can add coverage only after the suite is adapted to them (a harness whose constructor does the setup, the properties as Medusa/Echidna property or assertion functions, and a `medusa.json` that targets the harness); report their results as separate runs, not as the Forge suite.
5. **Shrink and reproduce**: for each violation, turn the shrunk call sequence into a `test_repro_*` unit test under `test/poc/`, replaying `vm.warp`/`vm.roll` as in the trace. The repro is the PoC for the finding.

## What to write
- The internal report appendix "Invariants and fuzzing": each property, its tag, the handler functions, runs and depth, the result (held / violated → C id), and the tool versions.
- The client report lists the SHOULD-HOLD properties that held, with run counts, so the client can keep them in CI. It never says a property "is proven": fuzzing only failed to find a counterexample.
