---
paths:
  - "**/*.sol"
  - "**/*.vy"
  - "**/foundry.toml"
  - "**/hardhat.config.*"
---
# 57blocks trigger table: EVM contracts
When what you are building matches a signal, do the must-do.

| Signal | Must-do | Ref |
|---|---|---|
| A setter changes a rate, fee or parameter that accrues over time | Accrue or settle at the old value up to now, then write the new one | W3-24 · web3/access-lifecycle#8 |
| Tokens or ETH go to someone other than the caller (lender, borrower refund, outbid bidder, fee recipient) | Record what they are owed and let them withdraw, or fall back to a claimable credit when the push fails; a reverting or blocklisted recipient must not block repay, liquidation or settlement | W3-39, W3-41 · web3/external-calls#8 |
| Pause switch on a pool, vault or staking contract | Pause only risk-increasing actions; withdraw, repay, top-up and claim stay open | W3-49 · web3/access-lifecycle#7 |
| Reward stream with a per-share accumulator | Scale so a 6-decimal reward over a large 18-decimal stake never rounds to zero per update (1e27 or the project constant); handle time when nothing is staked so those rewards are re-streamed or recoverable | W3-17, W3-24, W3-19 · web3/accounting#13 |
| Reading a Chainlink feed | Reject answer <= 0, stale per that feed's heartbeat, or at the aggregator's minAnswer/maxAnswer; on L2 check the sequencer feed and grace period | EVM-41, EVM-42, W3-12 · web3/prices#2 |
| Tokens of any decimals are listed or compared | Read token and feed decimals and scale both up and down (0 and >18 work); never hard-code 1e18 or 8 | W3-20, W3-14 · web3/accounting#12 |
| Swap or liquidity change for a user | minOut and deadline come from the user and are enforced; nothing internal passes 0 or block.timestamp | W3-33, W3-34 · web3/prices#7 |
| A maker or admin can change price or fee of something takers fill later | The taker passes the expected price/fee bound that the fill enforces | W3-98 · web3/prices#9 |
| Lending health check | Borrow LTV strictly below the liquidation threshold | W3-74, W3-73 |
| Chainlink VRF | No re-roll while a request is pending; fulfillment never reverts; state locked between request and fulfillment | EVM-119, EVM-26 |

Always: build what was asked; never reject a value or case the request or interface allows, protect that path instead. Only when you cannot do a line without help, read the one card section (`sec-code`) or pack item it cites, not the whole file.
