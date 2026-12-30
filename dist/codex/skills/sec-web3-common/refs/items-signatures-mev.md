# sec-web3-common items: signatures, replay, front-running and slippage

Part of [sec-web3-common](../SKILL.md). Its "Read first" section and hard defaults apply to every item here.

### F. Signatures and replay

### W3-28 Signature without nonce, replayable · default P0
- **What to look for**: off-chain signed authorizations (withdrawals, mint, allowlists, meta-tx) only verify the signer and do not consume a nonce or the signature hash.
- **Also check**: When a meta-tx/relayed call increments the nonce only on inner success, a reverted signed call stays replayable until it succeeds at a time the relayer chooses; consume the nonce before execution (pashov #71).
- **How to confirm**: submit the same signature twice.
- **False positives**: the signed content carries its own unique ID that is already marked as used in the W3-25 way.
- **Fix**: include `nonce` in the signed structure and do `nonces[signer]++` after successful verification; or record `usedDigest[digest] = true` (do not use the signature bytes themselves as the key, see EVM-22).
- **Source**: SWC-121; OpenZeppelin EIP712/Nonces docs

### W3-29 Signature missing chainId / contract address domain separation · default P1
- **What to look for**: the hash does not include `block.chainid` and `address(this)`; same-address deployments on multiple chains; one signer signs for multiple contracts. The cached chain ID is not refreshed after a fork.
- **Also check**: aggregate signatures (BLS) need domain separation per message type and proof of possession for each key, otherwise rogue-key attacks forge aggregates (SCWE-131).
- **How to confirm**: take a signature from chain A and execute it on chain B or on another contract instance.
- **False positives**: uses an EIP-712 domain (with chainId, verifyingContract) and checks chainId at runtime.
- **Fix**: use the standard EIP-712 domain (OZ `EIP712` recomputes the domain separator when chainId changes); on non-EVM chains include the network identifier and program ID.
- **Source**: SWC-121; EIP-712; pashov/skills@eacfc09b x-ray/references/threats.md (Bridge: chain ID confusion)

### W3-30 Signature not binding all critical parameters · default P0
- **What to look for**: the signature covers only `amount` and not `recipient`/`token`/`deadline`/`fee`; the caller can replace unsigned fields.
- **Also check**: Per-item signatures in a batch (session calls) must bind the whole ordered batch (a hash over every call and its position, plus the nonce), or a subset can be executed, reordered or front-run alone; a signed call count alone is not enough, because calls from different batches can be recombined into one of the same length; a failing batch that rolls back the nonce leaves every signature usable (Sequence C4 H-02, https://code4rena.com/reports/2025-10-sequence). Quote fields that originate off-chain (rate, price, fee) and are submitted by the user are signed by the quoter or recomputed on chain, and off-chain settlement must not trust them from stored orders or events (Centiiv Veridise V-CENT-VUL-001, https://stellarsecurityportal.com/report/81). Signed automation or relayed instructions that reimburse the executor carry a user-signed cap (max fee or max gas price); a fee of gas used times base fee is unbounded in a gas spike (Otim Smart Wallet Trail of Bits TOB-OTIM-6, https://github.com/trailofbits/publications/blob/master/reviews/2025-03-otim-smart-wallet-securityreview.pdf).
- **How to confirm**: intercept a valid signature, modify the uncovered parameters, and submit.
- **False positives**: the uncovered fields have no effect on funds flow.
- **Fix**: list **all** fields that affect funds flow in the typehash, including the recipient and expiry.
- **Source**: pashov/skills@eacfc09b solidity-auditor/execution-trace-agent (parameter divergence)

### W3-31 Signature with no expiry, cannot be revoked · default P2
- **What to look for**: no `deadline`; users/admins cannot invalidate issued signatures; old signatures remain valid after the signer key is rotated.
- **How to confirm**: check the signed structure and whether `invalidateNonce`/`cancel` is provided.
- **False positives**: the signature is one-time and the amount is tiny.
- **Fix**: `require(block.timestamp <= deadline)`; provide `cancelNonce(n)`; invalidate the old epoch when the signer changes.
- **Source**: EIP-2612; pashov/skills@eacfc09b x-ray/references/threats.md

### W3-32 Signature/permit can be front-run, causing DoS · default P2
- **What to look for**: the function first executes `permit(...)` and then the business logic; an attacker copies the permit from the mempool and submits it first, so the original transaction's permit reverts because the nonce is used.
- **How to confirm**: submit the same permit on its own first, then the original transaction.
- **False positives**: permit failure is tolerated and falls back to checking allowance.
- **Fix**: `try token.permit(...) {} catch { require(token.allowance(owner, address(this)) >= value); }`
- **On EVM**: the Solidity/EVM specifics are in EVM-20 (sec-web3-evm); report one finding per root cause and cite both ids.
- **Source**: OpenZeppelin ERC20Permit docs (front-running note)

### G. Front-running / MEV / slippage

### W3-33 Swap without minimum output or hard-coded to 0 · default P1
- **What to look for**: internal swaps (harvest, compounding, liquidation sells, zaps) pass `amountOutMin = 0`; user interfaces do not expose `minOut`. Not just swaps: vault withdraw/redeem in lossy scenarios (price per share < 1, losses shared pro rata, exit fees that vary with state) also need `minAssetsOut` (redeem) / `maxSharesIn` (withdraw) (bench evm-2 M-04).
- **Also check**: For multi-hop swaps the slippage bound must apply to the final amount the user receives (balance delta), not to the first or an intermediate hop; for cross-chain swaps the destination-side swap needs its own bound, not only a quote taken at source time (pashov #20, #35). "Exact amounts, no price dependency" is only an exemption when the output is a fixed function of the inputs: in-kind basket, index or multi-asset mint/redeem, share mint and LP add/remove whose ratio depends on mutable state (total supply, pending or unminted fees, basket balances, pending deposits) is not exact, because that state can change between signing and execution; those calls need `minSharesOut`/`maxAmountsIn` or `minAmountsOut` too (bench solana-3 3.1.5).
- **How to confirm**: simulate a sandwich on the call and compute the extractable value.
- **False positives**: the transaction goes through a private channel and the amount is tiny (still recommend fixing). "The standard ERC4626 signature has no minOut", "handled by the router/integrator", "no attacker-manipulable price source", "not extractable MEV", and "losses shared pro rata, compliant with EIP-4626" are none of them reasons to dismiss (in lossy vaults this item targets users unknowingly exiting at a worse price than expected, and no attacker is needed): as long as the code has a branch where value per share < 1 (loss, recovery mode, exit fee), this item applies.
- **Fix**: `require(amountOut >= minAmountOut, "slippage")`, with `minAmountOut` supplied by the caller (off-chain quote).
- **Source**: ECC@b38be6a7 skills/defi-amm-security (Slippage protection); stellar/stellar-dev-skill@313832e9 security.md (Check-then-act races); bench evm-2 M-04; bench solana-3 3.1.5

### W3-34 Missing deadline · default P2
- **What to look for**: swap/deposit/withdraw/liquidation transactions with no expiry; `deadline = block.timestamp` (equivalent to none).
- **How to confirm**: the transaction sits in the mempool for hours and executes after the price has moved significantly.
- **False positives**: strict minOut is present and the loss is bounded.
- **Fix**: `require(block.timestamp <= deadline)`, with `deadline` supplied by the user.
- **Source**: ECC@b38be6a7 skills/defi-amm-security

### W3-35 Slippage protection computed on-chain from the current price · default P1 (P2 when the loss is limited to the caller's own swap or position)
- **What to look for**: `minOut = getAmountsOut(amountIn) * 99 / 100` computed in the same transaction — the protection fails once the price is manipulated.
- **Also check**: swaps a program performs for the user (zaps, rebalances, auto-compounding) through a concentrated-liquidity pool with the price limit set to 0 or to the pool's min/max sqrt price are unbounded: a large or manipulated swap crosses the range the code assumed. After such a swap, re-check the precondition the code relied on (still out of range, still the expected side) before depositing or computing liquidity at the new price.
- **Also check**: A user's trigger or limit must not be overwritten with an execution-time value before the slippage bound is applied; a stop-loss replaced by the current net value lets the bound reach zero once the position is underwater (marginfi v2 Ackee M6, https://github.com/mrgnlabs/marginfi-v2/blob/main/audits/June_03_2026_ackee_fullAudit.pdf).
- **Level**: a sandwich of a user's own swap, deposit or withdrawal, where the loss per attack is bounded by that user's amount and the attacker needs block ordering, is P2 (the item's P2 variant), even though principal is taken. P1 when the swapped funds are pooled or protocol-owned (a keeper or vault rebalancing, a treasury conversion) or when one attack hits many users at once.
- **How to confirm**: dump into the pool first, then trigger; minOut drops along with it.
- **False positives**: minOut is computed from an independent oracle price with a deviation cap.
- **Fix**: minOut comes from an off-chain quote, or from oracle price × (1 − max slippage).
- **Source**: pashov/skills@eacfc09b solidity-auditor/periphery-agent (divergence-check dead code); bench solana-14 (release round 2026-12)

### W3-36 Front-runnable first-come-first-served / bidding / public answers · default P2
- **What to look for**: the first to submit the correct answer wins a reward; auction bids are public and can be front-run; `claim` works for anyone holding the receipt; pool creation/name registration can be sniped.
- **How to confirm**: can an observer copy the transaction parameters and profit by front-running?
- **False positives**: the reward is bound to `msg.sender` and the receipt cannot be reused.
- **Fix**: commit-reveal (`commit = hash(value, salt, msg.sender)`); bind the reward to the submitter's address.
- **Source**: SWC-114

### W3-37 Privileged/keeper operations can be sandwiched by themselves or others · default P1
- **What to look for**: swaps inside `onlyKeeper rebalance()`/`harvest()` have no slippage protection; deposit/withdraw arbitrage around harvest (harvest sandwich).
- **How to confirm**: deposit → trigger harvest → withdraw, and check whether others' yield is captured.
- **False positives**: yield is released linearly (vesting) and deposits/withdrawals have a lock period.
- **Fix**: keeper passes minOut; release yield linearly over multiple blocks (`lockedProfit` decay); add a deposit/withdraw cooldown.
- **Source**: pashov/skills@eacfc09b solidity-auditor/trust-gap-agent (access × economics); x-ray/references/threats.md (Harvest sandwich)

### W3-98 Taker terms not pinned: the maker or admin changes terms before the taker lands · default P1
- **What to look for**: offers, listings, RFQ quotes, loan offers, launch or bonding-curve parameters, and pools with an admin-set fee where the taker's call names the object by id only. The maker (or the fee admin) can change price, fee, size, collateral or token, expiry or recipient after the taker reads it and before the taker's transaction executes, by front-running or by ordering both in one block or bundle; the taker then fills at terms they never saw.
- **Chain specifics**: EVM: `fill(orderId)` beside an `updateOrder` the maker can call. Solana: a taker instruction that reads a listing or config account the maker can update in the same slot or bundle (SOL-43). Soroban: an offer entry the owner can rewrite, filled by key (SOR-43).
- **How to confirm**: order `update(worse terms)` before `fill` in one block; check the fill succeeds at the new terms instead of reverting.
- **False positives**: the taker passes the expected terms (max price, expected fee, min out, a version counter) and the contract checks them; terms are immutable once posted (changes mean cancel and repost under a new id); edits only take effect after a delay longer than quote validity.
- **Fix**: bump a version on every edit and require the taker's expected version, or take the taker's price/fee/amount bounds as arguments; timelock fee and parameter changes (W3-47).
- **Source**: beriktassuly/solana-audit-skill@a7f89b2 skill/references/taxonomy/state-machine-invariants.md (fee front-run between quote and execution); W3-33, W3-47
