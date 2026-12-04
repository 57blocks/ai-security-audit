# Expected findings — sui-3: DeepBook Margin (Zellic, 2025-10/11) — HOLDOUT

- Repo: https://github.com/MystenLabs/deepbookv3 (root `packages/deepbook_margin`, scope `sources/`)
- Commit: `82286e0580e37deb86ae53464aa391bc6b035dae` (end of audited diff `22c784b...82286e0`; fixes in PRs #608, #628, #629, #632, #633, #655, #659)
- Report: Zellic "Deepbook Margin Smart Contract Security Assessment" (2025-10-15..11-12)
- Totals: 1 Critical, 1 High, 4 Medium, 2 Low, 1 Informational. Key = all C/H/M (6). Lows/Info not keyed. Line numbers located by me at this commit; paths relative to `sources/`.
- Excluded: none (all C/H/M root causes are in deepbook_margin).

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| 3.1 | Critical | P0 | Borrow share is incorrectly tracked | margin_manager.move:244 `borrow_base` (:263), :287 `borrow_quote` (:306) | After `margin_pool.borrow`, the manager's `borrowed_{base,quote}_shares` is set to the pool-wide `total_shares` return value instead of adding this manager's own new shares, breaking per-manager debt accounting. |
| 3.2 | High | P1 | Bad debt with partial liquidation | margin_manager.move:374 `liquidate` (repay_shares :440-447) | No minimum repay amount: a tiny `repay_amount` makes `math::div(repay_amount, debt)` truncate to 0 shares while the liquidator still receives `repay_amount * (1 + rewards)` of collateral, draining the manager without reducing debt (bad debt). |
| 3.3 | Medium | P2 | Referral loses accumulated fees until first manual claim | margin_pool/referral_fees.move:120 `increase_shares`, :146 `calculate_and_claim`; margin_pool.move:246 `supply` | Claims pay on `min_shares`, which `increase_shares` never raises; it is only refreshed in `calculate_and_claim`, so shares added since the last claim earn nothing until the referral claims once. |
| 3.4 | Medium | P2 | Fees accrued to the default referral cannot be claimed | margin_pool/referral_fees.move:50 `default_referral_fees`, :120 `increase_shares`, :146 `calculate_and_claim`; helper/margin_constants.move:54 `default_referral` | Supplies without a referral accrue referral fees to a constant default address that has no `SupplyReferral` object/owner, so those fees are stuck forever (not claimable by admin or supplier). |
| 3.5 | Medium | P2 | `margin_pool_id` not cleared after full liquidation | margin_manager.move:374 `liquidate` (vs `repay` clearing it at :780); `can_borrow` :827 | Only `repay` resets `margin_pool_id` when both debts reach 0; a fully liquidated manager keeps the old pool id and can never borrow from the other pool. |
| 3.6 | Medium | P2 | Changing referral loses accumulated referral fees | margin_pool.move:246 `supply` (:261-265); margin_pool/referral_fees.move:132 `decrease_shares` | On referral change, all of the user's shares are removed from the previous referral (dropping its `min_shares`) before it has claimed, so fees accrued up to that point are lost. |
