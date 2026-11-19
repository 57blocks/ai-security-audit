# Protocol type: Governance / DAO / Timelock

> Back to [SKILL.md](../SKILL.md). Threat profile rewritten from pashov/skills@eacfc09b x-ray/references/threats.md (MIT, Governance section); incidents are from public reporting.

## Key invariants
- Voting power is snapshotted at proposal creation (`getPastVotes(account, snapshotBlock)`), not `balanceOf` at vote time.
- Quorum and thresholds are high enough to prevent capture by a minority; there is enough delay between a proposal passing and execution for users to exit.
- Except for emergency pause, no single role can bypass governance.
- The calldata executed by a proposal matches its description, and the execution target runs the same code at execution time as at vote time.
- The same voting power cannot be used twice on the same proposal (vote, transfer, vote again).

## Main attack patterns
1. **Flash-loan governance**: votes counted on current balance; borrow → vote/execute → repay.
2. **Same tokens voting from multiple addresses**: no snapshot; vote, transfer to the next address, vote again.
3. **Disguised malicious proposals**: calldata hides dangerous operations; the target contract can replace its code after the vote via CREATE2 + selfdestruct (EVM-48).
4. **Governance capture**: with low float and low turnout, a majority can be bought/borrowed cheaply.
5. **Timelock delay of 0 or bypassable by admins**; `TimelockController` proposer/executor/admin configured too broadly.
6. **Initialization/upgrade flaws in the governance contract itself** (W3-07, W3-10).
7. **Guardian power abuse**: emergency powers usable for non-emergency actions.
8. **Sybil and multi-ballot voting on fund allocation**: "one vote per address" is the only guard, so open rounds are stuffed with fresh addresses and a whitelisted voter submits several ballots for the same pair; cap weight per voter across the round (W3-77; GrantPicks Veridise V-GRP-VUL-002, https://veridise.com/wp-content/uploads/2025/06/VAR-Potlock-250113-GrantPicks-V3.pdf).
9. **Sentinel values accepted as votes**: an all-zero root, default key or zero address accepted as a ballot or recipient occupies a tally slot or a denominator; reject them before they enter tallies (Jito Tip Router Offside Labs 4.7, https://github.com/jito-foundation/jito-tip-router/blob/master/security_audits/offside.pdf).

## Real incidents (examples)
- **Beanstalk (2022)**: flash-loaned governance tokens; `emergencyCommit` executed a malicious proposal on the spot and moved about $180M in assets.
- **Build Finance DAO (2022)**: with low participation a single party gained a majority and took over minting rights.
- **Tornado Cash governance (2023)**: the proposal's target contract was selfdestructed after the vote and malicious code redeployed at the same address, granting large voting power.
- **Audius (2022)**: a storage layout collision in the governance proxy allowed initialization to run again; the attacker reset governance parameters.
- **Compound Proposal 62 (2021)**: an approved upgrade contained a bug in reward distribution logic that over-issued COMP, and fixing it required waiting for a new governance cycle.

## Audit first
1. Source of voting power: snapshot or current balance. 2. Quorum, threshold, and token distribution. 3. Timelock delay, role configuration, whether it can be bypassed. 4. List of all parameters and actions governance controls. 5. Boundaries of emergency powers.
