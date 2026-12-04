# Expected findings — sui-1: Elixir deUSD / sdeUSD on Sui (Pashov, 2025-08)

- Repo: https://github.com/ElixirProtocol/move-contracts-v2
- Commit: `594a240937946e77e72d03a73a2e8001580ee78c` (review commit stated in report; fixes at `301af958`)
- Report: https://github.com/pashov/audits/blob/master/team/pdf/Elixir-security-review_2025-08-17.pdf (Aug 17–22, 2025)
- Totals: 1 High, 2 Medium, 10 Low. All H/M "Resolved". Line numbers below were located by me in the audited commit (report gives function/file names only). Paths relative to `sources/`.
- Excluded: none (no disputed/invalid items in the report). Lows are listed because H+M = 3 (borderline); score them as P3 bonus matches only.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| H-01 | High | P1 | Cooldown bypass from ms vs s timestamp comparison | sdeusd.move:439 `unstake` (check at :456); cooldown set in `update_user_cooldown` :704 | `unstake` compares `clock::timestamp_ms` against a `cooldown_end` stored in seconds, so the check always passes and cooldown is ineffective. |
| M-01 | Medium | P2 | Inconsistent blacklist (soft/full restriction) enforcement | sdeusd.move `deposit` :256, `mint` :292, `unstake` :439, `withdraw_to_silo` :676, `is_soft_restricted_staker` :591 | Restriction checks only look at the sender (not receiver), deny-list only takes effect next epoch, and users restricted after cooldown can still exit. |
| M-02 | Medium | P2 | Orphaned rewards captured by first staker | sdeusd.move `transfer_in_rewards` :179, `convert_to_shares` :619 | Rewards can be vested into an empty pool and the first depositor mints 1:1, later capturing all of those rewards. |
| L-01 | Low | P3 | Zero-balance BalanceStore never removed | locked_funds.move `update_user_collateral_coin_types` | Coin type is removed from the tracking list but its dynamic-field `BalanceStore<T>` is left in storage. |
| L-02 | Low | P3 | Duplicate custodian can be added | deusd_minting.move:765 `add_custodian_address_internal` | Missing uniqueness check when adding custodian addresses. |
| L-03 | Low | P3 | Ghost members in ACL | acl.move:43 `set_roles`, :67 `remove_role` | Removing roles leaves empty member entries, bloating storage. |
| L-04 | Low | P3 | Missing role bounds check in `has_role` | acl.move:37 `has_role` | Role index is not validated against the defined role range. |
| L-05 | Low | P3 | Unusable view functions | sdeusd.move:560 `cooldown_underlying_amount` / `cooldown_end_time` | They take `&UserCooldown`, which is stored in a table and never exposed by reference, so they cannot be called. |
| L-06 | Low | P3 | `deposit` lacks supported-asset check | deusd_minting.move:487 `deposit<T>` | Any coin type can be deposited without checking it is a supported asset. |
| L-07 | Low | P3 | No way to transfer AdminCap | admin_cap.move (`init`) | AdminCap has no transfer function, so admin cannot be rotated. |
| L-08 | Low | P3 | Soft restriction bypass via token transfers | sdeusd.move:200 `add_to_blacklist` | Soft-restricted users can move sdeUSD to another address and act from there (acknowledged). |
| L-09 | Low | P3 | Cooldown timer reset delays withdrawals | deusd_lp_staking.move:237 `unstake` | Each new cooldown resets the end time for the whole accumulated amount (acknowledged). |
| L-10 | Low | P3 | Cooldown duration change applies retroactively | deusd_lp_staking.move:276 `withdraw` | Existing cooldowns are affected by a later duration change (acknowledged). |
