# sec-web3-ton items: state, arithmetic and concurrency

Part of [sec-web3-ton](../SKILL.md). Its "Read first" section, attacker model and platform guarantees apply to every item here.

### TON-23 Cross-contract flow without compensation/rollback design (partial execution) · default P0
- **What to look for**: a business flow spanning several hops (user → router → pool → jetton wallet) where, if any hop fails, no one restores the state already committed earlier: the pool has deducted reserves but the transfer failed, shares were minted but the asset never arrived. Common with "change state first, then send a message, no bounce handling on failure".
- **Also check**: a hop that already holds the user's jettons or LP and throws (pause check before `try`, gas check, invalid next action) strands them, because notifications are non-bounceable and a bounce returns only TON: TON-59.
- **How to confirm**: draw the full trace and ask for each hop "what happens if it fails here (insufficient gas, validation failure, frozen target)?"; inject failures hop by hop in the sandbox.
- **False positives**: every hop is idempotent or has a bounce rollback/refund path.
- **Fix**: carry-value pattern: value flows with the message and is booked finally only after the recipient confirms; every downstream message that can fail is bounceable and rolled back on bounce; keep a "pending confirmation" state instead of going straight to the final state.
- **Source**: ton-blockchain/token-contract@1182ad9 ft/jetton-wallet.fc (balance deducted before `internal_transfer`, restored in `on_bounce`); reference: TON docs gas page https://docs.ton.org/contracts/techniques/gas and security page https://docs.ton.org/contracts/techniques/security (CC-BY-SA-4.0, link only); corresponds to W3-53

### TON-24 Message race: check result stale by a later hop · default P1
- **What to look for**: an early hop checks "balance sufficient / not yet claimed / price within range" and the action that relies on it runs several hops later; in between, the attacker starts another message chain in parallel that consumes the same balance or moves the price (double-spend, double claim).
- **Also check**: one parameter replicated in two contracts (index, rate, fee, price) and refreshed by separate messages diverges between the two updates; an operation priced with contract A's copy and settled with contract B's copy mints or pays the wrong amount. The contract that prices the operation should send the value it used in the request, and the receiver should use that value (or reject it if it differs from its own) instead of reading its own copy (FIVA, Trail of Bits 2025-05, TOB-FIVA-13: https://github.com/trailofbits/publications/blob/master/reviews/2025-05-FIVA-yieldtokenizationprotocol-securityreview.pdf).
- **How to confirm**: send two flows in parallel in the sandbox and interleave the processing order with step-by-step execution.
- **False positives**: hop 1 already deducted/locked the required resources.
- **Severity note**: on TON, a swap sent to a DEX without min-out (W3-33) defaults to P2; when pricing happens at a later hop and other messages can be inserted in between (the case in this item), use W3-33's default P1.
- **Fix**: check and deduct in the same transaction (lock first, then send); use pending flags/nonces against duplicates; re-validate at final execution; if a multi-hop flow's check can be bypassed by the user taking another path (e.g. transferring jettons directly to the master's wallet, see TON-44), switch to a single-hop, owner-initiated flow (user transfer → master settles upon receiving `transfer_notification`) to reduce the attack surface of intermediate hops.
- **Source**: bench ton-1 BCJ-5; TEP-160 §Guarantees (ordering only per sender→receiver pair) https://github.com/ton-blockchain/TEPs/blob/master/text/0160-dispatch-queue.md ; reference: TON docs security page https://docs.ton.org/contracts/techniques/security (CC-BY-SA-4.0, link only)

### TON-25 Signed integers: negative amounts transfer in reverse · default P0
- **What to look for**: amounts or votes typed as `int` (TVM integers are signed 257-bit, so a Tolk `int` can hold a negative value) or parsed with FunC `load_int`, with no check that they are positive. A negative transfer moves value the other way: `fromBalance -= amount` grows the sender's balance and shrinks the recipient's.
- **How to confirm**: send `amount = -1000`.
- **False positives**: the type is `coins`/`uint64` and parsing uses `load_coins`/`load_uint`.
- **Fix**: declare amount fields as `coins` / `uintN` (parsed with `load_coins` / `load_uint`); where a signed value is unavoidable, `assert (amount > 0) throw ERR_BAD_AMOUNT` and check the balance covers it before subtracting.
- **Source**: ton-blockchain/ton@857b8a5 crypto/vm/arithops.cpp (results checked against signed 257 bits), crypto/smartcont/stdlib.fc (`load_int` / `load_uint` / `load_coins`); reference: TON docs security page https://docs.ton.org/contracts/techniques/security (CC-BY-SA-4.0, link only)

### TON-26 Division precision, divide-before-multiply and known FunC compiler issues · default P1
- **What to look for**: divide before multiply (Misti detector: `divideBeforeMultiply`); FunC `/` rounding toward negative infinity affecting negatives; precision loss in intermediates from not using `muldiv`; known FunC constant-folding issue: `muldiv(0, x, z)` is replaced by 0 without checking `z == 0`, and overflow exceptions of some expressions are optimized away — code relying on "division by zero/overflow will throw" as validation may fail.
- **How to confirm**: boundary-value unit tests; check whether "arithmetic exceptions" are used as input validation.
- **False positives**: explicit `throw_unless` validates the denominator and range.
- **Fix**: `muldiv(a, b, c)` with an explicit `throw_unless(ERR_ZERO, c > 0)`; rounding direction favors the protocol.
- **Source**: ton-blockchain/ton issues #1678 (`muldiv` with a constant zero operand folded to 0), #1656, #1657, #1658 (overflow removed by constant folding) https://github.com/ton-blockchain/ton/issues ; misti@2d6a5613 divideBeforeMultiply.ts; reference: TON docs FunC known issues https://docs.ton.org/languages/func/known-issues (CC-BY-SA-4.0, link only); corresponds to W3-17, W3-18

### TON-27 Cell parsing and serialization errors · default P2
- **What to look for**: not calling `end_parse()` after reading a message/storage (trailing extra data ignored, possibly a sign of format confusion); writing with `store_uint` and reading with `load_int` (type mismatch); reading past the slice (exit 9), writing over 1023 bits or 4 refs (exit 8) (Misti detector: `cellBounds`); storage layout inconsistent between load and save.
- **Also check**: code that overwrites fields of a user- or OApp-supplied cell in place by bit offset assumes the canonical layout, so a crafted cell whose header puts those fields elsewhere keeps the attacker's values; "type checks" that compare only bit and ref counts let another type or deep garbage pass. Re-serialise from parsed fields instead of patching, and parse the full expected type with `end_parse` (Zellic LayerZero TON 3.5, 3.7, https://github.com/Zellic/publications/blob/master/LayerZero%20TON%20-%20Zellic%20Audit%20Report.pdf).
- **How to confirm**: compare read and write sequences for each structure; construct truncated or oversized bodies.
- **False positives**: Tolk/Tact auto-serialized structs (but still confirm the strictness setting of `fromSlice`).
- **Fix**: `in_msg_body.end_parse()`; write read and write functions in pairs and unit-test the round trip.
- **Source**: ton-blockchain/ton@857b8a5 crypto/vm/excno.hpp (`cell_ov` 8, `cell_und` 9), crypto/vm/vm.cpp (cell read/write errors mapped to those codes); misti@2d6a5613 cellBounds.ts

### TON-28 Randomness predictable or manipulable by validators · default P1
- **What to look for**: using `random()` / `rand()` / Tact `nativeRandom` without first calling `randomize_lt()` / `random.initialize()` / `nativeRandomizeLt()` (Misti detector: `ensurePrgSeed`) — predictable within the same block; randomness used in external message handlers; high-value lotteries using only single-block randomness (validators can choose the seed/which block to include).
- **Also check**: since TVM v13 (mainnet 2026-04-03) block timestamps are only non-strictly increasing (a block may carry the same `now()` as the previous block or the reference masterchain block), so `now()`-derived entropy or "one draw per second" assumptions are weaker than before (TON-55).
- **How to confirm**: confirm the seed source; weigh the prize pool value against the validator's gain from manipulation.
- **False positives**: used only for cosmetic attributes.
- **Fix**: call `randomize_lt()` / `random.initialize()` before drawing and never draw in an external-message handler; then match the scheme to what a validator could win: settle the draw from a later block than the one that took the bet, or use commit-reveal with participant deposits or an external VRF when the prize is large.
- **Source**: ton-blockchain/ton@857b8a5 crypto/block/transaction.cpp (the per-transaction seed is SHA256 of the block's `rand_seed` and the account address), crypto/smartcont/stdlib.fc (`randomize_lt` = `LTIME ADDRAND`), crypto/smartcont/tolk-stdlib/common.tolk (`random.initialize`); misti@2d6a5613 ensurePrgSeed.ts; ton-blockchain/ton doc/GlobalVersions.md v13 §Other changes; Acton rule e018 `random-requires-initialization`; reference: TON docs random numbers https://docs.ton.org/contracts/techniques/random (CC-BY-SA-4.0, link only)

### TON-29 Sensitive data on-chain · default P2
- **What to look for**: passwords or their hashes, private keys, quiz answers or other secrets kept in storage or sent in message bodies. Every account's state and every message body is readable by anyone, and a hash of a guessable value is reversed by trying candidates offline.
- **How to confirm**: search storage structures for secret/password/answer fields.
- **False positives**: encrypted with the key not on-chain.
- **Fix**: do not store secrets on-chain; when needed, use commit-reveal (`hash(value, salt)`).
- **Source**: reference: TON docs security page https://docs.ton.org/contracts/techniques/security (CC-BY-SA-4.0, link only)

### TON-30 throw uses reserved exit codes · default P3
- **What to look for**: `throw(0)`/`throw(1)` are treated as compute-phase success, so failures are mistaken for success; using TVM/compiler-reserved codes 2–255 makes errors hard to distinguish (Misti detector: `exitCodeUsage`).
- **How to confirm**: search the constants in `throw(`/`throw_if(`/`throw_unless(`.
- **False positives**: none.
- **Fix**: use custom error codes above 256 (the TON docs suggest 100–65535 for developer codes, Misti requires ≥256; ≥256 is the safer choice).
- **Source**: ton-blockchain/ton@857b8a5 crypto/vm/vm.cpp `run_inner` (exit codes 0 and 1 commit state as a normal end); misti@2d6a5613 exitCodeUsage.ts; reference: TON docs security page https://docs.ton.org/contracts/techniques/security (CC-BY-SA-4.0, link only)

### TON-31 Function return values (success flags) ignored · default P2
- **What to look for**: success flags returned by `dict.delete(key)`, `udict_delete?`, `slice_hash` comparisons, `check_signature`, etc. are not checked (Misti detector: `unusedExpressionResult`) — a deletion/validation assumed to succeed did not actually happen. A `check_signature` result not used in `throw_unless` is P0.
- **Also check**: dict lookups (`udict_get?`, `udict_get_ref?`) return null, not an empty cell, for a missing key; using the result as a cell without testing the found flag throws on the first use of every new key and can block a whole flow (Zellic LayerZero TON 3.4, https://github.com/Zellic/publications/blob/master/LayerZero%20TON%20-%20Zellic%20Audit%20Report.pdf).
- **How to confirm**: search calls returning `int`/`(cell, int)` and check whether the result is assigned and used.
- **False positives**: the result genuinely does not matter.
- **Fix**: bind the flag and fail on it, e.g. `val removed = pending.delete(id); assert (removed) throw ERR_NOT_PENDING;`
- **Source**: misti@2d6a5613 unusedExpressionResult.ts; ton-blockchain/ton@857b8a5 crypto/smartcont/stdlib.fc (`udict_delete?` and `check_signature` return flags)

### TON-32 Unbounded loops and uncatchable out-of-gas · default P1
- **What to look for**: loop counts determined by user input or storage size (Misti detectors: `unboundLoop`, `suspiciousLoop`); out-of-gas (exit 13) cannot be caught in the contract, so critical paths (withdrawal, liquidation) that exceed gas fail permanently.
- **How to confirm**: measure gas with maximum-size data.
- **False positives**: the loop bound is a small constant.
- **Fix**: limit items processed per call; split work across multiple messages.
- **Source**: ton-blockchain/ton@857b8a5 crypto/vm/vm.cpp (`VmNoGas` is handled outside the TVM exception handler, so no `try` sees it), crypto/vm/excno.hpp (`out_of_gas` 13); misti@2d6a5613 unboundLoop.ts, suspiciousLoop.ts; corresponds to W3-38

### TON-44 Assets sent directly to the protocol's jetton wallet or master bypass the guards of a multi-step flow · default P2 (P1 when the direct path changes reserves, prices or credited balances)
- **What to look for**: a protocol that expects users to go through an entry flow (`Sell` → master asks wallet → `SellInternalReply` → payout; `Deposit` op → router → vault) that performs checks (trade step, `stopped`/pause flag, min/max amount, allowlist, deadline, reserve checks), while the same asset can also reach the contract by a plain jetton `transfer` to the protocol's own jetton wallet, which then sends `transfer_notification` to the master/vault with an attacker-chosen `forward_payload`. If the `transfer_notification` handler (or the wallet's own logic) settles, swaps, mints shares or updates reserves without re-running the flow's checks, the guards are decorative. Also: TON sent with an empty body or a text comment to a payable contract that counts `myBalance()` as reserves; NFTs sent with `ownership_assigned` outside the listing flow; jetton wallets that accept `internal_transfer` from the master and skip a paused check.
- **How to confirm**: list every guard in the official entry flow; then list every way the asset can arrive (direct jetton transfer with each `forward_payload` op, plain TON transfer, bounce, NFT transfer) and check whether each guard is enforced on that path too. In the sandbox, send jettons straight to the protocol's jetton wallet with a crafted payload while the flow is paused or out of its allowed step and see whether state changes. **Do not dismiss this as user self-harm**: the question is whether the direct path moves value or state the guards were meant to protect (a paused market still trades, a cap is exceeded, a price step is skipped), not whether the sender loses their own tokens. Looking only at the master's or vault's storage is not enough: follow the `transfer_notification` (and any reply it triggers) to every handler that pays out, mints or settles, and check each guard of the official flow there.
- **False positives**: the direct path does nothing but credit the sender's own balance or refund, and every check that protects other users runs in that handler too; the extra flow exists only for UX and the docs say so. "Donation only" holds only when no downstream handler acts on the transfer.
- **Fix**: enforce all guards in the single handler where value actually arrives (`transfer_notification` from the trusted wallet, TON receiver), or reject unknown `forward_payload` ops and refund; prefer one owner-initiated hop over a check-then-act chain.
- **Source**: bench ton-1 BCJ-5 (TonBit MeMeStore 2024-07, Medium: `Sell`/`SellInternalReply` checks bypassable by transferring jettons directly to the master's wallet, ton-awesome/memestore-contracts-ton@a9dcb394 BondCurveJetton.tact:221-296; http://tonbit.xyz/reports/20240708-MeMeStore-Final-Audit-Report.pdf); principle: sec-web3-common W3-114; related TON-02, TON-24

### TON-55 Ordering or time-monotonicity assumptions the platform does not give · default P2 (P1 when it gates funds)
- **What to look for**: logic that assumes a message from A to B arrives before a message that A sent to C and C forwarded to B (only per source→destination pairs keep lt order; with many shards and the dispatch queue (TEP-160) the A→C→B path can overtake A→B); state machines that need "init" before "use" when the two come from different contracts; lt values compared across different accounts as if they were a global clock; `now()` used as a unique id, a strictly increasing nonce, or "one action per block" limiter: since TVM v13 a block may have the same timestamp as the previous block, and transactions in one block always share `now()`; `now()` deltas used for interest or vesting with a minimum of one second.
- **How to confirm**: draw the message graph and mark every pair of messages whose order the code depends on; check that both come from the same sender account. In the sandbox, deliver them in the opposite order (step-by-step `sendMessageIter`) and see whether funds or state break. Grep for `now()` / `blockchain.now()` used as a key or uniqueness check.
- **False positives**: the order-sensitive messages come from one contract (lt order kept), or the code queues out-of-order messages and handles either order.
- **Fix**: route order-sensitive messages through a single "sequencer" account; key records by counters instead of time; accept both orders (pending state) or reject and refund the early message.
- **Source**: TEP-160 §Guarantees https://github.com/ton-blockchain/TEPs/blob/master/text/0160-dispatch-queue.md ; ton-blockchain/ton doc/GlobalVersions.md v13 §Other changes; sanbir/ton-auditor-skills@0fa20be V50 (lt-ordering, MIT) https://github.com/sanbir/ton-auditor-skills

### TON-59 Handler that already holds the user's assets throws instead of refunding · default P1 (P2 when the throw needs input the official frontend cannot produce and an admin path can return stranded assets to their owners)
- **What to look for**: a `throw` / `assert` / `throw_unless` reachable *after* assets have arrived and before they are booked or forwarded, outside the refund path. Where it bites:
  - Tact `!!` on a map lookup or optional field, and capacity, amount or state checks inside the notification handler: each is a throw after the jettons arrived. List them and check that every one is reached only on the refund path.
  - `transfer_notification` handlers: the reference jetton wallet sends the notification **non-bounceable**, so a throw leaves the jettons credited to the protocol's wallet and nothing tells the user;
  - burn notifications, `mint_notification`, and internal next-hop handlers (pool → pool, vault → pool) where the previous hop already gave up the asset: a throw bounces at most the TON, never the jettons or LP the hop was carrying;
  - FunC / Tolk `try`/`catch` where some checks (pause / stopped flag, minimum gas, payload parse, deadline) sit **before** the `try`, so their throw skips the `catch` that refunds;
  - validation of a user-supplied "next action" (wrong type, missing field, gas too low for the next hop) that throws on a hop that already holds the user's assets.
- **How to confirm**: for each handler that receives value, list every throw site and mark whether it runs before the asset arrived (safe), inside the refund branch (safe), or after (finding). In the sandbox send the asset with each failing condition (contract paused, attached TON just below the next hop's need, malformed `forward_payload`, invalid next action) and assert that the user's jetton balance is restored, not just that the transaction failed.
- **False positives**: the throw is in a handler whose inbound message is bounceable and the bounce restores the asset (TON-08); the check runs at the entry contract before any asset moved.
- **Fix**: wrap the whole post-arrival body in `try`/`catch` (FunC/Tolk) or validate into a "refund" branch; on any failure send the recorded asset and amount back to the original sender (TON-18) and keep the TON for gas accounted (TON-17); validate the next action at the entry contract, before the first asset moves.
- **Source**: Mayan TON (OtterSec, 2025-02) OS-MTN-ADV-07 (stop check before `try` skips the jetton refund): https://osec.io/reports/1d584d4e-4146-8048-8a81-ee94ec8a8725 ; Torch DEX (Zellic, 2025-01) 3.10 (next-action validation throws without refund): https://2186085260-files.gitbook.io/~/files/v0/b/gitbook-x-prod.appspot.com/o/spaces%2FLog7O0J3oIzgJu3kOFtL%2Fuploads%2FuH1Y2RMTptrVoxpmgAd1%2FTorch%20DEX%20-%20Zellic%20Audit%20Report.pdf?alt=media&token=d9a5ebbf-5b0e-4481-bc35-941c4fccb032 ; related TON-23, TON-11; bench ton-5, ton-6 (release round 2026-12)
