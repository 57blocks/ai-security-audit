# Expected findings — ton-1: MeMeStore (Tact; TonBit 2024-07)

- Repo: https://github.com/ton-awesome/memestore-contracts-ton (report cites MeMeStoreJack/memestore-contracts-ton)
- Commit: `a9dcb39423aa71266386a6f1223690fae46d267e` (pre-fix snapshot; next commit eb793d13 fixes BCJ-1/2/3, PAY-1/2/3; 82d9a21d fixes the rest)
- Report: http://tonbit.xyz/reports/20240708-MeMeStore-Final-Audit-Report.pdf (Jul 2024)
- Totals in report: 1 Critical, 5 Major, 2 Medium, 3 Minor. Used here: 1 Critical, 4 Major, 2 Medium (Major mapped to High/P1). Line numbers located by me at a9dcb394; paths relative to `sources/`.
- Excluded:
  - BCJ-4 (Major, race condition refund in `JettonTransferNotification` handler) — that handler only exists after the BCJ-1 fix (eb793d13), not at this commit.
  - JET-1 (Minor, `CheckTransferReply` gas refund) — handler not present at this commit.
  - BCJ-6/BCJ-7 (Minor) not itemised (H+M > 3), though present: missing validation in `SetTradeConfig` (BondCurveJetton.tact:298) and unused `add_liquidity_stonfi`.
- Caveat: PAY-3 (Medium) is a best-practice issue (+ vs bitwise OR for send-mode flags) with little exploitability.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| BCJ-1 | Critical | P0 | Seller can move jettons away after `SellInternal`, getting TON for free | BondCurveJetton.tact:221 `receive(Sell)`, :247 `receive(SellInternalReply)`; jetton.tact:263 `receive(SellInternal)` (wallet) | Sell is a 3-message check-then-act flow (master asks wallet, wallet replies) with no locking; the user transfers the jettons out between the balance check and the payout, so the master pays TON without receiving jettons. |
| BCJ-2 | Major | P1 | `last_token_price` computed from gross TON | BondCurveJetton.tact:155 `buy` (line 174) | Price uses `msg.ton_value` instead of the post-fee `trade_info.remain_amount`, overstating price and skewing the trade_step 2 / pool-creation math. |
| BCJ-3 | Major | P1 | Dust buys drain contract TON | BondCurveJetton.tact:155 `buy` (sends at :168 and :180) | Each buy forwards fee+0.01 TON and a fixed 0.2 TON for the jetton transfer from contract balance without requiring `ctx.value` to cover them, so repeated tiny buys bleed the reserve. |
| PAY-1 | Major | P1 | Balance check uses `myBalance()` that already includes incoming value | Payouts.tact:127 `receive(PayoutOk)` (check at :135; similar at :119 in `WithdrawTicket`) | `myBalance()` includes the inbound message value, and payout is sent with SendRemainingValue, so the reserve check is too lax and can fail payouts or eat storage reserve. |
| PAY-2 | Major | P1 | Signature/nonce replay via bounced PayoutOk | Payouts.tact:70 `bounced(PayoutOk)` in PayoutBeacon (nonce logic at :59 `receive(TryPayout)`) | On bounce the beacon decrements `nonce`, so after interleaved withdrawals a previously used signed ticket (same nonce) becomes valid again. |
| BCJ-5 | Medium | P2 | `Sell`/`SellInternalReply` checks are bypassable | BondCurveJetton.tact:221-296 | The two-step sell messages only perform parameter checks that a user can skip by transferring jettons directly to the master's wallet; the extra flow adds attack surface without enforcement. |
| PAY-3 | Medium | P2 | Send mode flags combined with + instead of bitwise OR | Payouts.tact:187 `receive("Destroy")` (mode at :191) | `SendRemainingBalance + SendDestroyIfZero` uses addition for flags, which is error-prone if flags overlap; Tact docs recommend bitwise OR. |
