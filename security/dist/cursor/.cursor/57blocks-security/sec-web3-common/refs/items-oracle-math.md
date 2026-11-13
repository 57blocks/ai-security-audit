# sec-web3-common items: oracles, prices, precision and rounding

Part of [sec-web3-common](../SKILL.md). Its "Read first" section and hard defaults apply to every item here.

### C. Oracles and prices

### W3-11 Valuation from spot price / reserve ratio · default P1 (P0 when a zero-cost flash loan can drain it)
- **What to look for**: `getReserves()` ratios, `slot0`, `balanceOf(pool)` ratios, or `getAmountsOut` results used for collateral valuation, minting, liquidation, or share pricing.
- **How to confirm**: within one transaction flash loan → dump into the pool → call the target function → restore, and compute the profit.
- **False positives**: the price is used only for display or only for slippage estimation (and the user has minOut).
- **Fix**: use external feeds such as Chainlink/Pyth or a TWAP with a long enough window; cap price deviation and cross-check against a second source.
- **On EVM**: the Solidity/EVM specifics are in EVM-44 (sec-web3-evm); report one finding per root cause and cite both ids.
- **Source**: ECC@b38be6a7 skills/defi-amm-security (Oracle manipulation); pashov/skills@eacfc09b solidity-auditor/periphery-agent (single-block oracles)

### W3-12 External feed not checked for freshness and validity · default P1
- **What to look for**: price used directly without checking `updatedAt`, `price <= 0`, confidence interval (Pyth `conf`), or a publish time in the future.
- **How to confirm**: mock the oracle to return an old timestamp/0/negative value and check whether the protocol keeps lending or liquidating.
- **False positives**: the caller already has a unified price adapter layer that does all the checks.
- **Fix**:
  ```solidity
  require(price > 0 && block.timestamp - updatedAt <= heartbeat[feed], "stale");
  ```
  Configure heartbeat per feed, not as a global constant.
- **On EVM**: the Solidity/EVM specifics are in EVM-40 (sec-web3-evm); report one finding per root cause and cite both ids.
- **Source**: pashov/skills@eacfc09b x-ray/references/threats.md (Oracle latency under volatility); stellar/stellar-dev-skill@313832e9 security.md (Trusting cross-contract return values)

### W3-13 TWAP window too short or based on a low-liquidity pool · default P1
- **What to look for**: TWAP window of seconds to minutes; low pool TVL; insufficient observation cardinality making the effective window shorter.
- **Also check**: Thin-liquidity listing is a separate risk from window length. An aggregated, VWAP or off-chain feed whose input market is thin passes a manipulated price straight through, however long its window. For every collateral asset compare the cost of moving its source market by the needed amount for the feed's window with what can be borrowed against it, and require a supply cap and collateral factor sized to that depth, a deviation check against a second source or a maximum per-update change, and a way to pause the asset (YieldBlox pool on Blend v2, 2026-02: a thin market pumped about 100x, the VWAP feed passed it through, about $10M borrowed, https://rekt.news/yieldblox-rekt; Mango Markets 2022). Soroban: SOR-82.
- **How to confirm**: estimate the cost of keeping the price off for N blocks vs the achievable profit (multi-block manipulation is easier under PoS for consecutive block proposers).
- **False positives**: window ≥ 30 minutes and pool depth far larger than the protocol's borrowable amount.
- **Fix**: window ≥ 30min, only deep mainstream pools, cross-check deviation against Chainlink; lower LTV/caps for low-liquidity assets.
- **On EVM**: the Solidity/EVM specifics are in EVM-45 (sec-web3-evm); report one finding per root cause and cite both ids.
- **Source**: ECC@b38be6a7 skills/defi-amm-security (TWAP example); pashov/skills@eacfc09b x-ray/references/threats.md (Lending)

### W3-14 Wrong assumptions about price precision / unit of account · default P1
- **What to look for**: assuming every feed has 8 decimals; using an ETH-denominated feed as USD; `price * amount` not normalized by token decimals; precision mix-ups in multi-hop prices (A/ETH × ETH/USD).
- **How to confirm**: plug tokens and feeds with 6/8/18 decimals into the formula and check the order of magnitude of the result.
- **False positives**: the system supports only a single known feed and asserts decimals in the constructor.
- **Fix**: `value = amount * price * 1e18 / (10**tokenDecimals * 10**feed.decimals())`, reading and caching decimals at runtime.
- **Source**: ECC@b38be6a7 skills/evm-token-decimals; pashov/skills@eacfc09b solidity-auditor/math-precision-agent (mismatch decimals)

### W3-15 Derivative assets priced 1:1 or from reserves · default P1
- **What to look for**: stETH/wstETH/LSTs, bridged assets, stablecoins treated directly as 1:1 with the underlying; LP token price = (reserve0*p0 + reserve1*p1)/supply (manipulable by donation/pool dumping).
- **How to confirm**: on a depeg or one-sided pool dump, does the collateral valuation exceed the real realizable value?
- **False positives**: the protocol design accepts depeg risk and has a lower LTV and circuit breakers for it.
- **Fix**: price derivative assets with their own market price or (exchange rate × underlying price) with a cap; price LPs with "fair reserves" (based on √(k·p0·p1)).
- **Source**: pashov/skills@eacfc09b x-ray/references/threats.md (Correlated asset depeg)

### W3-101 Secondary asset counted as the primary asset at par · default P1
- **What to look for**: totals, backing checks, caps or share mints that add a second asset's raw amount to the primary asset as if one unit were worth one unit: a liquid staking or wrapped token, a bridged variant, an LP or receipt token, a yield-bearing version, inactive or deactivating stake, pending or locked amounts, or the protocol's own share token, summed into "total base asset". This differs from W3-15 (a price feed that assumes 1:1): here no price is read at all, the units are simply mixed in accounting.
- **Chain specifics**: EVM: `totalAssets = weth.balanceOf + steth.balanceOf`. Solana: an LST or wSOL balance plus stake-account lamports counted as one SOL total, including lamports that are not active stake (SOL-76). Soroban: a SAC-wrapped and a contract-issued version of the same asset summed as one balance.
- **How to confirm**: list every term of each total and its unit; depeg or discount the secondary asset (or deposit the cheaper one) and check whether shares, borrowing power or redemptions change as if it were the primary asset.
- **False positives**: each secondary amount is converted with a validated rate (W3-12, W3-15) before it is added; the secondary asset is redeemable 1:1 on demand by the protocol itself, with no delay or fee.
- **Fix**: convert every term to one unit with an explicit, validated rate and a haircut where redemption is delayed; keep separate ledgers per asset.
- **Source**: W3-15; docs/sec-web3-solana-v2-plan.md (new W3 topics)

### W3-16 Single price source, no circuit breaker or fallback strategy · default P2
- **What to look for**: failure of the only oracle freezes the whole protocol or uses a wrong price; no maximum per-update change limit; no handling when the feed is paused.
- **How to confirm**: simulate the oracle reverting / returning extreme values and check whether liquidation, withdrawal, and repayment still work.
- **False positives**: the protocol explicitly chooses "pause on failure" and offers users a price-independent withdrawal path.
- **Fix**: primary/backup sources + deviation threshold; on feed anomalies pause only "risk-increasing" operations (borrowing, minting) and keep repayment and withdrawal available.
- **Source**: pashov/skills@eacfc09b solidity-auditor/economic-security-agent (break dependencies)

### D. Precision and rounding

### W3-17 Division before multiplication loses precision · default P2
- **What to look for**: `a / b * c`; a function returns an already truncated value that is then multiplied; per-second rate `rate / SECONDS_PER_YEAR` divided first.
- **How to confirm**: plug in small principals/small rates and compare the theoretical value with the on-chain result.
- **False positives**: the dividend is already scaled to high enough precision (RAY) and the error is provably bounded.
- **Fix**: `Math.mulDiv(a, c, b)`; use WAD/RAY fixed point consistently and divide only in the last step.
- **Source**: pashov/skills@eacfc09b solidity-auditor/math-precision-agent (amplify truncation)

### W3-18 Rounding direction favors the user · default P1
- **What to look for**: shares on deposit rounded up, assets on withdrawal rounded up, debt rounded down, fees rounded down.
- **Also check**: Check rounding per function and per conversion direction, not once per file or per library: a pair of converters (A→B and B→A, value→amount and amount→value) often shares one ratio type, and its inverse (`reverse()`, `1/ratio`, swapped numerator and denominator) can round the other way. Trace each output amount a user receives to the last division in its path and confirm that division rounds against the user, even when the forward direction was already checked (bench solana-4 OS-SCT-ADV-00).
- **How to confirm**: repeat small deposit→withdraw or borrow→repay and check whether each round nets 1 wei or more and can be looped; for every swap or conversion, compute the exact rational result and compare with the output in both directions, with fees set to zero.
- **False positives**: the rounding error is fully absorbed by minimum amounts/fees and cannot be looped.
- **Fix**: principle "in favor of the protocol": deposit shares ↓, withdrawn assets ↓, shares required to withdraw ↑, debt ↑, fees ↑. `mulDiv(x, y, z, Math.Rounding.Ceil)`.
- **Source**: pashov/skills@eacfc09b solidity-auditor/math-precision-agent (wrong rounding); OpenZeppelin ERC4626 docs; bench solana-4 OS-SCT-ADV-00

### W3-19 Small amounts rounded to 0 (free ride or bypass) · default P2
- **What to look for**: fee `amount * fee / 10000` is 0 for small amounts; reward `reward * x / totalStaked` is 0 at large totals while the timestamp is still updated (rewards swallowed); shares are 0 but assets were transferred in.
- **How to confirm**: run every computation with 1 wei and 1 share as input.
- **False positives**: there is a minimum amount and it is large enough.
- **Fix**: `require(shares > 0)`; round fees up; accumulate rewards with high-precision `accRewardPerShare` (×1e18 or more) and keep the remainder.
- **Source**: pashov/skills@eacfc09b solidity-auditor/math-precision-agent (zero-round to steal)

### W3-20 Mixed token decimals / hard-coded 1e18 · default P1
- **What to look for**: USDC(6)/WBTC(8)/some 24-decimal tokens mixed with 18-decimal tokens in arithmetic; `18 - decimals` underflows when decimals>18; decimals assumed from the symbol (USDC), while same-named tokens have different decimals on different chains (e.g. USDC on BSC has 18).
- **How to confirm**: run deposits, withdrawals, and valuation with 6/8/18/24-decimal tokens.
- **False positives**: the allowlist contains only tokens whose decimals are asserted.
- **Fix**: normalize everything to WAD and handle >18:
  ```solidity
  d < 18 ? amt * 10**(18-d) : amt / 10**(d-18)
  ```
- **Source**: ECC@b38be6a7 skills/evm-token-decimals; pashov/skills@eacfc09b solidity-auditor/math-precision-agent

### W3-21 Intermediate overflow / narrow type truncation · default P2
- **What to look for**: `a*b` overflows in `a * b / c` (flash-loan-sized inputs); amounts stored as u128/u64 truncate at extreme values; intermediate overflow in `x << 64`. Underflow in the opposite direction counts too: `x - 1` or `supply - amount` under checked arithmetic reverts when `x == 0` (empty state, first operation), causing functional DoS (e.g. the pricing formula allows buying only 1 unit when `supply = 0`, or the first buy fails outright).
- **Also check**: Cumulative profit trackers decremented by losses (`totalProfit -= loss`) underflow when the loss exceeds recorded profit and brick withdrawals; cap with `min` or use signed PnL (pashov #94).
- **How to confirm**: plug in inputs on the order of `type(uint128).max`; plug first-operation combinations such as `supply = 0`, `amount > 1`, `amount = 0` into the pricing/share formulas one by one and check for reverts or abnormal results.
- **False positives**: the input range is strictly limited upstream; the deployment process guarantees the empty state never occurs.
- **Fix**: full-precision `mulDiv`; downcast with `SafeCast.toUint128(x)` (in Rust use `checked_*` / `try_into()?`); handle the `x == 0` branch separately for terms like `x - 1` in formulas.
- **Source**: pashov/skills@eacfc09b solidity-auditor/math-precision-agent (overflow intermediates / break downcasts); bench evm-1 M-08
