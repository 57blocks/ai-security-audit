# Protocol type: DEX / AMM

> Back to [SKILL.md](../SKILL.md). Threat profile rewritten from pashov/skills@eacfc09b x-ray/references/threats.md (MIT); incidents are from public reporting.

## Key invariants
- The pool invariant holds before and after every operation (`x*y >= k`, StableSwap D, tick/liquidity consistency for concentrated liquidity), and fees only increase k.
- Recorded reserves = actual balances (or the difference is handled only through controlled `skim/sync`).
- Nobody can take tokens out except via proportional LP burns or valid swap math.
- Swap output equals exactly what the invariant derives, and rounding always favors the pool.
- With an empty pool (`totalSupply == 0`), the first LP cannot manipulate the share price by donation (`MINIMUM_LIQUIDITY` is actually minted to an unredeemable address and counted in supply).
- Rounding of the invariant comparison: if the invariant computation contains truncating division (StableSwap, etc.), `after >= before` on truncated values lets value leakage hidden by truncation pass the check. Fix it by rounding in the pool's favor (compute `after` rounded down and `before` rounded up, or charge at least one unit of fee per swap), not by switching to strict `>`, which rejects legitimate trades that preserve the invariant exactly (zero-fee pools, swaps whose fee rounds to 0). Report only when you can show a sequence of swaps that lowers the pool's real value (bench aptos-1 OS-PLS-ADV-01).
- Pool uniqueness: each pair has only one canonical pool (guaranteed by a registry/deterministic address); the LP type or pool address cannot be chosen freely by the creator.

## Main attack patterns
1. **Sandwiches / no slippage protection**: router or internal swaps lack `minOut`, `deadline` (W3-33~35).
2. **Pool borrowed as an oracle**: other protocols read `getReserves`/`slot0`, and the attacker dumps into the pool in the same transaction (W3-11, EVM-44).
3. **Empty-pool LP share inflation / initial price manipulation**: the first LP donates or sets an extreme initial tick (W3-22).
4. **Callback reentrancy**: ERC777/1155 hooks or flash swap callbacks reenter before reserves are updated (EVM-04).
5. **Wrong invariant check**: inconsistent precision constants (e.g. 1000 vs 10000), fees checked on only one side, scaling factor degree not matching the invariant degree (W3-69, default P0).
6. **Rounding accumulation**: rounding errors at tick boundaries, in batch swaps, and in small stable-pool swaps can be amplified repeatedly.
7. **Non-standard tokens**: fee-on-transfer and rebasing tokens desync reserves from balances (W3-56, W3-57).
8. **Invariant leakage hidden by truncation**: on stable curves `D_after >= D_before` always holds under truncation, and repeated minimum-unit swaps each extract the truncated value. How to confirm: loop minimum-unit swaps and check whether the pool's real value decreases monotonically.
9. **Duplicate pools / pool fragmentation** (W3-68, default P2): multiple pools can be registered for the same pair (no canonical registry, LP type/address chosen by the creator), liquidity is fragmented, and users or routers are steered to the attacker's pool; combined with first-depositor inflation (W3-22) this can directly steal deposits (bench aptos-1 HAL-01).

## Real incidents (examples)
- **Uniswap V1 / imBTC (2020)**: ERC777 `tokensToSend` hook reentrancy; repeated swaps before reserves were updated.
- **Uranium Finance (2021)**: the precision constant in the swap k check did not match the fee computation, making the invariant meaningless.
- **Warp Finance (2020)**: LP price computed from reserves; a flash loan dumped into the pool to inflate collateral value.
- **KyberSwap Elastic (2023)**: rounding/precision issues at concentrated liquidity tick boundaries caused liquidity to be double counted.
- **Curve / Vyper (2023)**: reentrancy lock broken in Vyper 0.2.15–0.3.0 compilers; several pools were reentered.
- **Balancer V2 (2025)**: rounding errors in Composable Stable pool batch swaps were amplified repeatedly to manipulate the invariant.

## Audit first
1. Swap math, invariant check, rounding direction. 2. Empty-pool branches of LP mint/burn. 3. Whether price functions are exposed externally (external blast radius). 4. Router default slippage/deadline. 5. Ordering of transfers and reserve updates. 6. Whether truncation in the invariant comparison can be exploited (rounding direction, not just `>=` vs `>`). 7. Whether multiple pools can be created for the same pair. 8. Add-liquidity math: the paired amount is quoted as `amount_a * reserve_b / reserve_a`, LP is minted by the limiting side and the excess of the other token is refunded or never taken, and the first mint is `sqrt(x * y)` computed at full width, not `sqrt(x) * sqrt(y)` (MoveBit Kriya SPOT-02, MovEx POL-04, OmniBTC Sui-AMM-swap 6.5, https://github.com/movebit/Sampled-Audit-Reports/tree/main/reports). 9. Iterative solvers (Newton for stable or geometric-mean pools) capped at N iterations: after the loop, assert the invariant did not decrease, or abort when the solver did not converge (Aftermath OtterSec OS-AMF-ADV-00).
