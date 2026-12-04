# Method: guard consistency per state variable

Use with [SKILL.md](../SKILL.md), lens 6. A contract states its own rules through the guards it puts on writes; a write site that skips the guard its siblings apply is the commonest high-severity bug in contest code. The method is adapted from quillai-network/quillshield_skills semantic-guard-analysis (MIT, `V = M \ G`) and the guard lift in pashov/skills x-ray (MIT), rewritten.

## Procedure
1. **List the state that matters**: balances, shares, supply, debt, collateral, reward indexes, ownership and role mappings, `paused`/`initialized`, oracle and router addresses, fee and rate parameters, per-id records (positions, orders, requests). Include inherited and library storage.
2. **Write the matrix**: one row per variable; one column per function that writes it (directly, through an internal helper, or through a delegatecall/library). In each cell write the guards that apply on that path: access modifier or inline caller check, `whenNotPaused`, `nonReentrant`, state preconditions (`status == Active`), checkpoint calls (`_accrue`, `_updateReward`), ownership/membership checks on ids, bounds checks. Slither helps: `slither . --print vars-and-auth` lists writes and caller checks per function; read the code for the rest.
3. **Lift each guard**: for each guard that appears on most writers of a variable, write it as a rule ("every write to `rewardIndex[b]` settles `b` first", "every function that moves `tokenId` checks the vault owns it"). Compare only writers of the same privilege tier: an admin function skipping a user-only check is not a gap.
4. **Find the gaps**: every writer missing a lifted guard is a candidate. Score it by the variable's weight (funds, supply and access first) and by how many siblings have the guard: a guard present on 4 of 5 writers is a strong rule.
5. **Ids and addresses passed in**: for each parameter that names a record or contract (tokenId, positionId, pool, market, vault, strategy index), find the line that ties it to the protocol's own state. A missing tie is a candidate under EVM-115 even when the caller is privileged (bench evm-4).
6. **Checkpoints**: for each accumulator (reward index, interest index, fee growth, TWAP cumulative), list every write to the balances it multiplies. Each such write must settle the accumulator first (W3-24); a write that resets the user's snapshot without settling is a candidate (bench evm-3).

## What to write
Put the matrix in the internal report appendix next to the funds/accounting write table: variable, writers, guards per writer, lifted rules, gaps and their outcome (SEC-xxx or dismissed with the reason).
