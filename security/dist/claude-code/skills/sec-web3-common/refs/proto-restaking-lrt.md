# Protocol type: Restaking / Liquid restaking tokens (LRT)

> Back to [SKILL.md](../SKILL.md). Written by 57blocks from the gap analysis in `docs/sec-web3-evm-coverage.md` (OWASP SCSVS and Cyfrin audit-checklist used as checklists, link only); incidents are from public reporting.

## Key invariants
- `LRT supply × rate ≤ Σ restaked underlying + rewards − slashing (pending included)`; the rate counts queued withdrawals and assets delegated to operators.
- A slashing event, or a pending slash, is reflected in the rate before anyone can exit at the old rate (W3-70).
- Each deposited asset (ETH, each LST) is priced by its own validated rate or oracle; no 1:1 LST assumption (W3-15).
- Deposits pass the protocol's own withdrawal credentials to the beacon deposit contract; no validator can redirect a deposit.
- Operator and AVS changes (delegate, undelegate, strategy caps) never strand user funds.

## Main attack patterns
1. **Beacon deposit front-running**: a node operator front-runs the protocol's `DepositContract.deposit` for the same pubkey with its own withdrawal credentials, so the protocol's 32 ETH ends up controlled by the operator.
2. **Rate manipulation by donation**: the rate reads the native balance of the deposit pool or EigenPod directly, so a donation or a forced transfer moves it (W3-23).
3. **Queue rate mismatch**: shares burned at request but the rate read at claim, or the other way round, so users exit before a slash or loss is booked (W3-70, W3-71).
4. **Delegation changes strand funds**: undelegation by an operator, a full strategy cap or a paused AVS makes deposits or withdrawals revert.
5. **Rewards and points not checkpointed on LRT transfers** (W3-24).
6. **Thin secondary liquidity**: lending markets price the LRT at its market price, which depegs during exits (W3-15).

## Real incidents (examples)
- **Renzo ezETH depeg (2024)**: ezETH traded far below its backing when withdrawals were not yet enabled; lending positions that priced it at market were liquidated.

## Audit first
1. Where the rate comes from and whether it includes queued, delegated and slashed amounts. 2. How deposits bind withdrawal credentials. 3. The withdrawal queue and which rate it uses. 4. What happens on undelegation, strategy cap and AVS pause. 5. Reward and points checkpoints on transfer.
