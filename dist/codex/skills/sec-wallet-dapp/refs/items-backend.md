# sec-wallet-dapp items: backend, relayer, indexer, deposits and withdrawals

Part of [sec-wallet-dapp](../SKILL.md). Its "Read first" section applies to every item here.

### WAL-42 Relayer signs arbitrary transactions on behalf of users · default P0
- **What to look for**: a meta-tx/gasless relayer accepts arbitrary `to`/`data`/`value`; user signatures not verified or verified only in the frontend; the relayer address holds contract roles or assets and can be used as a confused deputy; ERC-2771 forwarder not restricted.
- **Also check**: executor/relayer reimbursement griefing (P2): when the fee is charged only after the user's call succeeds, the recipient can make the executor pay gas for nothing, by a `receive` that burns all gas and reverts or by front-running with an EIP-7702 redelegation of the user or recipient account; cap gas on outbound value calls, charge the fee independently of the risky call, and check the account's delegation designator just before broadcast. Source: Trail of Bits Otim Smart Wallet (2025-03) TOB-OTIM-8, TOB-OTIM-9 https://github.com/trailofbits/publications/blob/master/reviews/2025-03-otim-smart-wallet-securityreview.pdf
- **Also check**: bundler and relayer operators: a refund (relayer gas refund, `tokenGasPriceFactor`, a flat per-byte calldata price) must be computed from signed fields and bounded by the gas actually spent, or the submitter pads calldata with zero bytes and takes more than it spent; operations simulated one by one and then submitted together fail as a bundle (warm/cold access costs, one operation invalidating another, a front-run reverting an atomic bundle, a BLS aggregate failing where each part passed), so simulate the final bundle and enforce ERC-7562 rules and reputation for accounts, paymasters and aggregators. P2 when only the operator's gas is lost, P1 when a sponsor or paymaster balance drains. Source: Code4rena Biconomy 2023-01 H-02, M-01 https://code4rena.com/reports/2023-01-biconomy ; OpenZeppelin ERC-4337 audit M03, M04 https://www.openzeppelin.com/news/eth-foundation-account-abstraction-audit ; OpenZeppelin ERC-4337 incremental audit https://www.openzeppelin.com/news/eip-4337-ethereum-account-abstraction-incremental-audit
- **Also check**: a relayer forwarding ERC-2771 requests to a target that reads `_msgSender()` from the trailing 20 calldata bytes and also exposes `multicall`/`delegatecall` batching lets a signer wrap subcalls with any appended address; refuse to forward to such targets unless they use an ERC-2771-aware Multicall (contract side: `sec-web3-evm`). Source: OpenZeppelin disclosure https://www.openzeppelin.com/news/arbitrary-address-spoofing-vulnerability-erc2771context-multicall-public-disclosure
- **How to confirm**: submit `to = token contract, data = transfer(attacker, …)` to the relayer.
- **False positives**: the relayer calls only a fixed forwarder, and the forwarder verifies the user's EIP-712 signature.
- **Fix**: allowlist `to` + function selector + parameter constraints; the relayer wallet holds only gas money; verify user signature and nonce; rate-limit (per user/per IP).
- **Source**: W3-06; ERC-2771; stellar/stellar-dev-skill@313832e9 skills/dapp/smart-accounts.md (fee sponsorship via relayer)

### WAL-43 Gas sponsorship / paymaster policy abuse · default P1
- **What to look for**: the sponsorship signing service signs any UserOp; no per-user/daily quota; no limit on `callGasLimit`/`maxFeePerGas`; sponsorship signature not bound to sender, nonce, validUntil, chainId; newly registered accounts can claim without limit (Sybil).
- **Also check**: sponsors that are reimbursed only on success face the same griefing as relayers; see the WAL-42 Also check (TOB-OTIM-8/9).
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
- **Also check**: compare the internal ledger with on-chain holdings per asset continuously and halt withdrawals automatically when they differ beyond a threshold, or while nodes or software are partly upgraded, until reconciled. Source: THORChain post-mortem https://blog.thorchain.org/post-mortem-eth-router-exploits-1-2-and-premature-return-to-trading-incident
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
- **Also check**: credit the amount each chain says was delivered, from a per-chain rule table with a test vector per rule: XRPL `meta.delivered_amount`, never `Amount` (`tfPartialPayment` delivers less); TON only inbound messages that did not bounce, to an active destination, with no bounce following. Source: XRPL partial payments https://xrpl.org/docs/concepts/payment-types/partial-payments ; SlowMist TON fake deposit (secondary, via Binance Square) https://www.binance.com/en/square/post/890145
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
- **Also check**: policy rules that only make sense for one operation type (address-book or allowlist rules for transfers) accepted on others, where they always reject and can lock the admin policy itself; validate rule applicability when the policy is saved. Source: Trail of Bits DFINITY Orbit (2025-09) TOB-ORBIT-15 https://github.com/trailofbits/publications/blob/master/reviews/2025-09-dfinity-orbit-securityreview.pdf
- **How to confirm**: call the signing endpoint directly from any internal service.
- **False positives**: an MPC/custody platform policy engine is configured and enforced before signing (check the configuration).
- **Fix**: mTLS/service identity authentication for the signing service; accept only structured intents (withdrawal ID, amount, destination) and build the transaction itself; enforce policy and limits inside the signing boundary; full audit logging + anomaly alerts.
- **Source**: W3-48; cloudflare/security-audit-skill@c1c8a8c1 CLOUD-AND-DEPLOYMENT.md (Workload identity and IAM)

### WAL-84 Custody / multisig change requests show the result, not the diff; registry entries renamable · default P1
- **What to look for**: in multisig, treasury and custody consoles (request-and-approve wallets, MPC policy dashboards, Safe-style admin UIs) the approval screen for an edit request (user, group membership, approval policy, address-book entry, asset) shows the object as it will be after the change, not old → new per field; one request may bundle an innocuous field with a privileged one (a name change plus joining the admin group); a policy edit may rename the rule together with changing its approver, so the reviewer recognizes it by its new name; privileged users can edit the name, symbol or decimals of registered assets, with uniqueness checked per step so two assets can be swapped across several edits; transfer and approval screens identify an asset or recipient by an editable label rather than its ledger id or address.
- **How to confirm**: submit an edit that changes one harmless field and one privilege field and look at the approver's screen; try swapping two assets' symbols in three requests; check what a transfer screen shows after the swap.
- **False positives**: the UI renders a field-level diff with privilege changes highlighted, rules are shown by a stable id, well-known assets are locked, and transfers show the canonical asset id.
- **Fix**: show old → new for every changed field and flag permission, policy and quorum changes; keep privilege changes in their own request type; lock metadata of known assets, refuse names or symbols that collide with known assets and check metadata against the ledger; show ledger id or contract address next to every label on transfer screens.
- **Source**: Trail of Bits, DFINITY Orbit review (2025-09), TOB-ORBIT-14, TOB-ORBIT-18 https://github.com/trailofbits/publications/blob/master/reviews/2025-09-dfinity-orbit-securityreview.pdf ; attacker-supplied token metadata in WAL-61; blind signing in WAL-15

---

### WAL-86 Bridge / custody / validator signer set: threshold within one failure domain, delegations never revoked · default P1 (P0 when one organisation, host or credential can reach the threshold)
- **What to look for**: an M-of-N signer, keeper, guardian or validator set where one team, cloud account, KMS or CI system holds M keys, or M−1 plus a delegation (4 of 9 Ronin validators on one company's infrastructure; 2-of-5 with every key run by the team); "temporary" signing delegations or allowlisted signing paths with no expiry; threshold and signer list unchanged while value grew; no per-signer limits and no alert on signatures outside the release flow.
- **How to confirm**: list each signer with its operator, key location and the credential that triggers it; group signers by shared failure domain and compare the largest group with the threshold; check every delegation in config and deploy scripts for an expiry.
- **False positives**: signers run by independent organisations on separate infrastructure, every failure domain below the threshold, delegations time-boxed on-chain, and withdrawal caps with a timelock bounding a quorum compromise.
- **Fix**: spread signers so each failure domain stays below the threshold and raise it as value grows; expire and review delegations; rate-limit and delay large releases; alert on every signer action.
- **Source**: post-mortems only (secondary): Halborn Ronin https://halborn.com/explained-the-ronin-hack-march-2022/ ; Halborn Harmony Horizon https://www.halborn.com/blog/post/explained-the-harmony-horizon-bridge-hack ; Dedaub Poly Network https://dedaub.com/blog/poly-chain-hack-postmortem ; rekt.news Orbit https://rekt.news/orbit-bridge-rekt ; rekt.news Multichain https://rekt.news/multichain-rekt2 ; contract-side threshold checks in W3-05; signing-service policy in WAL-51
