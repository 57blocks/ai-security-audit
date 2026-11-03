# Expected findings — aptos-2: Cabal liquid staking on Initia (Code4rena 2025-04)

- Repo: https://github.com/code-423n4/2025-04-cabal
- Commit: `5b5f92ab4f95e5f9f405bbfa252860472d164705` (contest start; cited by most finding links)
- Report: https://code4rena.com/reports/2025-04-cabal-liquid-staking-token (published 2025-05-28)
- Totals: 1 High, 7 Medium (judged/valid). QA/Low items not itemised (H+M > 3). Line numbers located by me at the audited commit; paths relative to repo root.
- Chain caveat: Initia MoveVM (Aptos-dialect Move), not Aptos.
- Excluded: invalid/withdrawn submissions and the contest's publicly-known issues (see targets/aptos-2.yaml notes). Root causes paraphrased from the report's finding text.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| H-01 | High | P1 | LP unstake burns shares but pending amount stays in staked total | sources/cabal.move:1043 `process_lp_unstake` (also :938 `process_lp_stake`, :603 `batch_undelegate_pending_lps`) | `process_lp_unstake` computes the unbonding amount from the full staked LP total without subtracting already-burned `unstaked_pending_amounts`, so the share/token ratio is wrong for subsequent unstakes. |
| M-01 | Medium | P2 | Concurrent INIT deposits fail with EREENTER | sources/cabal.move:632 `deposit_init_for_xinit`; vip-contract/sources/lock_staking.move:1222 `reentry_check` | Each deposit delegates individually via `pool_router::add_stake` -> `lock_staking::delegate`, but `reentry_check` allows only one delegation per staking account per block, so a second deposit in the block reverts. |
| M-02 | Medium | P2 | Unstake amount fixed at request time, ignores slashing | sources/cabal.move:1043 `process_lp_unstake`, :988 `process_xinit_unstake`, :711 `claim_unbonded_assets` | The claimable amount is stored when unstake is requested and paid later without re-deriving it from the real pool value, so slashing in between is not reflected. |
| M-03 | Medium | P2 | Same-block unstake desynchronises supply snapshot | sources/cabal_token.move:219 `burn`, :294 `check_snapshot`, :315 `get_snapshot_balance_internal`; sources/voting_reward.move:131 `snapshot` | `burn` doesn't update the current-block supply snapshot and `check_snapshot` skips recording the pre-burn balance, so snapshot reads use post-burn values and rewards are under-allocated. |
| M-04 | Medium | P2 | LP unlock underflows when the last pool lacks funds | sources/pool_router.move:187 `unlock`; sources/cabal.move:603 `batch_undelegate_pending_lps` | `unlock` assigns all remaining undelegation to the last pool in the list, underflowing when that pool holds less than the remainder and locking unstakes. |
| M-05 | Medium | P2 | Last holder cannot exit (zero supply) | sources/cabal.move:688 `initiate_unstake` -> :988 `process_xinit_unstake` / :1043 `process_lp_unstake` | `initiate_unstake` burns the whole LST supply before processing, so the later share computation divides by zero supply (`bigdecimal::from_ratio_u128`) and reverts. |
| M-06 | Medium | P2 | LP redelegation uses internal tracker amount | sources/pool_router.move:327 `redelegate_lp` (via `change_validator`) | The redelegate message uses `pool.amount`, an internal counter that drifts from the real delegation due to rewards/slashing, causing failures or orphaned stake. |
| M-07 | Medium | P2 | Slashing not reflected in xINIT accounting (over-minting sxINIT) | sources/cabal.move:796 `compound_xinit_pool_rewards` | Claimed rewards are added to `staked_amounts` without reading the actual staked INIT, so the internal total can exceed real backing and sxINIT is over-minted. |
