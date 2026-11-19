# Protocol type: Vaults / Yield aggregators

> Back to [SKILL.md](../SKILL.md). Threat profile rewritten from pashov/skills@eacfc09b x-ray/references/threats.md (MIT); incidents are from public reporting.

## Key invariants
- `totalAssets()` faithfully reflects realizable underlying value, and donations cannot instantly change the share price.
- Round trips do not create value: `convertToShares(convertToAssets(s)) <= s`, `convertToAssets(convertToShares(a)) <= a`.
- Strategies cannot take more than their allocation; strategies can only report real profit and loss.
- The share price rises only from real yield, and yield is released smoothly (preventing harvest sandwiches).
- After a strategy migration, the old strategy holds no approvals.

## Main attack patterns
1. **First-depositor inflation**: deposit(1) → donate → the next depositor gets 0 shares (W3-22, EVM-46).
2. **`balanceOf(this)` used for totalAssets**: donations/forced transfers affect the share price (W3-23).
3. **Harvest sandwich**: deposit before harvest, withdraw after, capturing others' yield (W3-37).
4. **Strategies reporting fake gains/losses**, or valuing strategy assets with manipulable external prices (W3-11).
5. **Approvals left over after strategy migration**; the old strategy can still pull funds.
6. **External protocol callback reentrancy**: the underlying protocol calls back during deposit/withdraw while vault state is inconsistent.
7. **ERC4626 spec deviations**: `maxDeposit`/`preview*` disagree with actual execution, and integrators break as a result (EVM-47).
8. **Caps that miss pending amounts**: `maxDeposit`, supply caps, and narrow-type capacity do not account for accrued but unminted fee shares or pending rewards; once full, `mintFees`/harvest reverts or exceeds the cap (W3-61).
9. **Lossy redemption without slippage protection**: when the underlying yield source loses or charges fees, withdraw/redeem delivers less than expected and the user has no `minOut` to set (W3-33).
10. **Backing read from only the asset side of an external venue**: when backing or `totalAssets` reads an external account (perp or portfolio margin, a lending sub-account, a precompile), decode and subtract borrow liabilities and unrealized losses; a positive supplied field is not net equity, and settling or minting yield against it distributes value that does not exist (Monetrix C4 M-01, https://code4rena.com/reports/2026-04-monetrix).
11. **Pending exits valued at the live yield-token rate**: assets sitting in an external unstake or cooldown queue counted in `totalAssets` at the yield token's price, although they stopped earning or are fixed to a known underlying amount (W3-116).

## Real incidents (examples)
- **Harvest Finance (2020)**: Curve pool price manipulation affected vault share pricing; repeated deposit/withdraw arbitrage.
- **Yearn yDAI (2021)**: strategy interaction with a Curve pool could be manipulated; the vault deposited/withdrew at unfavorable prices.
- **Cream / yUSD (2021)**: donations to the vault inflated `pricePerShare`, which a lending protocol used as the collateral price.
- **Rari Capital Fuse (2022)**: reentrancy in a Compound fork borrow path (borrow transfer before accounting).
- **ResupplyFi (2025)**: the ERC4626 exchange rate that a newly listed market depended on was manipulated by donation while nearly empty.

## Audit first
1. `convertToShares/convertToAssets` and virtual offsets. 2. Source of `totalAssets`. 3. Strategy permissions and reporting interfaces. 4. Reentrancy protection and CEI on deposits/withdrawals. 5. Yield release and deposit/withdraw cooldowns.
6. **Caps and pending amounts**: whether `maxDeposit`, supply caps, and liquidatable amounts include accrued but unminted fee shares, pending rewards, queued withdrawals (W3-61).
7. **Slippage on lossy paths**: when the underlying may lose or charge fees, whether withdraw/redeem has a caller-supplied `minOut`/`maxSharesIn`, and whether the transfer amount uses the amount actually recovered rather than the amount requested (W3-33).
8. **Item-by-item comparison of view limits/estimates ↔ actual execution**: compare `maxDeposit/maxMint/maxWithdraw/maxRedeem`, `preview*`, `convertTo*` with their execution paths: whether they call the same underlying limit function (underlying `maxDeposit` vs the `mint` actually executed), whether they include the same cap/pause/pending state, whether they deduct the same fees, whether the rounding direction matches; do not use `convertTo*` (the spec allows approximation) in place of `preview*` to estimate withdrawable amounts. When the underlying yield source may deliver less on withdrawal (lossy, fees, insufficient liquidity), `maxWithdraw`/`previewWithdraw` must reflect this, otherwise `withdraw(maxWithdraw(user))` reverts (EVM-47). The same idea applies to quote ↔ swap and estimate ↔ charge.
