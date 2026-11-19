# sec-web3-ton protocol page: DEX with jetton vaults or router

Chain-agnostic AMM principles (invariant checks, rounding direction, first-LP inflation, min-out and deadline, fee accounting) live in [sec-web3-common proto-dex-amm](../../sec-web3-common/refs/proto-dex-amm.md) and W3-22, W3-33~37. This page covers how DEXes are built on TON and what the async model adds. Back to [SKILL.md](../SKILL.md).

## Typical architecture on TON
- **Router model**: a router contract owns one jetton wallet per listed jetton. A swap starts as a jetton `transfer` from the user's wallet to the router's wallet; the router receives `transfer_notification` with a `forward_payload` (swap op, other token's router wallet, `min_out`, receiver, deadline, referral), forwards to the pool contract, the pool computes the output and tells the router to pay out from its other jetton wallet. LP positions are often a per-user "LP account" contract that collects both legs of a deposit before minting LP jettons.
- **Vault model**: one vault per asset (native TON vault and one jetton vault per jetton) receives the input, then sends a swap message to the pool; the pool answers the output vault, which pays. Multi-hop swaps chain pool → pool with a `next` step in the payload.
- Every hop is a separate transaction: reserves change between the user's quote and execution, and any hop can fail after earlier hops committed.
- Native TON is handled by a dedicated vault or a proxy "pTON" jetton; LP tokens are jettons minted by the pool.

## Invariants to write down
1. Pool reserves equal the sum of what the vaults/router actually received for that pool minus what they paid out, at every quiescent point.
2. Every input that cannot be swapped (min_out not met, deadline passed, pool paused, unknown payload) is refunded to the user, not kept and not credited twice.
3. Only the pool registered for a pair can make a vault or router pay out, and only up to what that pool owes.
4. LP mint and burn change reserves and LP supply together in the same transaction.

## Checks
- **Notification source**: the router/vault credits only `transfer_notification` from its own jetton wallet for that jetton, with the wallet derived or registered per master, including Jetton 2.0 shard-prefixed wallets. (TON-02, TON-03, TON-53)
- **Payout authority**: "pay out" messages to vaults/router must come from the registered pool address, computed from pool code and the sorted pair; check that a fake pool for a fake pair cannot ask the real vault to pay. (TON-01, TON-58)
- **Payload handling**: unknown `forward_payload` ops, payloads in a ref vs inline, and `forward_ton_amount` too small to execute the swap all need a refund path; a payload that fails to parse must not leave the jettons credited to nobody. (TON-11, TON-47, TON-53)
- **Direct transfers**: jettons or TON sent to the router/vault outside the swap flow must not change reserves or bypass pause, min/max and pair checks. (TON-44)
- **Slippage and deadline**: `min_out` and deadline come from the user and are checked at the hop where the price is computed, not at entry. (TON-24; W3-33, W3-34)
- **Failure mid-route**: if the pool rejects or the output transfer fails, the input must be refunded and the pool's reserves restored; check bounce handling on every pool → vault and vault → user message, and the refund destination for multi-hop routes. (TON-08, TON-23, TON-43)
- **Gas for the whole trace**: the entry check must cover all hops, payout transfers, notifications and excess returns; too little gas must fail at entry. (TON-17, TON-21)
- **LP account and two-leg deposits**: one leg arriving and the other never arriving must be refundable; a pending LP account must not be filled by someone else's leg, so key it by the depositor, not the recipient. (TON-42, TON-50, TON-60)
- **First liquidity and pool creation**: who may create a pool, at what ratio, and whether a pre-created pool at a bad ratio can trap a launchpad migration. (W3-22; sec-web3-common proto-airdrop-launchpad)
- **Fees and protocol fee withdrawal**: fee accrual in the pool vs actual vault balances; admin withdraw only of accrued fees. (W3-37)
- **Send modes**: refunds with mode 64 or explicit amounts, never 128 on a user path; `+2` not used on payouts. (TON-13, TON-15, TON-45)
- **Concurrent swaps**: two swaps on the same pool in one block see each other's reserve updates in lt order; quotes computed off-chain are stale by design. (TON-24, TON-55)
- **Testing**: Blueprint sandbox with real jetton minter/wallet code for both assets; run swap, refund, multi-hop and bounce paths with `sendMessageIter` interleaving. ([poc-guide.md](poc-guide.md))

## Public material
- TON docs, on-chain jetton processing (CC-BY-SA-4.0, link only): https://docs.ton.org/contracts/techniques/on-chain-jetton-processing
- STON.fi DEX v2 code: https://github.com/ston-fi/dex-core-v2 ; Trail of Bits review (2025-01): https://github.com/trailofbits/publications/blob/master/reviews/2025-01-stonfi-ton-amm-dex-v2-securityreview.pdf
