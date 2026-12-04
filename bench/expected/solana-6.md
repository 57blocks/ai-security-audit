# Expected findings — solana-6: Jupiter Lend / Fluid Solana (Code4rena 2026-02) — HOLDOUT

- Repo: https://github.com/Instadapp/fluid-solana-programs
- Commit: `626b177f235224bc5d074d39439cd2558f542886` (named in code-423n4/2026-02-jupiter-lend README; report links use it)
- Report: Code4rena, "Jupiter Lend", published 2026-07-11 (contest 2026-02-12..03-13) — https://code4rena.com/reports/2026-02-jupiter-lend
- Totals: 0 High, 3 Medium (+ QA/Low not keyed). The judge downgraded some Mediums to Low after sponsor context; only the three published Mediums are keyed. M-02 is noted by the sponsor as overlapping another submission; kept as published.
- Paths relative to the repo root; line numbers refer to this commit.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| M-01 | Medium | P2 | Oracle/exchange-rate safety cap too high → liquidation and operate DoS | programs/vaults/src/utils/liquidate.rs:152-154; programs/vaults/src/utils/operate.rs:41-42; crates/library/src/math/tick.rs:45,142 (`MAX_RATIOX48` bound) | `debt_per_col` / `exchange_rate` are capped at 1e26, but ratios above ~4.6e25 already exceed `MAX_RATIOX48` when converted to a tick (the cap is applied after the ratio is formed), so tick math reverts and liquidations/operations for that vault are blocked. |
| M-02 | Medium | P2 | Supply exchange-price growth over-credits with-interest suppliers when interest-free supply exists | programs/liquidity/src/state/token_reserve.rs:446-468 (supply-rate amplification) and :520-530 (multiplicative supply exchange-price update) | The supply rate is amplified by the free-vs-interest ratio, which only conserves value while the exchange price is at its initial 1e12; once it has grown, suppliers accrue more than borrowers pay, creating a reserve deficit. |
| M-03 | Medium | P2 | Supply/borrow ratio compares raw shares with normal token amounts | programs/liquidity/src/state/token_reserve.rs:96-109 `get_supply_ratio` / `get_borrow_ratio` (also branch conditions in `calculate_exchange_prices`, :356); programs/liquidity/src/state/user_supply_position.rs:192-217 | With-interest supply is stored as raw (exchange-price-divided) amounts while interest-free supply is stored in tokens; the ratio helpers mix them without conversion, overstating yield for with-interest suppliers and leading to insolvency. |
