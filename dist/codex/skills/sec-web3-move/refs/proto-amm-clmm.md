# sec-web3-move protocol page: AMMs and concentrated liquidity in Move

Chain-agnostic principles (invariant checks, first deposit, TWAP, slippage, tick crossing) live in [sec-web3-common proto-dex-amm](../../sec-web3-common/refs/proto-dex-amm.md) and W3-18, W3-22, W3-33. This page covers Move-specific mechanics. Back to [SKILL.md](../SKILL.md).

## Typical architecture
- **Constant-product / stable pools** (Liquidswap-style on Aptos): `Pool<X, Y, Curve>` stored under a resource account or object; LP is a `Coin`/FA whose type is chosen at registration; the swap checks `lp_value(after) >= lp_value(before)` with `u128`/`u256` helpers.
- **CLMM** (Cetus-style on Sui): shared `Pool<A, B>` with ticks in a `Table` or skip list, positions as owned objects, sqrt price as Q64.64 `u128`, signed tick indexes and liquidity deltas from a vendored `integer-mate` (`i32`, `i64`, `i128`) and `full_math_u128` / `math_u256`.
- Flash swaps and flash loans return a hot-potato receipt (`FlashSwapReceipt`) repaid in the same PTB.

## Invariants to write down
1. After any swap, the pool's true value (computed with pool-favouring rounding) does not decrease (MOV-54, MOV-27).
2. Liquidity added or removed equals the token amounts moved, at every tick and at 2^k boundaries of the shift helpers (MOV-28).
3. Signed values (tick, liquidity delta, fee growth inside) never pass through a raw unsigned setter (MOV-53).
4. One canonical pool per pair and fee tier, identified by type or address, not by symbol (MOV-24, MOV-16).
5. Every flash receipt binds pool ID, both coin types and the amounts owed (MOV-29).

## Checks
- **Shift and overflow helpers**: `checked_shlw`, `mul_shr`, `get_delta_a/b`, `get_liquidity_from_a/b` tested at `2^64`, `2^128`, `2^192` and one below and above; `>` vs `>=` in the guard. (MOV-28)
- **Vendored libraries**: diff `integer-mate`, `full_math`, `tick_math` against upstream; forks often miss later fixes. (MOV-28)
- **Non-strict invariant**: `cmp == 0` accepted while the curve truncates in the trader's favour; stable-curve decimal scaling applied differently to the two sides. (MOV-54)
- **Tick and position accounting**: fee growth outside flipped on crossing; positions closed with `swap_remove` in vectors that other state indexes. (MOV-62)
- **Pool registration**: LP type chosen by the creator, pool under the creator's account, duplicate pools per pair. (MOV-16, MOV-24)
- **Oracle use of the pool**: cumulative price in checked `u128` math aborts swaps on overflow (Move aborts where Solidity wraps); spot price read in the same PTB as a manipulation. (MOV-36, MOV-42)
- **Per-call caps**: max price impact or max swap per call bypassed by repeating swaps in one PTB. (MOV-58)
- **Rewarders**: reward balances with no withdraw path, refunded rewards nobody can claim. (MOV-56)

## Known findings
- Cetus (Sui) 2025-05-22, `checked_shlw` overflow guard: https://cetusprotocol.notion.site/Cetus-Incident-Report-May-22-2025-Attack-Disclosure-1ff1dbf3ac8680d7a98de6158597d416 ; Certora analysis: https://www.certora.com/blog/sui-move-security-language-guarantees-misses
- bench aptos-1 Liquidswap (OtterSec 2022: ADV-00 stable-curve math, ADV-01 non-strict invariant; Halborn HAL-01 duplicate pools): https://github.com/pontem-network/liquidswap-docs/blob/master/.gitbook/assets/pontem-liquidswap-ottersec-audit.pdf
- Cetus DLMM (Sep 2025) "Accumulated but Unwithdrawable Refunded Rewards", indexed in the Move Vulnerability Database (link only): https://movemaverick.github.io/move-vulnerability-database/
