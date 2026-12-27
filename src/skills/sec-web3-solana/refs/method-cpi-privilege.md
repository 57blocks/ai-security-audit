# Method: CPI and privilege flow

Use with [SKILL.md](../SKILL.md), lens 7. A CPI hands the callee the signer and writable flags set in the inner instruction's account metas (capped at the caller's own privileges; builders and `CpiContext` usually copy them from the accounts passed), plus any PDA signature the program adds, and the callee can be code the attacker chose. This lens follows privileges and value across every CPI and back.

## Procedure
1. **List every CPI**: `invoke`, `invoke_signed`, `CpiContext::new` / `new_with_signer`, Pinocchio `invoke*`, helper wrappers, and token, system, ATA, stake and memo program calls. Include calls made from hooks and callbacks.
2. **One row per CPI**: target program and where its ID comes from (constant, `Program<T>`, an account the caller passed, a stored config, a hook resolved from mint extensions; SOL-23); accounts passed with their signer and writable flags; PDA signer seeds and bump, compared with the derivation seeds (SOL-50); whether the callee can be upgraded or chosen by a user (SOL-37, SOL-24).
3. **Privilege escalation**: can a user signer or a PDA signature reach a callee the user chose? Can the program be its own callee in an arbitrary-invoke path? Are writable or signer flags passed that the callee does not need (SOL-24)? Can the callee reach a `close`, `set_authority` or `approve` on an account the program controls?
4. **After the CPI**: are accounts the callee could change reloaded before use (SOL-25)? Are owner, lamports, key balances and data length re-checked (SOL-26)? Is the CPI result or return data from the expected program (SOL-27)?
5. **Value flow**: for each transfer CPI, is the value moved measured as a before/after delta rather than the full balance (W3-100), and can a callback or hook move the same tokens into a bucket credited to the payer (SOL-75)? Requested vs received amounts and transfer fees (SOL-36) are perspective 2's value-accounting rows.
6. **Failure modes**: what happens when the callee fails, runs out of compute, hits the CPI depth limit (4 nested CPIs on mainnet as of 2026-11) or the stack or heap limit (SOL-45, SOL-62)? Can an attacker make a CPI used by liquidation, withdrawal or settlement fail at will (pre-created accounts, frozen accounts, memo-required destinations; SOL-15, SOL-52, SOL-53)?

## What to write
The CPI table (location, target and its source, accounts with flags, PDA signer, callee control, post-CPI checks, value measurement, failure mode, verdict) goes into the funds/accounting write table appendix. Every candidate row ends as a finding or a dismissal with the line that enforces the check.
