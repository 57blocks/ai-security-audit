# sec-web3-common items: lending and liquidation, governance, orders and auctions

Part of [sec-web3-common](../SKILL.md). Its "Read first" section and hard defaults apply to every item here.

### Q. Lending and liquidation

### W3-73 Liquidation math edge cases: extreme drops, inconsistent discounts, repeat/partial/self-liquidation · default P1 (P0 when it lets a liquidator seize more than the debt warrants)
- **What to look for**: `collateralToSeize = debt * (1+bonus) / price` exceeding the position's collateral (reverts → unliquidatable bad debt); discount/bonus applied in one path (seize) but not in another (debt repaid, bad-debt write-off); position not marked/updated so it can be liquidated again beyond close factor; partial liquidation leaving health lower than before (liquidator picks the best collateral); self-liquidation from a second address capturing the bonus profitably.
- **How to confirm**: price drop to 5% of entry and liquidate; compare health before/after a partial liquidation; liquidate twice in one block; self-liquidate and compute profit.
- **False positives**: seize capped at collateral with bad debt socialized; post-liquidation health must improve; bonus below the cost of being liquidatable.
- **Fix**: `seize = min(seize, collateral)`, record residual bad debt; single function for discounted value; `require(healthAfter > healthBefore || debt == 0)`.
- **Source**: pashov/skills@749903d attack-vectors #40, #81, #199, #234, #239 (MIT)

### W3-74 Health checks on incomplete debt or intermediate state; no LTV–liquidation buffer · default P1
- **What to look for**: health/LTV computed from principal without accrued interest (or before `accrue()`); max borrow LTV equal to liquidation threshold (positions born liquidatable, especially with origination fees); multi-step user flows (repay then withdraw) checked on intermediate state or split across txs so a bot liquidates in between.
- **How to confirm**: accrue interest for a long period and compare health with true debt; borrow at max LTV and check immediate liquidatability; trace health checks in composite functions.
- **False positives**: `getDebt()` includes interest and accrual runs first; meaningful buffer (e.g. 80% vs 85%); composite ops atomic with a final-state check.
- **Fix**: accrue then check; enforce `maxLTV < liqThreshold - buffer`; check health once on the final state.
- **Source**: pashov/skills@749903d attack-vectors #59, #167, #172 (MIT)

### W3-75 Terminal/emergency state transitions skip settlement and cleanup · default P1
- **What to look for**: moving an entity to a terminal state (repaid, liquidated, killed gauge, deprecated market, emergency mode, auction with no bids) before settling what it owes or is owed: interest not settled before `Repaid` (accrual skips repaid loans), liquidated positions still in reward distribution or with stale `rewardDebt`, killed gauges blocking claims of already accrued rewards, emergency withdrawal leaving staking/reward/queue records orphaned or accrual continuing during pause, no-bid auctions leaving collateral escrowed with no path back.
- **How to confirm**: for each status enum/flag, list transitions and check settlement and cleanup happen before the flag flips; exercise every terminal state and try to claim/withdraw/re-auction.
- **False positives**: settlement modifier runs on every transition; claims remain open for pre-terminal balances.
- **Fix**: `_settle(id)` before every status change; terminal states keep claim paths open; emergency exits clear associated records atomically.
- **Source**: pashov/skills@749903d attack-vectors #11, #22, #132, #151, #233 (MIT)

### R. Governance and epochs

### W3-76 Epoch/period advancement and distribution ordering · default P2
- **What to look for**: epochs advanced only on user interaction, so after idle periods the next call applies rates/weights/rewards of the wrong epoch or skips epochs; `distribute()` reading balances before `updatePeriod()` mints the current emission (rewards arrive one cycle late or are misattributed); catch-up loops unbounded.
- **How to confirm**: skip several epochs without interaction then call; compare per-epoch distributions with expected; call distribute before/after update in the same block.
- **False positives**: keeper advances epochs; bounded catch-up loop processes each skipped epoch; update called inside distribute.
- **Fix**: process each elapsed epoch in order (bounded); call `updatePeriod()` at the start of `distribute()`.
- **Source**: pashov/skills@749903d attack-vectors #125, #201 (MIT)

### W3-77 Governance thresholds and preconditions computed from live, manipulable state · default P1
- **What to look for**: quorum `= totalSupply() * bps` read at vote/execute time (mint/burn after proposal creation changes the bar); proposal thresholds from current balances; parameter-update preconditions depending on TVL/liquidity/utilization that an attacker can push to block critical changes (or to enable them).
- **How to confirm**: create a proposal, change supply/TVL, and check whether quorum or the precondition flips.
- **False positives**: quorum and power snapshotted at proposal creation (`quorum(timepoint)`); absolute thresholds; emergency override.
- **Fix**: snapshot at proposal creation; use time-weighted or absolute thresholds.
- **Source**: pashov/skills@749903d attack-vectors #49, #78 (MIT); OpenZeppelin Governor `GovernorVotesQuorumFraction`

### W3-78 Governance/timelock timing checks wrong · default P0 (P1 when execution still needs a privileged executor)
- **What to look for**: `execute` checks quorum/majority but not `now >= voteEnd` (proposal executes as soon as quorum is reached); timelock `eta` computed from deployment or from a global `lastQueued` instead of each action's queue time; delay changeable without delay; cancel/veto not possible after early execution.
- **How to confirm**: reach quorum mid-vote and call execute; queue an action long after deployment and try executing immediately.
- **False positives**: OZ Governor state machine (`Succeeded` only after deadline) + `TimelockController`.
- **Fix**: `require(block.timestamp > p.voteEnd && state(id) == Succeeded)`; `eta = block.timestamp + delay` at queue.
- **Source**: pashov/skills@749903d attack-vectors #235, #236 (MIT)

### W3-79 Vote delegation and checkpoint bookkeeping errors · default P1
- **What to look for**: self-delegation adding delegated votes without removing direct voting power (double count); delegating to the zero address making later transfers revert (checkpoint underflow) or burning votes; multiple checkpoint writes in the same block/timestamp pushing new entries instead of overwriting (binary search returns a partial value) or overwriting the wrong one; custom `_moveVotingPower` not called on mint/burn/transfer.
- **How to confirm**: self-delegate then compare `getVotes` with balance; delegate to zero then transfer; several delegate/transfer ops in one block, then query past votes.
- **False positives**: unmodified OZ `Votes`/`ERC20Votes`.
- **Fix**: use OZ Votes; if custom, `if (ckpt.last.time == now) ckpt.last.value = v else push`.
- **Source**: pashov/skills@749903d attack-vectors #108, #176, #195 (MIT)

### W3-94 Governance proposal mechanics: id collisions, cancel DoS, execution gas, quorum at execution · default P2 (P1 when a proposal can be blocked forever or executed without quorum)
- **What to look for**: proposal ids derived from content only (`hash(targets, values, calldatas, descriptionHash)`) so an attacker front-runs the same proposal to own it or to make the real one revert; proposer-cancellable proposals where the proposer role is cheap to obtain; execution with unbounded gas or a single reverting action that blocks the whole proposal; quorum or vote success checked at queue time but not at execution after supply changes; flash-loanable or freshly delegated votes counted (snapshot at the current block).
- **How to confirm**: submit the same proposal from two accounts; cancel another account's proposal; execute after minting or burning supply; vote with tokens delegated in the same block as the snapshot.
- **False positives**: OZ Governor with `proposer` in the id (or description suffix `#proposer=`), voting power at `proposalSnapshot` in the past, and per-action failure handled.
- **Fix**: include the proposer in the id; snapshot votes at a past block; check state at execution; bound execution gas or allow per-action retries.
- **Source**: OWASP SCSVS S1.3.A4 (link only); OWASP SCWE-100, SCWE-136 (link only); OpenZeppelin Governor docs

### S. Orders, perps and auctions

### W3-80 Orders settled with oracle prices not strictly after the order · default P1
- **What to look for**: request/commit (keeper or pull-oracle) designs where an order executes with a price published at or before order creation, the last valid price when the requested version expired, or a price the user chooses among several valid updates; users watching pending push-oracle updates in the mempool and trading at the stale price before the update lands.
- **How to confirm**: create an order, then execute with a price whose `publishTime <= order.timestamp`; let the request expire and check what price is assigned; submit two valid Pyth updates and pick the favourable one.
- **False positives**: `require(price.publishTime > order.createdAt && publishTime <= order.createdAt + maxDelay)`; expired requests cancel.
- **Fix**: bind each order to the first price after creation within a window; cancel on expiry.
- **Source**: pashov/skills@749903d attack-vectors #109, #142 (MIT); Pyth docs (pull integration best practices)

### W3-81 Funding/mark price from a single trade or own book · default P1
- **What to look for**: perp funding rate or mark price derived from the last trade price, own orderbook mid, or a single block; a self-trade at an extreme price moves funding/marks for all positions.
- **How to confirm**: self-trade at an extreme price and recompute funding/PnL of an opposing position.
- **False positives**: mark from external oracle or TWAP/EMA; funding capped per period.
- **Fix**: mark = clamp(EMA/TWAP, oracle ± band); cap funding.
- **Source**: pashov/skills@749903d attack-vectors #21 (MIT)

### W3-82 Self-matched orders farm incentives or bypass fees · default P2
- **What to look for**: matching that allows `maker == taker` (or the same beneficial owner via two addresses) while rewarding volume, rebating fees, or charging royalties only to third parties.
- **How to confirm**: fill your own order and compute rewards minus fees.
- **False positives**: incentives not volume-based; `require(maker != taker)` plus fee ≥ reward.
- **Fix**: `require(maker != taker)`; make volume rewards net of fees or time-weighted.
- **Source**: pashov/skills@749903d attack-vectors #89 (MIT)

### W3-91 Fixed-end auctions sniped in the final block · default P3 (P2 when the auction disposes of liquidation collateral)
- **What to look for**: English auctions with a hard `endTime` and no extension; a block producer or a bot with priority bids last and censors/out-bids competitors.
- **How to confirm**: check end condition and extension logic.
- **False positives**: anti-snipe extension, sealed-bid, Dutch or batch clearing.
- **Fix**: extend `endTime` by N minutes on late bids, or use Dutch/batch auctions.
- **Source**: pashov/skills@749903d attack-vectors #15 (MIT)
