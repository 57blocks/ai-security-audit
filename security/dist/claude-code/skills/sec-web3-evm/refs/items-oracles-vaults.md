# sec-web3-evm items: oracles, ERC4626 and flash-loan callbacks

Part of [sec-web3-evm](../SKILL.md). Its "Read first" section and hard defaults apply to every item here.

### K. Oracles (EVM implementation)

### EVM-40 Chainlink price not fully validated · default P1
- **What to look for**: only `latestAnswer()` (deprecated) is used; `latestRoundData` without checking `answer > 0`, `updatedAt` freshness (per-feed heartbeat), `updatedAt != 0`; a global 1-hour heartbeat. `answeredInRound >= roundId` has no practical meaning after OCR and cannot replace the `updatedAt` check.
- **How to confirm**: mock an expired timestamp/0/negative value.
- **False positives**: a unified OracleLib already covers all checks.
- **Fix**:
  ```solidity
  (, int256 a,, uint256 updatedAt,) = feed.latestRoundData();
  require(a > 0 && updatedAt != 0 && block.timestamp - updatedAt <= heartbeat[feed], "stale");
  uint256 px = uint256(a) * 1e18 / 10 ** feed.decimals();
  ```
- **Principle**: the chain-agnostic rule is W3-12 (sec-web3-common); report one finding per root cause and cite both ids.
- **Source**: Chainlink Data Feeds docs; pashov/skills@eacfc09b x-ray/references/threats.md (Oracle latency)

### EVM-41 Chainlink min/max circuit-breaker prices not handled · default P1
- **What to look for**: the aggregator has `minAnswer/maxAnswer`, and when the price crashes the feed sticks at the floor (e.g. in the 2022 LUNA incident, collateral valued at the floor price was used to borrow heavily, harming protocols such as Venus).
- **How to confirm**: query the feed aggregator's min/max; simulate a price below the floor.
- **False positives**: the feed no longer uses min/max (some newer feeds); confirm per feed.
- **Fix**: configure a reasonable range per asset `require(a > minPx[feed] && a < maxPx[feed])`, and pause borrowing/minting for that asset when out of range.
- **Source**: Chainlink Data Feeds docs (Monitoring / risk)

### EVM-42 L2 Sequencer Uptime Feed not checked · default P1
- **What to look for**: Chainlink prices used on L2s such as Arbitrum/Optimism/Base without checking whether the sequencer is down and the grace period after recovery; prices freeze during downtime, and at the moment of recovery liquidations/borrows can happen at stale prices.
- **How to confirm**: check the price adapter deployed on the L2.
- **False positives**: deployed only on L1.
- **Fix**:
  ```solidity
  (, int256 status, uint256 startedAt,,) = sequencerFeed.latestRoundData();
  require(status == 0 && startedAt != 0, "seq down");
  require(block.timestamp - startedAt > GRACE_PERIOD, "grace"); // e.g. 3600
  ```
- **Source**: Chainlink L2 Sequencer Uptime Feeds docs

### EVM-43 Chainlink call reverting causes global DoS · default P2
- **What to look for**: when a feed is deprecated/access-restricted/the aggregator is switched, `latestRoundData` reverts, making all withdrawals and liquidations unavailable.
- **How to confirm**: mock the feed to revert.
- **False positives**: a fallback oracle and try/catch already exist.
- **Fix**: `try feed.latestRoundData() returns (...) { ... } catch { return _fallbackPrice(asset); }`; when the fallback fails, pause only risk-increasing operations (W3-16).
- **Source**: Chainlink Data Feeds docs; pashov/skills@eacfc09b solidity-auditor/economic-security-agent (break dependencies)

### EVM-44 Uniswap V3 `slot0` / V2 `getReserves` used as a price · default P1
- **What to look for**: `(uint160 sqrtPriceX96,,,,,,) = pool.slot0();` used for valuation, minting, liquidation, or computing minOut.
- **How to confirm**: within one transaction, move `slot0` with a large swap, then call the target function.
- **False positives**: used only for frontend display or as a deviation check against a TWAP.
- **Fix**: `(int24 tick,) = OracleLibrary.consult(pool, 1800); uint256 q = OracleLibrary.getQuoteAtTick(tick, baseAmt, base, quote);`
- **Principle**: the chain-agnostic rule is W3-11 (sec-web3-common); report one finding per root cause and cite both ids.
- **Source**: ECC@b38be6a7 skills/defi-amm-security (Oracle manipulation); pashov/skills@eacfc09b solidity-auditor/periphery-agent (single-block oracles)

### EVM-45 Uniswap V3 TWAP implementation pitfalls · default P2
- **What to look for**: negative tick averages not rounded toward negative infinity; pool observation cardinality of 1 (effectively no history); conversion errors such as `int56(uint56(secondsAgo))`; `observe` reverting due to insufficient history not handled.
- **How to confirm**: test with negative price ranges and new pools.
- **False positives**: uses the official `OracleLibrary.consult` (rounding already handled).
- **Fix**:
  ```solidity
  int24 t = int24(delta / int56(uint56(secs)));
  if (delta < 0 && (delta % int56(uint56(secs)) != 0)) t--;
  ```
  Call `pool.increaseObservationCardinalityNext(n)` before launch.
- **Principle**: the chain-agnostic rule is W3-13 (sec-web3-common); report one finding per root cause and cite both ids.
- **Source**: Uniswap V3 OracleLibrary; ECC@b38be6a7 skills/defi-amm-security (TWAP example)

### L. ERC4626

### EVM-46 ERC4626 share inflation (first deposit/donation) · default P1
- **What to look for**: hand-written `convertToShares` without a virtual offset; OZ implementation without overriding `_decimalsOffset()`; `totalAssets()` returns `asset.balanceOf(this)`.
- **How to confirm**: PoC: attacker `deposit(1)` → `asset.transfer(vault, 1e22)` → victim `deposit(1e22)` gets 0 shares → attacker `redeem`.
- **False positives**: the protocol made a dead-share initial deposit at deployment, and `_decimalsOffset() >= 3`.
- **Fix**:
  ```solidity
  function _decimalsOffset() internal pure override returns (uint8) { return 6; }
  ```
  Also `require(shares > 0)`, and the router layer provides `minShares`.
- **Principle**: the chain-agnostic rule is W3-22 (sec-web3-common); report one finding per root cause and cite both ids.
- **Source**: OpenZeppelin ERC4626 docs (inflation attack); pashov/skills@eacfc09b solidity-auditor/math-precision-agent (inflate share prices)

### EVM-47 ERC4626 spec deviations · default P2
- **What to look for**: `previewDeposit/previewMint/previewWithdraw/previewRedeem` rounding directions that do not match the EIP (mint/withdraw round up); `maxDeposit/maxWithdraw` not reflecting pauses/caps (the spec requires returning the truly executable value); `preview*` not including fees.
  - The underlying limit function called inside `max*` is not the same one the execution path actually calls (reads the underlying vault's `maxDeposit`, but execution calls `mint`); `max*` does not include pending state (accrued unminted fee shares, pending rewards, queued withdrawals, see W3-61) or the local supply cap.
  - Estimating `maxWithdraw` with `convertToAssets(maxRedeem(user))`: the spec allows `convertTo*` to ignore fees and slippage; use `previewRedeem` instead.
  - When withdrawals from the underlying yield source are lossy (losses, fees, delivering less due to insufficient liquidity), `maxWithdraw`/`previewWithdraw` still return book values, and actual execution reverts or delivers less.
- **Also check**: `convertToShares`/`convertToAssets` must not depend on `msg.sender` (per-user fees, allowlists); EIP-4626 requires them to be caller-independent (pashov #33).
- **How to confirm**: call `deposit(maxDeposit(user))`, `mint(maxMint(user))`, `withdraw(maxWithdraw(user))`, `redeem(maxRedeem(user))` and check for reverts when the cap is nearly full, when fees are pending, and when the underlying vault charges fees or loses; compare preview with the share/asset amounts of actual execution.
- **False positives**: the documentation explicitly states the deviation and there are no integrators. A README saying only "fee-charging/lossy vaults are not supported" does not count: it does not say that `convertTo*` will be treated as an executable limit, and the spec itself allows `convertTo*` to deviate from actual execution values.
- **Fix**: inherit OZ ERC4626 and override only the `_deposit/_withdraw` hooks; `max*` returns 0 when paused.
- **Source**: EIP-4626; pashov/skills@eacfc09b solidity-auditor/economic-security-agent (break ERC compliance); bench evm-2 M-02, M-03

### EVM-122 Shares or price computed after the caller's own deposit is already counted · default P1
- **What to look for**: the EVM forms of sec-web3-common W3-115 "Shares or price computed from state that already includes the caller's deposit": a custom `deposit`/`mint` (or an override of OZ ERC4626 `deposit` instead of `_deposit`) that runs `safeTransferFrom`, a strategy/external-vault deposit, a veNFT `create_lock`/`deposit_for`/`increase_amount`/`merge` or a staking call before `previewDeposit`/`convertToShares`/`totalAssets()`, where `totalAssets()` reads `balanceOf(address(this))`, the locked/staked balance or the external vault position; payable deposits whose `totalAssets()` uses `address(this).balance`, which already includes `msg.value` at entry; `_deposit` hooks (`afterDeposit`) that move funds before a share calculation in the same call; the mirror cases on exit: assets removed before the price is read lower assets per share (a fixed-share redeem pays less, a fixed-asset withdraw burns more shares), while shares burned before pricing against an unchanged balance overpay the redeemer.
- **How to confirm**: trace each mint/redeem path statement by statement and mark where the asset balance changes and where `totalAssets()`/`totalSupply()` is read; Foundry test with an existing 1:1 vault: a second equal deposit must receive the same number of shares (Hybra: 50 instead of 100).
- **False positives**: shares computed from values snapshotted before any transfer (OZ ERC4626 `deposit` → `previewDeposit` → `_deposit`); `totalAssets()` subtracts the in-flight amount (`balance - msg.value`) explicitly.
- **Fix**: for ERC-20, lock or stake deposits, read `totalAssets()` and `totalSupply()` (or compute shares) first, then move the assets, then mint. For payable deposits, ordering does not help because `msg.value` is already in `address(this).balance` on entry: price against `address(this).balance - msg.value` (or an internal accounting total that excludes the in-flight deposit).
- **Source**: Hybra Finance (Code4rena 2025-10) H-01 https://code4rena.com/reports/2025-10-hybra-finance#h-01-assets-deposited-before-calculating-shares-amount-to-mint-will-cause-users-to-mint-less-shares
