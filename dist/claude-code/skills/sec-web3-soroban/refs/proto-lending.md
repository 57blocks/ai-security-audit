# sec-web3-soroban protocol page: lending

Chain-agnostic principles (health, liquidation, interest, empty markets) live in [sec-web3-common proto-lending](../../sec-web3-common/refs/proto-lending.md) and W3-73/74/75. This page covers how lending markets are built on Soroban and where they break. Back to [SKILL.md](../SKILL.md).

## Typical architecture on Soroban
- **Pool per market set** (Blend v1/v2, Slender) or **controller plus one vault contract per market** (Peridot, OctoLend). Pools are deployed by a factory from a pinned WASM hash; isolated pools are permissionless and each pool admin picks its oracle and reserve list.
- **Single batch entry** `submit(from, spender, to, requests: Vec<Request>)` (Blend v2 also has `submit_with_allowance`) runs supply, withdraw, collateral, borrow, repay and auction-fill requests in order and checks health once at the end. A **separate `flash_loan` entry** lends first, calls the receiver, then runs a request list.
- **b/d token rates** (bRate, dRate) in fixed point; reserves accrue interest when loaded, are kept in a load-once cache and are written back at the end of the call. User positions are one struct per user (collateral, liabilities, supply maps keyed by reserve index) in persistent storage.
- **Dutch auctions** for user liquidation, bad debt and interest: `new_auction` stores an auction per user; the lot and bid scale with ledgers elapsed; fills happen as requests inside `submit`.
- **Backstop / insurance module**: depositors' LP shares absorb bad debt; withdrawals go through a queue (`q4w`; in Blend v2 a 17-day lock and at most 20 entries per user); emissions flow through a reward zone of pools.
- **Pool config limits**: `max_positions` (Blend v2 validates 2..=2×MAX_RESERVES) and `min_collateral`, because one health check reads every reserve the user holds and makes one oracle call per asset.
- **Prices** from a SEP-40 oracle (Reflector), sometimes cached by a separate `cache_price` call (Peridot).

## Invariants to write down
1. After every `submit` and every `flash_loan`: health of `from` ≥ 1 unless the batch only reduced risk; utilization ≤ `max_util` for every reserve borrowed from; position count ≤ `max_positions`.
2. `b_supply × bRate ≤ reserve token balance + total borrowed`; `d_supply × dRate` equals total liabilities; supply and collateral round down, debt rounds up.
3. While an auction for `user` exists, the user's positions change only through that auction (fill, delete).
4. Every reserve and user record loaded in a call is written back exactly once, on every exit path.
5. Seized collateral ≤ the borrower's collateral, and the repaid debt is reduced in the same proportion when the seize is clamped.
6. Pool, backstop, treasury and the filler are never the liquidated user.
7. Backstop share price cannot be moved by donations or auction inflows without minting shares; `q4w` totals equal the sum of entries.

## Checks
- **Batch vs flash parity**: list every check in the `submit` pipeline (pool status, reserve enabled, max positions, min collateral, utilization, health) and confirm the flash entry runs each one; confirm the flash borrow goes into the same reserve cache the later requests read. (SOR-17, SOR-70, SOR-75; W3-86)
- **Batch checks on the final state**: a cap checked after an intermediate action is bypassed by supply → borrow → withdraw in one vector; a utilization check between the flash borrow and its repay blocks valid loans. (W3-74, W3-86)
- **Liquidation clamp ordering**: find where repay is executed and where the seize is clamped to the borrower's balance. If repay happens first and is not scaled down when the clamp fires, the liquidator overpays and rational liquidators stop. Recomputing `max_redeem` after the repay can also abort valid liquidations. (W3-73; SOR-38)
- **Borrower moves between preview and execution**: liquidators build their tx from simulation. A borrower who withdraws collateral, repays a little or moves collateral to another market between the liquidator's preview and execution changes the clamp; the fill needs liquidator-supplied bounds (max repay, min seize, deadline). (SOR-43, W3-73)
- **Auth bound to live amounts**: sub-invocation `require_auth_for_args` over amounts that include accruing interest fails when signed in advance, which breaks repay and liquidation. (SOR-53)
- **Auction lifecycle**: block user position changes while an auction is open; a default must delete a partly filled auction; lot and bid assets must be unique; stale auctions must be deletable; an auction created and filled in the same ledger must not underflow a ledger delta. (W3-73, W3-75, W3-85; SOR-28, SOR-73)
- **Protocol addresses as users**: reject liquidation or auction creation for the pool, backstop, and `filler == user`. (W3-97, W3-95; SOR-70, SOR-81)
- **Backstop**: first-depositor and donation inflation (including interest-auction fills that call `donate`); update emissions before `draw`, `donate` and `claim(to)`; bound and order `q4w`; unique reward-zone entries. (W3-22, W3-24, W3-71, W3-85)
- **Max positions and budget**: profile `submit`, liquidation and bad-debt calls at `max_positions` with the slowest oracle, against the network limits (check `stellar network settings`), leaving a 10–20% margin; enforce the cap on every entry path. (SOR-34, SOR-75)
- **Dust positions**: account reserves are not a sybil barrier; require `min_collateral` and check that dust collateral cannot block bad-debt transfer. (W3-40)
- **Rounding and zero amounts**: bToken mint floors, dToken mint ceils, zero-share mints and zero-amount liquidation legs. (SOR-30, SOR-74; W3-18, W3-19)
- **Cross-market accrual**: in controller designs, accrue every entered market before the health check, and do not let one broken market panic the whole loop. (W3-74; SOR-36)
- **Same-ledger rate caches**: any rate cached by `ledger().timestamp()` is reused by every tx in the ledger, including after a default lowers bRate. (SOR-73)
- **Prices**: staleness against `resolution`, `decimals()` read from the oracle, a separate cache refresh nobody calls, and thin SDEX collateral without supply caps. (SOR-45, SOR-41, SOR-82; W3-13)
- **TTL of paired keys**: config and per-user keys extended together so archival cannot make a liability look absent. (SOR-22, SOR-69)

## Known findings
- YieldBlox pool on Blend v2, 2026-02 (about $10M): thin SDEX market pumped, VWAP oracle passed it through, no deviation guard or caps. https://rekt.news/yieldblox-rekt
- Blend v1 Certora BL-001 (positions exceed read limits, unliquidatable), BL-003, BL-005: https://github.com/blend-capital/blend-contracts/blob/main/audits/BlendCertoraReport.pdf ; OtterSec OS-BCL-ADV-00 (self-liquidation stale copy), ADV-01/02 (bToken and backstop inflation): https://github.com/blend-capital/blend-contracts/blob/main/audits/blend_capital_final.pdf
- Blend v2 C4 (bench soroban-2): M-01 (flash loan skips status), M-02, M-14 (batch caps), H-01 (flash cache), H-02, M-05, M-18 (backstop emissions and donation), M-03, M-09 (auction lifecycle), M-11 (same-ledger rate). https://code4rena.com/reports/2025-02-blend-v2-audit-certora-formal-verification ; Blend v2 Certora H-01 (dust sybil), H-02 (unfillable self-auction): https://github.com/blend-capital/blend-contracts-v2/tree/main/audits
- Blend fixes: 9b9bfce (no liquidation of pool or backstop), a10f49d (no self-liquidation), v2 021c59e (max positions in `submit`), e4ed914 (flash loan cleanup).
- Peridot Halborn (bench soroban-3): HAL-07 (repay before seize clamp), HAL-09, HAL-10, HAL-12, HAL-16, HAL-8, HAL-1. https://halborn.com/audits/peridot-protocol/smart-contract-assessment-e9c4bc
- Slender Certora C-1, C-2, C-3, C-4, C-5, H-1, H-2: https://www.certora.com/reports/slender
- OctoLend Runtime Verification A1, A6, A9: https://github.com/runtimeverification/publications/blob/main/reports/smart-contracts/OctoLend.pdf
