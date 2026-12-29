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
- **Also check**: Thin-liquidity listing is a separate risk from window length. An aggregated, VWAP or off-chain feed whose input market is thin passes a manipulated price straight through, however long its window. For every collateral asset compare the cost of moving its source market by the needed amount for the feed's window with what can be borrowed against it, and require a supply cap and collateral factor sized to that depth, a deviation check against a second source or a maximum per-update change, and a way to pause the asset (YieldBlox pool on Blend v2, 2026-02: a thin market pumped about 100x, the VWAP feed passed it through, about $10M borrowed, https://rekt.news/yieldblox-rekt; Mango Markets 2022). Soroban: SOR-82. Hard-coded swap routes through one named pool degrade as liquidity moves elsewhere; make routes configurable and bound slippage on the final output (Notional Exponent Sherlock M-18, https://github.com/sherlock-audit/2025-06-notional-exponent-judging/issues/677).
- **How to confirm**: estimate the cost of keeping the price off for N blocks vs the achievable profit (multi-block manipulation is easier under PoS for consecutive block proposers).
- **False positives**: window ≥ 30 minutes and pool depth far larger than the protocol's borrowable amount.
- **Fix**: window ≥ 30min, only deep mainstream pools, cross-check deviation against Chainlink; lower LTV/caps for low-liquidity assets.
- **On EVM**: the Solidity/EVM specifics are in EVM-45 (sec-web3-evm); report one finding per root cause and cite both ids.
- **Source**: ECC@b38be6a7 skills/defi-amm-security (TWAP example); pashov/skills@eacfc09b x-ray/references/threats.md (Lending)

### W3-14 Wrong assumptions about price precision / unit of account · default P1
- **What to look for**: assuming every feed has 8 decimals; using an ETH-denominated feed as USD; `price * amount` not normalized by token decimals; precision mix-ups in multi-hop prices (A/ETH × ETH/USD).
- **Also check**: Scaled (index-denominated) and real (index-applied) amounts must never share a field or an argument: a path that hands a real amount to a function expecting a scaled one makes the books drift (NAVI OtterSec OS-NVP-ADV-01 (https://github.com/naviprotocol/navi-smart-contracts/blob/main/audits/NAVI_Full_Audit_OtterSec_2025.pdf)). Apply an exchange rate or index once: an adapter price already scaled by a deposit index, multiplied by a balance also converted with that index, counts the interest twice (marginfi v2 Ackee M1, https://github.com/mrgnlabs/marginfi-v2/blob/main/audits/June_03_2026_ackee_fullAudit.pdf). For every mint or burn of shares or receipt tokens, write down the unit of each term: a USD-denominated fee minted directly as shares without dividing by the share price, or principal or yield tokens minted 1:1 per deposited liquidity token when the exchange rate since the start of the term should apply (Port Finance Sundial OtterSec OS-PRT-ADV-01, https://raw.githubusercontent.com/port-finance/sundial/master/audits/port-finance-sundial-audit-public.pdf; Carrot Sec3 M-03, https://github.com/sec3-service/reports/blob/master/reports/sec3_carrot_final.pdf).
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
- **Source**: W3-15

### W3-116 In-flight withdrawal or unstake requests valued as if still holding the yield token · default P2 (P1 when the value prices collateral, shares or NAV)
- **What to look for**: positions that hold a pending exit from an external protocol (LST or validator exit queue, sUSDe cooldown, batched redemptions, unbonding stake) but are valued at the yield token's current rate or oracle price. Once queued, the request usually stops earning, or its payout is fixed in the underlying at request time, or it carries a known penalty; the live rate then over- or under-values it and drifts for the whole queue period. When that value prices lending collateral, vault shares or NAV, the gap can be borrowed against or taken on exit.
- **Chain specifics**: EVM: `getWithdrawRequestValue` priced with the LST oracle. Solana: a deactivating stake account or unstake ticket valued at the stake pool's current rate (SOL-76). Move: an unstake or withdraw ticket object valued at the LST exchange rate. Soroban: a pending unbond entry valued at the vault's live share price. TON: a pending withdrawal (bill or NFT) from a liquid staking pool valued at the current rate.
- **How to confirm**: open a request, move the yield token's rate (accrual, depeg, slash), and compare the reported value with what the request will actually deliver at claim.
- **False positives**: the request is valued at the fixed underlying amount it will deliver (or the minimum of that and the rate-based value) minus known penalties; the value is not used for collateral or share pricing and the difference is documented.
- **Fix**: value pending requests at the amount they will deliver, frozen at request time, minus penalties; keep losses that can still apply during the queue by using the lower of request-time and current value (W3-70).
- **Source**: Notional Exponent Sherlock M-6 (LST withdrawals valued at the yield-token rate), https://github.com/sherlock-audit/2025-06-notional-exponent-judging/issues/322; M-14 (sUSDe cooldown valued at the sUSDe price instead of the fixed USDe amount), https://github.com/sherlock-audit/2025-06-notional-exponent-judging/issues/665

### W3-16 Single price source, no circuit breaker or fallback strategy · default P2
- **What to look for**: failure of the only oracle freezes the whole protocol or uses a wrong price; no maximum per-update change limit; no handling when the feed is paused.
- **Also check**: A quorum of confirming sources computed as `(n + 1) / 2` is 0 when no secondary source is configured; require at least one confirmation and check that the primary and each confirming update come from different sources (Creek MoveBit XOR-15, https://www.movebit.xyz/reports/Creek-Audit-Report-2025-12-30.pdf). Mint, redeem or swap between basket assets at oracle prices with no fee: compare each feed's deviation threshold and heartbeat with the fee or spread, since a zero-fee path lets users deposit whichever asset the lagging feed overvalues, and do not mix market-price and exchange-rate feeds in one basket. Lending with a fixed LLTV and liquidation incentive: compare the largest single oracle step with the margin between LLTV and the incentive, or borrow before the step plus self-liquidation after it is profitable (Kelp C4 H-01, https://github.com/code-423n4/2023-11-kelp-findings/issues/584; Renzo C4 2024-04 M-14, https://github.com/code-423n4/2024-04-renzo-findings/issues/13; Morpho Blue Cantina 3.2.7).
- **How to confirm**: simulate the oracle reverting / returning extreme values and check whether liquidation, withdrawal, and repayment still work.
- **False positives**: the protocol explicitly chooses "pause on failure" and offers users a price-independent withdrawal path.
- **Fix**: primary/backup sources + deviation threshold; on feed anomalies pause only "risk-increasing" operations (borrowing, minting) and keep repayment and withdrawal available.
- **Source**: pashov/skills@eacfc09b solidity-auditor/economic-security-agent (break dependencies)

### D. Precision and rounding

### W3-17 Division before multiplication loses precision · default P2
- **What to look for**: `a / b * c`; a function returns an already truncated value that is then multiplied; per-second rate `rate / SECONDS_PER_YEAR` divided first; a supply or balance divided by `10**decimals` (truncated to whole tokens) and then passed on as a supply, LP amount or vault size; a price stored as `reserveA / reserveB` with no scaling factor, which truncates to 0 or to whole units. Sweep every `/` in scope and record, for each, what the result feeds.
- **How to confirm**: plug in small principals/small rates and compare the theoretical value with the on-chain result.
- **False positives**: the dividend is already scaled to high enough precision (RAY) and the error is provably bounded.
- **Fix**: `Math.mulDiv(a, c, b)`; use WAD/RAY fixed point consistently and divide only in the last step.
- **Source**: pashov/skills@eacfc09b solidity-auditor/math-precision-agent (amplify truncation)

### W3-18 Rounding direction favors the user · default P1
- **What to look for**: shares on deposit rounded up, assets on withdrawal rounded up, debt rounded down, fees rounded down.
- **Also check**: Check rounding per function and per conversion direction, not once per file or per library: a pair of converters (A→B and B→A, value→amount and amount→value) often shares one ratio type, and its inverse (`reverse()`, `1/ratio`, swapped numerator and denominator) can round the other way. Trace each output amount a user receives to the last division in its path and confirm that division rounds against the user, even when the forward direction was already checked (bench solana-4 OS-SCT-ADV-00). Local copies of an external protocol's math (debt shares, scaled balances) must round the way that protocol does: debt rounded down locally and repaid to a protocol that rounds up leaves the repay short and reverts (Notional Exponent Sherlock M-7, https://github.com/sherlock-audit/2025-06-notional-exponent-judging/issues/417). One quantity computed in two places must round the same way in both: a fee computed with `mulDivUp` but capped by a `mulDivDown` check at the same rate reverts on legitimate inputs, and `trackedTotal - convertToAssets(shares)` underflows when the conversion rounds above the tracked total (saturate, or keep both in one unit) (Karak C4 H-03, https://github.com/code-423n4/2024-07-karak-findings/issues/36; Rubicon Sherlock M-1, https://github.com/sherlock-audit/2024-02-rubicon-finance-judging/issues/51).
- **How to confirm**: repeat small deposit→withdraw or borrow→repay and check whether each round nets 1 wei or more and can be looped; for every swap or conversion, compute the exact rational result and compare with the output in both directions, with fees set to zero.
- **False positives**: the rounding error is fully absorbed by minimum amounts/fees and cannot be looped.
- **Fix**: principle "in favor of the protocol": deposit shares ↓, withdrawn assets ↓, shares required to withdraw ↑, debt ↑, fees ↑. `mulDiv(x, y, z, Math.Rounding.Ceil)`.
- **Source**: pashov/skills@eacfc09b solidity-auditor/math-precision-agent (wrong rounding); OpenZeppelin ERC4626 docs; bench solana-4 OS-SCT-ADV-00

### W3-19 Small amounts rounded to 0 (free ride or bypass) · default P2
- **What to look for**: fee `amount * fee / 10000` is 0 for small amounts; reward `reward * x / totalStaked` is 0 at large totals while the timestamp is still updated (rewards swallowed); shares are 0 but assets were transferred in.
- **Also check**: A dust sweep (a residual below a threshold moved to the treasury on withdraw) is a value path of its own: it needs the withdraw's health check, must clear the user's balance record, and must pass the amount in the unit the receiver expects (NAVI OtterSec OS-NVP-ADV-01 (https://github.com/naviprotocol/navi-smart-contracts/blob/main/audits/NAVI_Full_Audit_OtterSec_2025.pdf)). A tolerance guard (`is_zero_with_tolerance`) that lets a sub-threshold value pass must clamp it to zero before booking it, or reduce-only and withdraw-only modes leak (marginfi v2 Ackee M11).
- **How to confirm**: run every computation with 1 wei and 1 share as input.
- **False positives**: there is a minimum amount and it is large enough.
- **Fix**: `require(shares > 0)`; round fees up; accumulate rewards with high-precision `accRewardPerShare` (×1e18 or more) and keep the remainder.
- **Source**: pashov/skills@eacfc09b solidity-auditor/math-precision-agent (zero-round to steal)

### W3-20 Mixed token decimals / hard-coded 1e18 · default P1
- **What to look for**: USDC(6)/WBTC(8)/some 24-decimal tokens mixed with 18-decimal tokens in arithmetic; `18 - decimals` underflows when decimals>18; decimals assumed from the symbol (USDC), while same-named tokens have different decimals on different chains (e.g. USDC on BSC has 18).
- **Also check**: protocols that normalize amounts to an internal precision (9 or 18 decimals, a `b_token` precision) must convert back to the coin's native decimals exactly once on every outflow, including refunds of overpayment, excess returns, auction delivery and vault refunds: pair each `* PRECISION` with one `/ PRECISION` per path, and never divide an already-divided value (`value_per_unit`) again. Run those paths with a 6-decimal coin (MoveBit Navi LEND-14, Typus DUH-08, SuiPad VAT-04, https://github.com/movebit/Sampled-Audit-Reports/tree/main/reports).
- **How to confirm**: run deposits, withdrawals, and valuation with 6/8/18/24-decimal tokens.
- **False positives**: the allowlist contains only tokens whose decimals are asserted.
- **Fix**: normalize everything to WAD and handle >18:
  ```solidity
  d < 18 ? amt * 10**(18-d) : amt / 10**(d-18)
  ```
- **Source**: ECC@b38be6a7 skills/evm-token-decimals; pashov/skills@eacfc09b solidity-auditor/math-precision-agent

### W3-21 Intermediate overflow / narrow type truncation · default P2
- **What to look for**: `a*b` overflows in `a * b / c` (flash-loan-sized inputs); amounts stored as u128/u64 truncate at extreme values; intermediate overflow in `x << 64`. Underflow in the opposite direction counts too: `x - 1` or `supply - amount` under checked arithmetic reverts when `x == 0` (empty state, first operation), causing functional DoS (e.g. the pricing formula allows buying only 1 unit when `supply = 0`, or the first buy fails outright).
- **Also check**: Cumulative profit trackers decremented by losses (`totalProfit -= loss`) underflow when the loss exceeds recorded profit and brick withdrawals; cap with `min` or use signed PnL (pashov #94). `usize` is 32 bits on wasm32 targets (Soroban, ICP canisters, CosmWasm) but 64 bits on the test host: u64 offsets or counts cast to `usize` and then added can overflow on chain while host tests pass, and release builds wrap unless overflow checks are on (DFINITY Orbit Trail of Bits TOB-ORBIT-1, https://github.com/trailofbits/publications/blob/master/reviews/2025-09-dfinity-orbit-securityreview.pdf).
- **How to confirm**: plug in inputs on the order of `type(uint128).max`; plug first-operation combinations such as `supply = 0`, `amount > 1`, `amount = 0` into the pricing/share formulas one by one and check for reverts or abnormal results.
- **False positives**: the input range is strictly limited upstream; the deployment process guarantees the empty state never occurs.
- **Fix**: full-precision `mulDiv`; downcast with `SafeCast.toUint128(x)` (in Rust use `checked_*` / `try_into()?`); handle the `x == 0` branch separately for terms like `x - 1` in formulas.
- **Source**: pashov/skills@eacfc09b solidity-auditor/math-precision-agent (overflow intermediates / break downcasts); bench evm-1 M-08
