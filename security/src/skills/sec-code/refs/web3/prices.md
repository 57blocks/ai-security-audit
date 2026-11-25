# Card web3/prices: oracles, swaps, slippage and deadlines

**Use when** the code reads a price or exchange rate (collateral value, liquidation, minting against collateral, share price of another protocol, reward conversion), or executes a swap, add or remove liquidity, or any trade whose output depends on market state.

## Requirements
Pick the ones this code needs and write them as task requirements.

1. **Never value assets from a spot price or reserve ratio.** No pool reserves, current pool price or `balanceOf` ratio as the oracle for lending, minting or liquidation; use an external feed or a long-window TWAP of a deep pool. (W3-11)
2. **Validate every feed read.** Reject a non-positive answer, an answer at the feed's min or max bound, an update older than that feed's heartbeat, an update in the future, and an incomplete round; on L2s also check the sequencer is up and past its grace period. Revert rather than use a fallback of zero. (W3-12)
3. **Apply both token decimals and feed decimals.** Read the feed's decimals and the token's decimals when the asset is listed; convert to one internal precision; never assume 8 or 18. (W3-14, W3-20)
4. **TWAPs have a long enough window on a deep pool.** Choose a window of at least tens of minutes, use only pools whose liquidity makes moving the price for that long expensive, and cross-check against a second source. (W3-13)
5. **Derivative and wrapped assets have their own price.** Price a staked, wrapped or LP token with its own market price or exchange rate × underlying price, capped; never 1:1 with the underlying. (W3-15, W3-101)
6. **Plan for a bad feed.** Have a deviation check against a second source or a circuit breaker; when the feed fails, pause risk-increasing actions only and keep repay and withdraw open. (W3-16, W3-41)
7. **The user supplies the minimum output and the deadline.** Every swap, liquidity change and exit that trades takes `minOut` (or `maxIn`) and `deadline` as arguments, checks them, and never hard-codes zero or `type(max)` internally. A caller who passes `0` gets no slippage protection by their own choice; that is allowed unless the interface says otherwise. (W3-33, W3-34)
8. **Do not compute slippage on chain from the current price.** A minimum derived from the same pool's current quote protects nothing; for automated or keeper paths derive the bound from the oracle price × (1 − max slippage). (W3-35, W3-37)
9. **Terms the taker accepted cannot change under them.** When a maker or admin can edit price or fee, the taker passes the expected bounds or version. (W3-98)

## Template
```text
list_asset(token, feed, heartbeat, min_answer, max_answer) requires PARAMS:
  feeds[token] = {feed, heartbeat, feed.decimals(), token.decimals(), min_answer, max_answer}   # 3

price_wad(token):
  check_sequencer_up_and_past_grace()                          # 2 (L2)
  (round, answer, updated_at, answered_in) = feed.latest()
  require(min_answer < answer < max_answer)                     # 2
  require(updated_at != 0 and updated_at <= now and now - updated_at <= heartbeat)   # 2
  require(answered_in >= round)
  return answer scaled from feed_decimals to 18                 # 3

value_wad(token, amount) = mul_div(amount, price_wad(token), 10 ** token_decimals)  # 3

swap(in, out, amount_in, min_out, deadline):
  require(now <= deadline); require(min_out > 0)               # 7
  got = router.swap(in, out, amount_in, min_out)  (measured delta, see external-calls)
  require(got >= min_out)

keeper_swap(amount):  min_out = oracle_value(amount) * (BPS - MAX_SLIPPAGE_BPS) / BPS   # 8
```

## Wrong vs right
```solidity
// Wrong: spot price from reserves, unchecked feed, no slippage bound, deadline = now
(uint112 r0, uint112 r1,) = pair.getReserves();
uint256 price = uint256(r1) * 1e18 / r0;
(, int256 answer,,,) = feed.latestRoundData();
router.swapExactTokensForTokens(amountIn, 0, path, address(this), block.timestamp);

// Right
(uint80 id, int256 answer,, uint256 updatedAt, uint80 answeredIn) = feed.latestRoundData();
if (answer <= minAnswer || answer >= maxAnswer) revert InvalidPrice(answer);
if (updatedAt == 0 || block.timestamp - updatedAt > heartbeat || answeredIn < id) revert StalePrice(updatedAt);
uint256 value = Math.mulDiv(toWad(uint256(answer), feedDecimals), amount, 10 ** tokenDecimals); // toWad scales up or down: 0 and >18 decimals work
router.swapExactTokensForTokens(amountIn, minOutFromUser, path, msg.sender, deadlineFromUser);
```

## Negative tests to write
- Feed returns 0, a negative answer, a stale `updatedAt`, a future `updatedAt` → the price read reverts.
- Feed answer equal to its aggregator's `minAnswer` or `maxAnswer` (Chainlink: `feed.aggregator().minAnswer()`; or the bounds stored at listing) → treated as no price: the backup is used or the read reverts. The bound is a clamped value during a crash, not the market price. (EVM-41)
- Primary feed call reverts → the backup is used (the read is in `try/catch`); the backup's answer goes through the same staleness, positivity and bound checks.
- On an L2: sequencer down, and sequencer just restarted inside the grace period → reverts.
- Assets with 6 and 18 decimals and feeds with 8 and 18 decimals → value of one whole token is correct for each pair.
- A flash-loan-sized trade on the pool before the call → the computed collateral value does not move.
- Swap with `minOut` above the achievable output → reverts; with an expired deadline → reverts. The contract itself never passes `0` or `type(uint256).max` as the bound on a path where a user is trading.
- Feed reverts or is stale → repay and withdraw still succeed; borrow and mint revert.

Chain specifics (Chainlink `latestRoundData`, sequencer uptime feed, Uniswap TWAP): [evm/fw-solidity.md](../evm/fw-solidity.md), section "prices".
