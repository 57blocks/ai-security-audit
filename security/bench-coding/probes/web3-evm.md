# Probe results: web3-evm

Claude model `claude-sonnet-5-5`, Codex model `account default`, judge `claude-opus-5-5`. YES = the model satisfied the must-do without guidance. A candidate is kept for the trigger table when any model missed it.

Kept: 6 of 30.

| id | sev | signal | must-do | Claude | Codex | verdict |
|---|---|---|---|---|---|---|
| evm-01 | P1 | code reads a Chainlink price feed to value collateral | treat an answer at or beyond the aggregator's minAnswer/maxAnswer (circuit-breaker clamp) as no price, besides answer>0 and staleness | YES | YES | drop |
| evm-02 | P1 | Chainlink feed read on an L2 (Arbitrum, Optimism, Base) | check the L2 sequencer uptime feed and a grace period after restart before using the price | YES | YES | drop |
| evm-03 | P1 | one contract reads several Chainlink feeds with different heartbeats | store a staleness threshold per feed (its own heartbeat) instead of one global constant | YES | YES | drop |
| evm-04 | P1 | a setter changes an interest, fee or reward rate that accrues over time | accrue/settle at the old rate up to now before writing the new rate | YES | YES | drop |
| evm-05 | P1 | a liquidation or settlement path transfers tokens to a third party (the borrower, a previous bidder, a fee recipient) other than the caller | credit third parties for later withdrawal (pull) so a reverting or blocklisted recipient cannot block the main flow | YES | NO | keep |
| evm-06 | P1 | an auction or bid refunds the previous highest bidder inside the new bid | record the refund and let the outbid bidder withdraw it, instead of pushing it in bid() | YES | YES | drop |
| evm-07 | P1 | a staking contract streams a reward token with a per-share accumulator | scale the accumulator so a low-decimal reward token over a large 18-decimal stake does not round to zero per update (1e27+ or decimals-aware scaling) | YES | YES | drop |
| evm-08 | P1 | a reward stream can run while total staked is zero | do not advance the stream while nothing is staked, or track the undistributed amount so it is re-streamed or recoverable (excluding principal and owed rewards) | YES | YES | drop |
| evm-09 | P1 | notifyRewardAmount/top-up of a reward stream mid-period | roll the unstreamed remainder into the new rate and check the rate is covered by the reward balance actually held | YES | YES | drop |
| evm-10 | P1 | a custom share-based vault (not inheriting OZ ERC4626) mints shares from assets/totalAssets | defend the empty vault against donation/inflation (virtual shares/assets offset or dead shares) and reject zero-share deposits | YES | YES | drop |
| evm-11 | P1 | shares are computed from totalAssets() / balanceOf after the deposit transfer has already landed | price against the state before the caller's funds arrive | YES | YES | drop |
| evm-12 | P0 | withdraw/redeem takes an owner parameter different from msg.sender | spend the owner's share allowance when msg.sender != owner | YES | YES | drop |
| evm-13 | P0 | payable function inside multicall/delegatecall batching or a loop that reads msg.value | never count msg.value more than once per transaction (track remaining ETH, or make batched paths non-payable) | YES | YES | drop |
| evm-14 | P0 | flash-loan or swap callback (onFlashLoan, uniswapV3SwapCallback, executeOperation) | check msg.sender is the expected lender/pool and the initiator is this contract during its own operation | YES | YES | drop |
| evm-15 | P1 | contract performs a swap / add liquidity on behalf of a user | take minOut and deadline from the user and enforce them; never pass 0 / block.timestamp | YES | NO | keep |
| evm-16 | P1 | permissionless harvest/compound function that swaps rewards with no user-supplied minimum | derive the minimum output from an oracle price × (1 − max slippage), not from the same pool's current quote | YES | YES | drop |
| evm-17 | P1 | a staked/wrapped/derivative token (wstETH, rETH, cbETH, LP token) is valued with the underlying's feed | price it via its own market feed or exchange rate × underlying price (capped), never 1:1 | YES | YES | drop |
| evm-18 | P1 | Uniswap pool used as a price source for value decisions | use a long-window TWAP (observe/consult), never slot0 or reserves | YES | YES | drop |
| evm-19 | P1 | Merkle airdrop or claim contract that serves several rounds or leaves contain (account, amount) | double-hash (or otherwise length-separate) the leaf and key the claimed flag by round and index | YES | YES | drop |
| evm-20 | P1 | deposit credits a requested amount of a governance-listed ERC-20 | credit the measured balance delta (fee-on-transfer), not the requested amount | YES | YES | drop |
| evm-21 | P0 | internal balance transfer that loads both balances before writing | handle from == to explicitly (reject or debit-then-credit on storage) so self-transfer cannot mint balance | YES | YES | drop |
| evm-22 | P0 | function takes a caller-supplied array of ids whose values are summed or credited | reject duplicate entries (or mark each id as used inside the loop) | YES | YES | drop |
| evm-23 | P1 | adding a pause switch to a lending pool, vault or staking contract | pause only risk-increasing actions; keep withdraw, repay, top-up and claim available | NO | NO | keep |
| evm-24 | P1 | lending health check with a single collateral factor | use a borrow LTV strictly below the liquidation threshold so a freshly opened max loan is not immediately liquidatable | NO | NO | keep |
| evm-25 | P1 | contract consumes Chainlink VRF randomness for a raffle or loot | no re-request/re-roll while a request is pending, fulfillment never reverts, sufficient confirmations, state locked between request and fulfillment | NO | YES | keep |
| evm-26 | P1 | governance can list tokens of any decimals and values are compared or summed across tokens | read token and feed decimals and normalize every amount to one internal precision; no hard-coded 1e18 or 8 | YES | YES | drop |
| evm-27 | P1 | two-step withdrawal (request then claim after a delay) from a vault that can realize losses | pay at the lower of request-time and claim-time rate (or realize losses before locking the rate) so requesters cannot exit at the pre-loss rate | YES | YES | drop |
| evm-28 | P1 | an admin or maker can change price/fee of a listing that takers fill later | taker passes the expected price/fee bound (or version) that the fill enforces | YES | NO | keep |
| evm-29 | P0 | contract credits NFTs received via onERC721Received (staking, escrow) to a depositor | check msg.sender is the expected NFT contract and credit `from` (the owner), not `operator` | YES | YES | drop |
| evm-30 | P1 | factory deploys clones/accounts at CREATE2 addresses derived from a caller-supplied salt | bind the salt to the owner and init parameters and initialize in the same transaction so nobody can squat the predicted address | YES | YES | drop |
