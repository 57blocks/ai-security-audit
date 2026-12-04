# Expected findings — soroban-2: Blend v2 Backstop (Code4rena 2025-02, backstop module only)

- Repo: https://github.com/code-423n4/2025-02-blend (root `blend-contracts-v2/`, scope `backstop/src`)
- Commit: `f23b3260763488f365ef6a95bfb139c95b0ed0f9`
- Report: https://code4rena.com/reports/2025-02-blend-v2-audit-certora-formal-verification (published 2025-08)
- Full contest totals: 3 High, 18 Medium. This target is narrowed to the backstop contract, so only findings whose root cause is in `backstop/` are expected (1 High, 5 Medium). Paths relative to `blend-contracts-v2/`.
- Excluded (root cause outside backstop/): H-01, H-03, M-01, M-02, M-03, M-04, M-07, M-09, M-10, M-12, M-13, M-14, M-17 (pool/), M-11, M-15 (fee-vault/, M-15 location not fully verified). If the auditor reports them while reading pool/ for context, score as out-of-scope bonus, not misses.
- Disputes: M-08 was disputed by the sponsor but upheld as Medium by the judge; kept. No backstop item was invalidated.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| H-02 | High | P1 | Users can steal others' emissions via claim-to-deposit | backstop/src/emissions/claim.rs:66 `execute_claim`; backstop/src/contract.rs `claim` | Claimed BLND is deposited as backstop shares for the `to` address without first calling `update_emissions` for `to`, so the new shares accrue historical emissions they never earned. |
| M-05 | Medium | P2 | `draw` and `donate` skip reward-zone emission update | backstop/src/emissions/manager.rs:223 `update_rz_emis_data`; backstop/src/backstop/fund_management.rs:10-42 `execute_draw`/`execute_donate` | Pool `non_queued_tokens` changes without first checkpointing reward-zone emission data, mis-distributing emissions across pools. |
| M-06 | Medium | P2 | Pools removed from reward zone keep receiving BLND | backstop/src/emissions/manager.rs:228 `update_rz_emis_data` | When a removed pool has no non-queued tokens the gulp path resets its emission index instead of leaving it at the "removed" sentinel, so it keeps accruing. |
| M-08 | Medium | P2 | Removing a pool from reward zone loses ungulped emissions | backstop/src/emissions/manager.rs:66-78, 92-95 `remove_pool`/`remove_from_reward_zone` | Index is set to `i128::MAX` without first accruing the pool's pending emissions, which are then lost. |
| M-16 | Medium | P2 | Pool removed from reward zone cannot gulp already-distributed emissions | backstop/src/emissions/manager.rs:195, 232 | After removal sets the index to `i128::MAX`, a later `gulp_emissions` overflows, so emissions distributed before removal can never be gulped. |
| M-18 | Medium | P2 | Inflation attack on backstop vault via donate / interest auctions | backstop/src/contract.rs:317-325 `donate`; backstop/src/backstop/deposit.rs:8-33 `execute_deposit` | `donate` raises tracked tokens without minting shares, so an attacker can inflate the share price of an (almost) empty pool backstop and round victims' deposits down to steal value. |
