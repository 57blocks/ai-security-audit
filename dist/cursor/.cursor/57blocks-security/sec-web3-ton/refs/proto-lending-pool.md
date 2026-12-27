# sec-web3-ton protocol page: lending and borrowing pools

Chain-agnostic lending principles (health checks, liquidation, interest accrual, empty-market exchange rates) live in [sec-web3-common proto-lending](../../sec-web3-common/refs/proto-lending.md) and the funds items W3-18~22, W3-61, W3-70~75. Staking pools that lend TON to validator controllers also follow [proto-liquid-staking.md](proto-liquid-staking.md). This page covers what changes when the pool, the borrowers and the receipts are separate TON contracts talking by asynchronous messages. Back to [SKILL.md](../SKILL.md).

## Typical architecture on TON
- A **pool** contract holds the liquidity and the totals (supplied, borrowed, reserves, accrued interest). Each borrower or position is usually its own child contract (a user position, a "controller" for a validator, a loan record) whose address the pool computes from its code and data.
- Supply receipts are a jetton minted by the pool; a borrow, a repayment and a liquidation are each a chain of messages between the pool, the child and the jetton wallets, and every hop can fail or bounce on its own.
- Interest and rates are updated when a message arrives, so the "current" totals are only as fresh as the last message that touched them.

## Invariants to write down
1. Pool liquidity + amounts lent out + amounts in flight = supplied + reserves + accrued interest, after every handler and after every bounce.
2. Each loan is recorded once in the pool and once in its child; repaying, closing or liquidating it updates both, in either message order.
3. Every limit (per borrower, per validator, utilization, withdrawal coverage) compares the same quantities that the corresponding debit and credit use.

## Checks
- **Totals on close**: closing, repaying or liquidating a loan decrements every pool total that the loan incremented (borrowed, per-borrower counters, interest receivable), not only the child's record. Write the increment and decrement sites side by side. (W3-24, W3-96)
- **Value in the check**: when a handler checks that enough TON is available or returned, `myBalance()` already includes the inbound message value, and the outgoing message's forward and gas fees come out of the same balance; write both sides of each check per [method-value-accounting.md](../../sec-web3-common/refs/method-value-accounting.md). (TON-41, TON-19, TON-21)
- **Repayment from a child that has no loan**: a child that sends a repayment or profit share the pool does not expect; what the pool does with it (reject, bounce, credit) and what the child books when it bounces. (TON-08, TON-09, TON-43)
- **Limits and accrued value**: every cap and coverage check names whether accrued interest, pending withdrawals and amounts sent during the current round are inside it, on both sides. (W3-61, W3-102)
- **Rounding of shares and reserves**: supply receipts mint rounding down and burn rounding up; any reserve held back for withdrawals is rounded so that the pool, not the borrower, keeps the remainder. (W3-18, TON-26)
- **Liquidation and insolvency messages**: who may mark a borrower insolvent or start a liquidation, at which time, and whether the borrower can still repay in the same window; the liquidation hop is authenticated as coming from the computed child or the pool. (TON-01, TON-02, W3-73)
- **Rate updates**: interest accrues before any amount is computed in every handler, including bounce and admin handlers; a handler that skips accrual reads stale totals. (W3-110)
- **Child code and upgrades**: the pool computes child addresses from a code cell; who can change it, and whether old children are still trusted after an upgrade. (TON-33, TON-58)
- **Testing**: sandbox traces for borrow, repay, close and liquidate with each hop failing in turn, and with two borrowers' messages interleaved. ([poc-guide.md](poc-guide.md), [method-sandbox-properties.md](method-sandbox-properties.md))
