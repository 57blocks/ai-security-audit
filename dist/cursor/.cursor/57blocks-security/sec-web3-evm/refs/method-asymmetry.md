# Method: paired operations and asymmetry

Use with [SKILL.md](../SKILL.md), lens 6, and the sibling-function diff table in sec-audit Step 3. Paired operations should mirror each other; where they do not, one side is usually wrong.

## Pairs to compare
| Pair | Compare |
|---|---|
| deposit ↔ withdraw, mint ↔ redeem, stake ↔ unstake, lock ↔ unlock | storage writes (each written variable on one side is written on the other), checkpoints, rounding direction, fee basis, events |
| borrow ↔ repay, open ↔ close, increase ↔ decrease | interest accrual first, health check on the final state, debt and collateral totals |
| preview*/max*/convertTo*/quote ↔ the executing function | limits, pending amounts, fees, rounding, the external calls actually made (EVM-47) |
| single ↔ batch, direct ↔ via router/permit/signature, user ↔ admin variant, normal ↔ emergency path | the same guards, the same accounting, the same caps |
| request ↔ claim (queues), commit ↔ reveal, propose ↔ execute | which rate or price each side uses, who can call, what happens if the state changed between them (W3-70, W3-80) |
| cross-chain send ↔ receive | decimals and dust, fees, who is credited, what happens when receive fails (EVM-77, EVM-78) |
| mint path ↔ burn path of each token or share | supply bookkeeping, hooks, votes checkpoints (EVM-105) |
| stake ↔ full withdraw, normal ↔ early/emergency execute, own wrapper ↔ inherited public function, add ↔ remove, create ↔ consume of sentinels | registrations unwound, executed flags shared, wrapper bookkeeping not bypassed, predicates false after removal (W3-120) |

## Procedure
1. For each pair, write both functions' storage writes as deltas (`Δ totalAssets = +assets`, `Δ shares[user] = +s`).
2. For each delta on one side, find its mirror on the other. A missing or differently-rounded mirror is a candidate.
3. Run one round trip for each pair (in a Foundry test or by hand with concrete numbers): A then B must leave the user no better off and the protocol no worse off (W3-18). Repeat the round trip N times with dust amounts.
4. "Bad symmetry": a check that makes sense on one side copied to the other where it blocks users (a cap on withdraw, a pause on repay, W3-49).

Record each pair, the deltas, the verdict and the outcome in the sibling-function diff table.
