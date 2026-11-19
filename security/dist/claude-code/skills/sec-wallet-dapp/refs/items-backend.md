# sec-wallet-dapp items: backend, relayer, indexer, deposits and withdrawals

Part of [sec-wallet-dapp](../SKILL.md). Its "Read first" section, attacker model and platform guarantees apply to every item here.

### WAL-42 Relayer signs arbitrary transactions on behalf of users · default P0
- **What to look for**: a meta-tx/gasless relayer accepts arbitrary `to`/`data`/`value`; user signatures not verified or verified only in the frontend; the relayer address holds contract roles or assets and can be used as a confused deputy; ERC-2771 forwarder not restricted.
- **How to confirm**: submit `to = token contract, data = transfer(attacker, …)` to the relayer.
- **False positives**: the relayer calls only a fixed forwarder, and the forwarder verifies the user's EIP-712 signature.
- **Fix**: allowlist `to` + function selector + parameter constraints; the relayer wallet holds only gas money; verify user signature and nonce; rate-limit (per user/per IP).
- **Source**: W3-06; ERC-2771; stellar/stellar-dev-skill@313832e9 skills/dapp/smart-accounts.md (fee sponsorship via relayer)

### WAL-43 Gas sponsorship / paymaster policy abuse · default P1
- **What to look for**: the sponsorship signing service signs any UserOp; no per-user/daily quota; no limit on `callGasLimit`/`maxFeePerGas`; sponsorship signature not bound to sender, nonce, validUntil, chainId; newly registered accounts can claim without limit (Sybil).
- **How to confirm**: create accounts in bulk and request sponsorship; submit a UserOp with a high gas limit.
- **False positives**: sponsored amounts are tiny and there is a global budget circuit breaker.
- **Fix**: enforce policy inside the signing service: target/selector allowlist, gas cap, quota, expiry; the signature covers all key userOp fields; stop when the global daily budget is reached.
- **Source**: ERC-4337; affaan-m/ECC@b38be6a7 skills/agent-payment-x402 (spending policy set by the orchestrator)

### WAL-44 Sender nonce management races and duplicate payouts · default P0 (duplicate withdrawals) / P2 (stuck transactions only)
- **What to look for**: multiple instances/workers send concurrently from the same hot wallet, each calling `getTransactionCount('pending')`; a retry re-signs the same withdrawal with a new nonce (the old transaction may still land → double payment); no replacement mechanism for stuck transactions.
- **How to confirm**: trigger two withdrawals concurrently; simulate an RPC timeout followed by a retry.
- **False positives**: single-writer queue + persisted nonce + withdrawals idempotent by business ID.
- **Fix**: a single writer per signing address (DB row lock/distributed lock); bind withdrawal records to `(address, nonce, txHash)`; on timeout only do a **same-nonce fee-bump replacement**, and never pay out again until the old transaction is confirmed invalid.
- **Source**: WEB-49, WEB-51; compiled by this pack

### WAL-45 Crediting before confirmation depth, no reorg handling · default P0
- **What to look for**: deposits credited and withdrawable on pending/1 confirmation; the same confirmation count for every chain; L2 relying only on sequencer soft confirmation; Solana crediting large amounts at `processed`/`confirmed`; no rollback of credits after a reorg; trusting only the indexer database without reconciling against the chain.
- **Also check**: "mined but not executed" fake deposits: a transaction included in a block whose execution failed (EVM `receipt.status = 0`, TRON `contractRet` not `SUCCESS` or an internal transaction with `rejected: true`, Bitcoin-family deposits seen only in the mempool or replaced) must never be credited; confirmation depth does not help if the credit is computed from the wrong object (WAL-47).
- **How to confirm**: review the crediting state machine and confirmation parameters; check for reorg rollback logic.
- **False positives**: small amounts shown as "processing" first and not withdrawable/tradeable before confirmation.
- **Fix**: tier by chain and amount: large EVM amounts wait for the `finalized` block tag; Solana `finalized`; Stellar is final when the ledger closes but still check transaction success; at crediting time re-confirm the block hash is still on the canonical chain; reconcile on-chain balances periodically.
- **Source**: W3-55 (source-chain finality); official docs of each chain (finality/commitment)

### WAL-46 Wrong attribution of deposit address / memo / tag · default P0
- **What to look for**: a shared deposit address distinguishes users by memo (Stellar memo, TON comment, XRP destination tag, Cosmos memo): a missing memo is automatically credited to some user or dropped; memo type confusion (`MEMO_ID` vs `MEMO_TEXT`, leading zeros/spaces); Stellar muxed addresses (`M…`) not parsed into an ID; withdrawals to exchange addresses do not check SEP-29 `memo_required`.
- **How to confirm**: send deposits with no memo, with `" 123"`, `0123`, and to a muxed address.
- **False positives**: one address per user.
- **Fix**: parse memos strictly into canonical form and match exactly; missing/unmatched memos go to a manual queue; parse muxed addresses; before withdrawing, check the destination account's `config.memo_required` data entry and require a memo.
- **Source**: SEP-29; stellar/stellar-dev-skill@313832e9 skills/standards/SKILL.md (CAP/SEP index for muxed addresses)

### WAL-47 Crediting from events without verifying the event source (fake tokens) · default P0
- **What to look for**: listening for `Transfer(…, to = deposit address, …)` from any contract; `log.address` not compared against an allowlist; `receipt.status` not checked; native coins only check `tx.value` and ignore internal transfers/failures; Solana does not check the mint and token account owner; Stellar compares asset code but not issuer; TON jetton does not verify that the jetton wallet belongs to the correct master.
- **Also check**: fake-deposit variants that pass event-based checks: (1) TRON: a top-level call that succeeds while the internal TRX transfer to the deposit address is `rejected`, so the indexer sees a successful transaction with a transfer that never happened (CoinsDo, 2024-07, hundreds of attempts); (2) forged logs: an unrelated contract emits a log whose topics look like an ERC-20 `Transfer` to the deposit address; indexers that match on event name or topic without `log.address` in the allowlist credit it (CoinsDo, 2026-08); (3) the token contract itself is allowlisted but the credited amount comes from the event, not from state. Credit by the balance change of the deposit address for the allowlisted asset at the confirmed block (`balanceOf` before/after, or native balance delta), and treat events only as hints.
- **How to confirm**: deploy a fake token with the same name and symbol and transfer it to the deposit address; replay a TRON transaction with a rejected internal transfer and a forged-log transaction from testnet through the indexer.
- **False positives**: none.
- **Fix**:
  ```ts
  const logs = await client.getLogs({ address: TOKEN_ALLOWLIST, event: transferEvent,
    args: { to: depositAddrs }, fromBlock, toBlock: 'finalized' });
  // then call getTransactionReceipt for each to confirm status === 'success'; parse amounts with allowlisted decimals
  ```
  Stellar compares `asset_code + asset_issuer`; TON derives the jetton wallet via the master's `get_wallet_address` and compares.
- **Source**: W3-43; CoinsDo "New scam alert on TRON" (2024-07-30) https://waas.coinsdo.com/en/blog/new-scam-alert-tron ; CoinsDo "Fake ERC-20 deposit exploits" (2026-08-12) https://waas.coinsdo.com/en/blog/fake-erc20-deposit-exploits-event-log-indexing-flaw

### WAL-48 Withdrawal flow lacks risk controls · default P0
- **What to look for**: no re-authentication/2FA; no cooldown for new addresses; no per-transaction/daily limit; no manual review for large amounts; withdrawals allowed immediately after password/2FA changes; balance deduction and payout not atomic; no idempotency key on the API.
- **How to confirm**: withdraw to a new address with a stolen session; submit concurrently.
- **False positives**: none.
- **Fix**: 2FA + address allowlist (24–48 hour cooldown with notification after adding); tiered limits and manual review thresholds; freeze withdrawals for 24 hours after security setting changes; atomic deduction (WEB-49) + idempotency (WEB-51); re-check limits on the signing service side (WAL-51).
- **Source**: WEB-48, WEB-49, WEB-51; affaan-m/ECC@b38be6a7 llm-trading-agent-security (hard spend limits)

### WAL-49 On-chain event webhooks not verified or used directly for crediting · default P0
- **What to look for**: Alchemy/Helius/QuickNode/Moralis webhook endpoints do not verify the signature (e.g. `X-Alchemy-Signature` HMAC) or auth header; non-constant-time comparison; crediting directly from the amount/token in the payload.
- **How to confirm**: forge a webhook request body.
- **False positives**: the webhook is only a trigger to "go query the chain".
- **Fix**: compute the HMAC over the raw body and compare with `timingSafeEqual`; the webhook only triggers a job, and amount/token/confirmations are re-queried from your own node (WAL-45/47).
- **Source**: [WEB-50](../../sec-web/SKILL.md); webhook docs of each provider

### WAL-50 Backend uses manipulable or stale prices · default P1
- **What to look for**: withdrawal limits, risk controls, points or liquidations use the spot price of a single DEX pool or a single CEX API; no freshness check; on price API failure fall back to 0 or the last value.
- **How to confirm**: check price sources and error handling.
- **False positives**: display only.
- **Fix**: multi-source median + freshness + deviation-threshold circuit breaker; reject on failure instead of using a default value.
- **Source**: W3-11, W3-12, W3-16

### WAL-51 Signing service / custody API lacks authorization and policy · default P0
- **What to look for**: the internal `/sign` endpoint has no service-to-service authentication; it can sign any payload/transaction; policy (allowlist, limits) lives in the caller rather than the signing service; no audit log; KMS key policy grants `kms:Sign` to too many roles.
- **How to confirm**: call the signing endpoint directly from any internal service.
- **False positives**: an MPC/custody platform policy engine is configured and enforced before signing (check the configuration).
- **Fix**: mTLS/service identity authentication for the signing service; accept only structured intents (withdrawal ID, amount, destination) and build the transaction itself; enforce policy and limits inside the signing boundary; full audit logging + anomaly alerts.
- **Source**: W3-48; cloudflare/security-audit-skill@c1c8a8c1 CLOUD-AND-DEPLOYMENT.md (Workload identity and IAM)

---
