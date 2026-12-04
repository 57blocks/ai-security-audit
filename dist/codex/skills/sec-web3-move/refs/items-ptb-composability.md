# sec-web3-move items: PTB composability

Part of [sec-web3-move](../SKILL.md). Its "Read first" section, attacker model and platform guarantees apply to every item here.

### MOV-43 [Sui] Reliance on call order: PTB orchestration attacks · default P1
- **What to look for**: multi-step flows (open position → top up margin → check health) relying on "the frontend will call them in order"; `public` functions returning powerful values (Cap, `Balance`, unsettled positions) without a hot potato enforcing the follow-up steps; intermediate state (price updated but reserves not) exploitable by other calls in the same PTB.
- **How to confirm**: enumerate all `public` functions and build a PTB "step 1 → other protocol functions → skip step 3".
- **False positives**: intermediate state forced to completion by a zero-ability receipt (MOV-29).
- **Fix**: chain multi-step flows with a hot potato; every `public` function leaves its own invariants intact on return.
- **Source**: sui-move-security-review/composability-and-ptb.md SM-K1

### MOV-44 [Sui] Sponsored transactions, gas coin and address-balance gas misuse (off-chain) · default P2
- **What to look for**: the backend sponsors transactions without inspecting PTB contents, so the user passes `tx.gas` by value into arbitrary calls or splits it off; the sponsor signs only part of the data. **Address-balance gas** (gas paid from the sponsor's or sender's address balance, no gas coin): the `GasCoin` PTB argument is still valid and must still be policed; such transactions have no owned-object version for replay protection, so they rely on a `ValidDuring` expiration (`max_epoch` at most `min_epoch + 1`) plus a `nonce` that only makes the digest unique. Off-chain services that dedupe by "object version" or assume a sponsored request cannot be re-submitted within that window are wrong.
- **Also check**: **[Aptos]** orderless transactions (AIP-123) are replay-protected by a nonce and a short expiry, not the sequence number; see MOV-68 for on-chain and off-chain assumptions that break.
- **How to confirm**: the user submits to the sponsorship service a PTB that `SplitCoins`+`TransferObjects` the gas coin to themselves; for address-balance gas, submit the same signed sponsored payload twice with different nonces and check the sponsor's per-user budget.
- **False positives**: the sponsor allowlists MoveCall targets and dry-runs to check balance changes, and counts budget per signed digest.
- **Fix**: the sponsorship service parses the PTB, allows only expected packages/functions, forbids consuming the gas coin, sets the tightest `ValidDuring` range, and rate-limits per sender rather than per object.
- **Source**: sui-move-security-review/composability-and-ptb.md SM-K2; Sui docs "Using address balances" (ValidDuring, nonce, GasCoin caution): https://docs.sui.io/onchain-finance/asset-custody/address-balances/using-address-balances ; SIP-58 https://github.com/sui-foundation/sips/blob/main/sips/sip-58.md ; https://move-book.com/programmability/address-balances

### MOV-58 [General] Per-call limit bypassed by repeating the call in one PTB or script · default P2 (P0 when the limit is the only bound on a withdrawal, mint or price impact)
- **What to look for**: Move form of the chain-agnostic class (principle: sec-web3-common W3-111). A limit computed per call against state that the previous call in the same transaction already changed, or not recorded at all: close factor or max-liquidation-per-call, max withdraw or mint per call, "first deposit bonus", per-transaction slippage or price-impact caps, cooldowns stored only in a local variable, rate limits keyed by nothing. A PTB can call the same `public` function up to the command limit with outputs chained, and an Aptos script or an attacker module can loop it, so every call passes its own check while the total breaks the intended bound.
- **How to confirm**: write a PTB (or a `#[test]` that calls the function N times in one test transaction with `test_scenario` without `next_tx`) and compare the total against the documented limit; check whether the limit state lives in the shared object and is updated before the next call reads it.
- **False positives**: the limit is enforced on cumulative state (per epoch, per object, per account) that each call updates; the per-call amount is bounded by the caller's own balance, so repetition gains nothing.
- **Fix**: track usage cumulatively (per epoch window or per `(sender, epoch)` key) in the shared object; for per-transaction limits, key a counter by `ctx.digest()` (Sui) or `transaction_context::get_transaction_hash()` (Aptos) and reset when it changes.
- **Source**: pantheraudits/move-auditor SUI-28 PTB repeated-call limit bypass (link only): https://github.com/pantheraudits/move-auditor ; MystenLabs/skills@495528ab ptbs/fundamentals.md (PTB command model, Apache-2.0)
