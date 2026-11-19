# sec-web3-common items: lending and liquidation, governance, orders and auctions

Part of [sec-web3-common](../SKILL.md). Its "Read first" section and hard defaults apply to every item here.

### Q. Lending and liquidation

### W3-73 Liquidation math edge cases: extreme drops, inconsistent discounts, repeat/partial/self-liquidation · default P1 (P0 when it lets a liquidator seize more than the debt warrants)
- **What to look for**: `collateralToSeize = debt * (1+bonus) / price` exceeding the position's collateral (reverts → unliquidatable bad debt); discount/bonus applied in one path (seize) but not in another (debt repaid, bad-debt write-off); position not marked/updated so it can be liquidated again beyond close factor; partial liquidation leaving health lower than before (liquidator picks the best collateral); self-liquidation from a second address capturing the bonus profitably.
- **Also check**: While a liquidation or auction is open, block the user's own position changes, or a repay or withdraw after creation makes the auction unfillable until it decays to almost nothing; test the boundary where liabilities equal collateral; a zero-amount leg must not revert the whole liquidation; cap the bonus below 100% (Blend v2 Certora H-02, C4 QA-05; Slender Certora C-2, H-1). Check the order of repay and seize: if the repayment is taken before the seize amount is clamped to the borrower's collateral and is not scaled down when the clamp applies, the liquidator overpays, and a borrower who moves collateral between the liquidator's preview and execution makes them overpay (Peridot Halborn HAL-07, bench soroban-3). A lock or flag the borrower can set on their own position (lock obligation, a liquidation lock, a pending request) must not block liquidation, or a liquidatable account locks itself for free (Creek MoveBit OBL-2, https://www.movebit.xyz/reports/Creek-Audit-Report-2025-12-30.pdf). A dust partial liquidation must not close or reset the liquidation window while the position is still unhealthy, forcing the next liquidator to reopen it and wait out the grace period again (Cap Sherlock M-1, https://github.com/sherlock-audit/2025-07-cap-judging/issues/145).
- **How to confirm**: price drop to 5% of entry and liquidate; compare health before/after a partial liquidation; liquidate twice in one block; self-liquidate and compute profit.
- **False positives**: seize capped at collateral with bad debt socialized; post-liquidation health must improve; bonus below the cost of being liquidatable.
- **Fix**: `seize = min(seize, collateral)`, record residual bad debt; single function for discounted value; `require(healthAfter > healthBefore || debt == 0)`.
- **Source**: pashov/skills@749903d attack-vectors #40, #81, #199, #234, #239 (MIT)

### W3-74 Health checks on incomplete debt or intermediate state; no LTV–liquidation buffer · default P1
- **What to look for**: health/LTV computed from principal without accrued interest (or before `accrue()`); max borrow LTV equal to liquidation threshold (positions born liquidatable, especially with origination fees); multi-step user flows (repay then withdraw) checked on intermediate state or split across txs so a bot liquidates in between.
- **Also check**: Batch entry points that run a list of actions (supply, borrow, withdraw, repay) in one call: decide for each invariant whether it must hold after every action or only at the end, and confirm caps and health are checked on the final state, not on a mid-batch snapshot. A cap checked right after a borrow can be bypassed by supply then borrow then withdraw, and a utilization check placed between a flash borrow and its repay blocks valid use (Blend v2 C4 M-14 and M-02, bench soroban-2). Perps: health, leverage and ADL ranking use effective margin (margin + unrealized PnL - pending funding) and the stored leverage, not raw margin (Bluefin Pro OtterSec OS-FDX-ADV-03, ADV-05, https://github.com/fireflyprotocol/bluefin-pro-contracts-public/blob/main/audits/bluefin_firefly_dex_audit_final.pdf); funding and entry-price bookkeeping is in proto-perps-derivatives.md. Bracketed start/end pairs (order execution, flash loans) take the start health snapshot after any refresh or accrue step that may run in between, and enforce that order (on Solana by instruction introspection, SOL-28) (marginfi v2 Ackee M13, https://github.com/mrgnlabs/marginfi-v2/blob/main/audits/June_03_2026_ackee_fullAudit.pdf).
- **How to confirm**: accrue interest for a long period and compare health with true debt; borrow at max LTV and check immediate liquidatability; trace health checks in composite functions.
- **False positives**: `getDebt()` includes interest and accrual runs first; meaningful buffer (e.g. 80% vs 85%); composite ops atomic with a final-state check.
- **Fix**: accrue then check; enforce `maxLTV < liqThreshold - buffer`; check health once on the final state.
- **Source**: pashov/skills@749903d attack-vectors #59, #167, #172 (MIT)

### W3-75 Terminal/emergency state transitions skip settlement and cleanup · default P1
- **What to look for**: moving an entity to a terminal state (repaid, liquidated, killed gauge, deprecated market, emergency mode, auction with no bids) before settling what it owes or is owed: interest not settled before `Repaid` (accrual skips repaid loans), liquidated positions still in reward distribution or with stale `rewardDebt`, killed gauges blocking claims of already accrued rewards, emergency withdrawal leaving staking/reward/queue records orphaned or accrual continuing during pause, no-bid auctions leaving collateral escrowed with no path back.
- **Also check**: Two-sided flows (request then off-chain fulfilment, request-to-mint or redeem, cross-chain approve then execute, auction created then filled) need a timeout with cancel or refund, and the escrowed lot must stay backed: a withdrawal after an auction is created can leave it unfillable and undeletable, blocking new auctions (Matrixdock XAUm RV A3; Blend v2 C4 M-03, M-09, bench soroban-2). "Settlement" covers every accumulator the entity carries, not only fees: global reward indexes, per-user reward debt, interest and borrow indexes, fee accruals, emissions and vesting schedules. Each must be accrued up to the transition before kill, migrate, deprecate or pause flips the flag, and the per-user accrual path must still run afterwards; see W3-104 (bench solana-3 3.1.7, 3.1.8). Partial settlement (partial liquidation, partial fill, prorated funding) must carry the unsettled remainder forward; overwriting the stored obligation with the prorated slice forgives the rest (Bluefin Pro OtterSec OS-FDX-ADV-10, https://github.com/fireflyprotocol/bluefin-pro-contracts-public/blob/main/audits/bluefin_firefly_dex_audit_final.pdf). In escrowed request-then-execute flows, execution debits the escrow holder (usually the contract), not the requester, and burns or moves exactly the escrowed amount; test request to execute with a real token, not mocks (Spiko Halborn HAL-01, https://www.halborn.com/audits/spiko/stellar-contracts-879885). Finalisation and payout wait until every compliance, grace or challenge window has closed, or pending entitlements are forfeited (GrantPicks Veridise V-GRP-VUL-005, https://veridise.com/wp-content/uploads/2025/06/VAR-Potlock-250113-GrantPicks-V3.pdf).
- **How to confirm**: for each status enum/flag, list transitions and check settlement and cleanup happen before the flag flips; exercise every terminal state and try to claim/withdraw/re-auction.
- **False positives**: settlement modifier runs on every transition; claims remain open for pre-terminal balances.
- **Fix**: `_settle(id)` before every status change; terminal states keep claim paths open; emergency exits clear associated records atomically.
- **Source**: pashov/skills@749903d attack-vectors #11, #22, #132, #151, #233 (MIT); bench solana-3 3.1.8

### W3-104 Terminal or paused states do not settle every accumulator · default P1
- **What to look for**: list every accumulator the protocol keeps (global reward-per-share index, per-user reward debt, interest or borrow index, protocol and manager fees, emissions, vesting, funding) and every status change (kill, migrate, deprecate, pause, unpause, freeze a market, end an epoch). Bugs: the flag flips before the global index is accrued, so rewards for the elapsed period stay unallocated and stuck; the per-user accrue or claim path is gated on the active status, so users who had not accrued before the change lose what they earned; interest or fees keep accruing while users cannot repay or exit (pause), or stop and then backfill on unpause.
- **Chain specifics**: EVM: `kill()` without `updatePool()`. Solana: a kill or migration instruction that does not accrue the reward account first, and an accrue instruction that requires the initialized status (SOL-67). Soroban: a pause flag that blocks `claim` while interest uses ledger time across the pause.
- **How to confirm**: for each accumulator, build a table of status transitions and check the accrue call happens before each one and stays callable after; pause for a period, unpause and compare debts and rewards with the intended policy.
- **False positives**: every transition goes through one function that accrues all accumulators first; the policy for paused periods is documented and implemented on both accrual and claim.
- **Fix**: accrue every global accumulator inside each status-change function; keep per-user accrual and claim callable in terminal states; freeze or deliberately continue time-based accrual during pause and apply the same rule to both sides.
- **Source**: bench solana-3 3.1.7, 3.1.8; sanbir/solana-auditor-skills@e501915 solana-auditor/references/attack-vectors/attack-vectors-4.md V100; W3-24, W3-75

### W3-105 Parent object closed while children still reference it · default P2
- **What to look for**: a pool, market, vault, config, gauge or collection that can be closed, deleted or deregistered while positions, orders, tickets, sub-accounts, reward records or escrows still point to it. The children become orphaned (cannot be withdrawn, settled or closed, rent or deposits stuck), or a new parent recreated at the same address or id inherits them with different parameters.
- **Chain specifics**: EVM: `delete markets[id]` while positions keep `marketId`. Solana: closing a parent account while child PDAs derived from its key still exist; a recreated parent at the same PDA adopts them (SOL-18). Soroban: removing a parent entry while child entries keyed by its id remain.
- **How to confirm**: create a child, close the parent, then try to withdraw, settle or close the child; recreate the parent and check whether the child is accepted with the new parameters.
- **False positives**: the parent keeps a live child counter and closing requires it to be zero; children carry a parent version or nonce that a recreated parent does not match.
- **Fix**: count children and block close until the count is zero, or provide an exit for orphaned children; include a parent generation or nonce in child records and check it.
- **Source**: sanbir/solana-auditor-skills@e501915 solana-auditor/references/attack-vectors/attack-vectors-5.md V103

### R. Governance and epochs

### W3-76 Epoch/period advancement and distribution ordering · default P2
- **What to look for**: epochs advanced only on user interaction, so after idle periods the next call applies rates/weights/rewards of the wrong epoch or skips epochs; `distribute()` reading balances before `updatePeriod()` mints the current emission (rewards arrive one cycle late or are misattributed); catch-up loops unbounded.
- **Also check**: Caller-supplied epoch or period arguments are bounded to the current one; a per-epoch snapshot can be created only inside its epoch from that epoch's state; entities registered after a snapshot fixed its counts must not enter it or take another entity's slot (Jito Tip Router Offside Labs 4.2, 4.10, https://github.com/jito-foundation/jito-tip-router/blob/master/security_audits/offside.pdf).
- **How to confirm**: skip several epochs without interaction then call; compare per-epoch distributions with expected; call distribute before/after update in the same block.
- **False positives**: keeper advances epochs; bounded catch-up loop processes each skipped epoch; update called inside distribute.
- **Fix**: process each elapsed epoch in order (bounded); call `updatePeriod()` at the start of `distribute()`.
- **Source**: pashov/skills@749903d attack-vectors #125, #201 (MIT)

### W3-77 Governance thresholds and preconditions computed from live, manipulable state · default P1
- **What to look for**: quorum `= totalSupply() * bps` read at vote/execute time (mint/burn after proposal creation changes the bar); proposal thresholds from current balances; parameter-update preconditions depending on TVL/liquidity/utilization that an attacker can push to block critical changes (or to enable them).
- **Also check**: Quorum must come from checkpointed supply at the proposal's snapshot, and any quorum override must be used by the snapshot read as well (OZ stellar-contracts v0.7 M-04). When votes allocate funds, one vote per address is no limit: addresses are free in open rounds, and a whitelisted voter can still submit several ballots for the same pair. Cap weight per voter across all ballots of the round and require identity or stake in open rounds (GrantPicks Veridise V-GRP-VUL-002, https://veridise.com/wp-content/uploads/2025/06/VAR-Potlock-250113-GrantPicks-V3.pdf).
- **How to confirm**: create a proposal, change supply/TVL, and check whether quorum or the precondition flips.
- **False positives**: quorum and power snapshotted at proposal creation (`quorum(timepoint)`); absolute thresholds; emergency override.
- **Fix**: snapshot at proposal creation; use time-weighted or absolute thresholds.
- **Source**: pashov/skills@749903d attack-vectors #49, #78 (MIT); OpenZeppelin Governor `GovernorVotesQuorumFraction`

### W3-78 Governance/timelock timing checks wrong · default P0 (P1 when execution still needs a privileged executor)
- **What to look for**: `execute` checks quorum/majority but not `now >= voteEnd` (proposal executes as soon as quorum is reached); timelock `eta` computed from deployment or from a global `lastQueued` instead of each action's queue time; delay changeable without delay; cancel/veto not possible after early execution.
- **Also check**: Reject a zero voting or grace period; state where the protocol uses block or ledger counts and where wall-clock time, because block time drifts; any expiring storage that holds proposal or supply snapshots must outlive vote + grace + timelock; token holders must be able to remove a malicious council, and upgrade proposals should be limited to the role meant to run them (Soroban Governor OtterSec OS-SGR-ADV-02, ADV-03; soroban-governor b616d59, d0a9387).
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
