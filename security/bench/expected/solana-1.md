# Expected findings — solana-1: Pump Science (Code4rena 2025-01)

- Repo: https://github.com/code-423n4/2025-01-pump-science
- Commit: `768ef58478724bf6b464c9f0952e3e5a3b2a2613` (contest start; cited by H-01/H-02/M-01 links)
- Report: https://code4rena.com/reports/2025-01-pump-science (published 2025-02)
- Totals: 2 High, 3 Medium (all confirmed/acknowledged by sponsor). The report contains no further H/M; Low/QA items are not itemised here (H+M > 3). Paths relative to `programs/pump-science/src/`.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| H-01 | High | P1 | `lock_pool` can be permanently DoSed | instructions/migration/lock_pool.rs:149 (`create_lock_escrow` CPI) | The Meteora lock-escrow PDA can be created by anyone beforehand (no owner signature needed), so the program's own creation CPI fails and migration is blocked. |
| H-02 | High | P1 | `migration_token_allocation` never updated by `set_params` | state/global.rs:119-132 `Global::update_settings` (field at :66) | `update_settings` omits copying `migration_token_allocation` from `GlobalSettingsInput`, so the admin cannot change it and migrations use a stale value. |
| M-01 | Medium | P2 | Last buy charges wrong fee | state/bonding_curve/curve.rs:~103 `apply_buy` (last-buy branch); instructions/curve/swap.rs | Fee is computed on the user's `exact_in_amount` before the last-buy path recomputes the actual SOL needed, so the fee doesn't match the real amount. |
| M-02 | Medium | P2 | Invariant check compares lamports incl. rent with reserves excl. rent | state/bonding_curve/curve.rs:~306 (invariant) | Account `lamports()` includes rent-exempt balance while `real_sol_reserves` doesn't, so the SOL invariant can pass when reserves are actually short. |
| M-03 | Medium | P2 | Abrupt fee drop from 8.76% to 1% at slot 250 | state/bonding_curve/curve.rs:31-41 `calculate_fee` | Phase-2 linear-decay coefficients are wrong, producing ~8.76% at the end of phase 2 instead of ~1%, then jumping to 1%. |
