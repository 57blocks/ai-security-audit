---
name: sec-web3-ton
description: >-
  Security checklist for TON smart contracts (FunC / Tact / Tolk). Triggers when writing or auditing *.fc, *.func, *.tact, *.tolk contracts or Blueprint wrappers: async messages and bounce rollback, sender/workchain checks, external message replay and accept_message, send modes 64/128/+2/+32, gas and storage fees, Jetton/NFT standards, cell parsing, randomness, set_code upgrades, message races.
globs: ["**/*.fc", "**/*.func", "**/*.tact", "**/*.tolk", "**/wrappers/**/*.ts"]
user-invocable: false
---

# sec-web3-ton · TON contract security (FunC / Tact / Tolk)

## Scope

Smart contracts on the TON blockchain and their Blueprint test/wrapper code. Languages: **FunC** (`.fc`/`.func`), **Tact** (`.tact`), **Tolk** (`.tolk`); each item's code examples use the most common language for that case, and the concepts apply to all three.

## Read first

- **Read `sec-web3-common` first** ([../sec-web3-common/SKILL.md](../sec-web3-common/SKILL.md)): access control W3-01~06, precision W3-17~21, accounting W3-22~27, signatures W3-28~32, DoS W3-38~42, cross-chain/async messages W3-52~53. This pack covers only what is TON-specific.
- Severity follows [severity.md](../sec-core/severity.md); P0/P1 must include `file:line` + exploit path + impact.
- PoC template: [refs/poc-guide.md](refs/poc-guide.md)

## Attacker model and platform guarantees

**TON's core difference**: contracts can **only send each other asynchronous messages**. After A sends a message to B, A's transaction is finished and its state committed; B processes it in some later block (possibly on another shard). A business flow = a **message chain (trace)** spanning multiple contracts and blocks; there is no cross-contract atomicity on-chain and no automatic rollback.

**Assume the attacker controls**: the body of any internal message sent to the contract, the attached TON amount, the bounce flag (but **cannot forge** an internal message's `src`); arbitrary external messages (carry no funds; the contract pays the gas itself); deploying arbitrary contracts (including impostor jetton wallets and same-name jetton masters); inserting parallel message chains while yours is in progress; observing on-chain and pending messages and front-running.

**Already excluded by the platform — do not report**:

| Do not report | Why | But still check |
|---|---|---|
| Forged internal message sender | `src` is filled in by validators; `sender()` / `in.senderAddress` is trustworthy | "Who" the sender is: anyone can deploy a contract and send messages (TON-01, TON-02) |
| Silent integer overflow | TVM integers are 257-bit; arithmetic overflow throws exit 4; out-of-range `store_uint` throws exit 5 | Negative numbers not rejected (TON-25); FunC constant folding swallows exceptions (TON-26) |
| EVM-style synchronous reentrancy | No synchronous calls; message handling never nests | Async interleaving: two message chains executing alternately (TON-24) |
| Partial writes within one transaction | An exception in the compute phase discards c4/c5 changes | A throw after `commit()` does not roll back the committed part; partial execution across messages (TON-23) |
| Contract A reading contract B's getter | Synchronously reading others' state on-chain is **impossible**; get methods are for off-chain use only | Design uses message request/response and handles response latency and forgery (TON-12) |
| External message replay on standard wallets (v3/v4/v5, highload v3) | Wallet code has built-in seqno / expiry / subwallet ID checks | External message entry points **written by the project** (TON-05, TON-06) |

## Checklist

### 1. Messages and senders

### TON-01 Privileged operation does not verify sender · default P0
- **What to look for**: handlers for admin operations (change owner, change fee, withdraw, mint, set_code, destroy) do not compare `sender()` / `in.senderAddress` with the stored admin; or use an **address carried in the body** for the permission check; Tact `receive(msg: SetFee)` does not call `self.requireOwner()` (Misti detector: `unprotectedCall`).
- **How to confirm**: send the op from an arbitrary wallet and see whether state changes or funds move out.
- **False positives**: operations permissionless by design (anyone can trigger and cannot profit).
- **Fix**:
  ```tolk
  assert (in.senderAddress == storage.owner) throw ErrCode.NotOwner;
  ```
  ```tact
  receive(msg: SetFee) { self.requireOwner(); self.fee = msg.fee; } // with Ownable
  ```
- **Source**: ton-org/docs@a474c2a5 contracts/techniques/security.mdx §Account destruction, §Contract code updates; nowarp/misti@2d6a5613 src/detectors/builtin/unprotectedCall.ts; corresponds to W3-01

### TON-02 Forged Jetton `transfer_notification` · default P0
- **What to look for**: a DEX/vault/escrow receiving `transfer_notification` (op `0x7362d09c`) credits directly by its `amount` and `sender` without verifying that the message `src` is **this contract's jetton wallet for that jetton** — anyone can send this op directly.
- **How to confirm**: send op `0x7362d09c` with a forged amount directly from the attacker wallet and see whether it is credited as a deposit.
- **False positives**: the contract stores the trusted wallet address and compares `sender() == trusted_jetton_wallet`.
- **Fix**:
  ```tolk
  JettonNotify => {
      assert (in.senderAddress == storage.trustedJettonWallet) throw ErrCode.WrongJettonWallet;
      // msg.jettonAmount / msg.fromAddress are now trustworthy
  }
  ```
- **Source**: ton-org/docs@a474c2a5 contracts/techniques/on-chain-jetton-processing.mdx; contracts/standard/tokens/jettons/how-it-works.mdx; corresponds to W3-45

### TON-03 Unreliable source of the trusted jetton wallet address · default P1
- **What to look for**: the contract's "own jetton wallet address" is set by any caller, read from a user message, or compared directly against the jetton master address; multi-jetton contracts do not bind master and wallet one-to-one (token A's wallet impersonating token B).
- **How to confirm**: is the setter callable only by the owner, or does the value come from the master's `take_wallet_address` (TEP-89) response with `sender == master` verified; or is the address computed on-chain from the master's wallet code?
- **False positives**: trusted deployer and the owner sets it immediately after deployment (documented "manual management" approach).
- **Fix**: at initialization send `provide_wallet_address` (op `0x2c76b973`) to the master, accept only `take_wallet_address` (op `0xd1735400`) with `sender == jettonMaster`, and make it immutable once written.
- **Source**: ton-org/docs@a474c2a5 contracts/techniques/on-chain-jetton-processing.mdx (Manual / Automatic discovery / Get-method emulation)

### TON-04 Address workchain or format not verified · default P2
- **What to look for**: accepting user-supplied destination addresses without checking the workchain (basechain = 0), allowing masterchain (-1, expensive) or invalid workchain addresses that make fund transfers fail/get stuck; `addr_none` treated as a valid address (Misti detector: `zeroAddress`).
- **How to confirm**: pass `-1:...` or `addr_none` as the payee address.
- **False positives**: the protocol explicitly supports masterchain.
- **Fix**: Tolk `forceChain(addr)` / FunC `force_chain(addr)` (check that the workchain from `parse_std_addr` == 0).
- **Source**: ton-org/docs@a474c2a5 contracts/techniques/security.mdx §TON address representation issues; misti@2d6a5613 zeroAddress.ts

### TON-05 External messages lack replay protection · default P0
- **What to look for**: `recv_external` / `onExternalMessage` verifies the signature and executes, but the signed data does not include `seqno` (or it is not incremented), `valid_until`, or a contract/subwallet ID — anyone can rebroadcast the same external message; the signature covers only some parameters (see TON-07).
- **How to confirm**: send the same external message twice and see whether it executes twice.
- **False positives**: standard wallet contracts.
- **Fix**: sign `contractId + seqno + validUntil + all business parameters`; after verification `accept` → `seqno += 1` → save → `commit()` (Tolk `commitContractDataAndActions()`), so later exceptions cannot roll back the seqno.
- **Source**: ton-org/docs@a474c2a5 contracts/techniques/security.mdx §Missing replay protection; foundations/messages/external-in.mdx; corresponds to W3-28~31

### TON-06 `accept_message` before validation · default P1
- **What to look for**: the external message handler calls `accept_message()` / `acceptExternalMessage()` (or `set_gas_limit`) before verifying the signature/seqno. After accepting, the contract balance pays all gas, and an attacker can send unlimited invalid external messages to drain the balance.
- **How to confirm**: send an external message with a wrong signature and see whether the contract balance decreases.
- **False positives**: validation before accept is complete (signature, seqno, expiry, subwallet ID).
- **Fix**: put all validation before accept (done within the free `gas_credit`).
- **Source**: ton-org/docs@a474c2a5 contracts/techniques/security.mdx §Unconditional accepting of external messages

### TON-07 Signature not bound to recipient and key parameters · default P0
- **What to look for**: internal or external messages carrying signed authorization (e.g. claim vouchers, off-chain signed withdrawals) where the signature covers only `data` and the payee is `sender()` or another unsigned field — pending messages are public, so an attacker copies the signature, changes the payee and submits first. Claim / payment vouchers (tickets, off-chain signed payout / claim) that sign an `address` but never compare it with `sender()`, or whose signed data lacks the contract address, network (`global_id` / workchain) and a one-time nonce and do not record used vouchers — anyone who obtains a public ticket (or the same person with a new wallet, or against a newly deployed contract) can claim repeatedly: rate **P0**.
- **How to confirm**: copy the victim's signature and submit it with your own address; for tickets: submit the same ticket from a brand-new wallet (especially when a counter / beacon derived from sender starts at 0), then submit it to another deployment.
- **False positives**: the signature covers `to`, amount, seqno, and contract ID.
- **Fix**: the signed data structure includes `to`, `amount`, `seqno`, `validUntil`, contract address/ID; at claim `require(ticket.address == sender())` and record used payout_ids / signature hashes.
- **Source**: ton-org/docs@a474c2a5 contracts/techniques/security.mdx §Preventing front-running with signature verification; corresponds to W3-30; bench ton-1 SEC-001 (a real Critical missed by the reference report)

### TON-08 Bounced messages not handled, deducted state not rolled back · default P0
- **What to look for**: the contract first deducts local state (balance, shares, inventory) and then sends a bounceable message, but has no `onBouncedMessage` / `bounced(msg: ...)` / FunC handling of `flags & 1`, or the handler does not restore state — when downstream fails, funds come back but the books do not, or funds/vouchers are lost permanently. For handlers that exist but roll back with relative arithmetic, see TON-43.
- **How to confirm**: make the downstream contract fail (insufficient balance, target not deployed) and see whether the sender's state is restored.
- **False positives**: the message sent is non-bounceable and the consequences of downstream failure are designed for (e.g. downstream actively sends a refund back).
- **Fix**:
  ```tolk
  fun onBouncedMessage(in: InMessageBounced) {
      in.bouncedBody.skipBouncedPrefix();
      val op = in.bouncedBody.loadUint(32);
      var storage = lazy Storage.load();
      if (op == OP_INTERNAL_TRANSFER) { val amount = in.bouncedBody.skipBits(64).loadCoins(); storage.balance += amount; storage.save(); }
  }
  ```
- **Source**: ton-org/docs@a474c2a5 foundations/messages/internal.mdx §Bounces; tolk/features/message-handling.mdx §onBouncedMessage; contracts/standard/tokens/jettons/how-it-works.mdx

### TON-43 Bounce handler rolls back with relative arithmetic (`nonce -= 1`, `counter -= 1`) · default P1
- **What to look for**: there is a `bounced(msg: ...)` / `onBouncedMessage` / FunC `flags & 1` branch, but rollback is written as relative arithmetic (`self.nonce -= 1`, `counter -= 1`, `balance += fixed value`) instead of restoring the exact values carried in the bounce body (nonce, amount, order ID). With several messages in flight at once, the rollback lands in the wrong place: an already-used nonce / voucher becomes usable again (replayable claims), or someone else's count is changed. The preconditions for triggering a bounce (downstream rejection, `Stop`, the counterparty contract's insufficient balance) can usually be created by an ordinary user — e.g. draining the counterparty's balance through normal withdrawals, or racing other withdrawals — and are not privileged preconditions.
- **How to confirm**: send two messages with different nonces concurrently and let only the first bounce; check whether the counter after rollback points to a value already used by the second, then replay with that value. Write out the ordinary-user path that makes downstream reject.
- **Severity**: default P1; do not downgrade because "downstream must reject first / balance must be insufficient first" or "other issues must be fixed before it is exploitable". Funds can be claimed repeatedly without limit → P0.
- **False positives**: only one related message can be in flight at a time (the entry point locks by state until a receipt or bounce returns); rollback values are taken from the bounce body.
- **Fix**:
  ```tact
  bounced(msg: bounced<PayoutOk>) {
      // carry the nonce in the first 224 bits of the body and restore the exact value, not self.nonce -= 1
      self.usedNonces.set(msg.nonce, null);
  }
  ```
  Put the fields needed for rollback in the first 224 bits of the outgoing message (bounce keeps only this part); or use a "used set + delete by ID" instead of a monotonic counter.
- **Source**: bench ton-1 PAY-2 (`nonce -= 1` in Payouts.tact `bounced(PayoutOk)`; it was downgraded two levels from TON-08's P0 to P2, hence a separate item); ton-org/docs@a474c2a5 foundations/messages/internal.mdx §Bounces

### TON-09 Bounce message parsed incorrectly or treated as a normal message · default P1
- **What to look for**: FunC `recv_internal` does not check the bounced flag first, so a bounce message (body starting with `0xFFFFFFFF`) falls into a normal op branch; the legacy format returns only the **first 256 bits** of the original body, so rollback fields (amount, address) after 256 bits or in a ref cannot be read; Tact `bounced<T>` keeps only the fields that fit in the remaining bits; mixing old and new bounce formats (`0xFFFFFFFF` vs `0xFFFFFFFE`).
- **How to confirm**: compare against the outgoing message layout and confirm the rollback fields are within the first 256 bits (op 32 + query_id 64 + coins ≤124 bits usually fits).
- **False positives**: RichBounce / new format used and fully parsed.
- **Fix**: put FunC `if (flags & 1) { on_bounce(in_msg_body); return (); }` first; place key fields at the front of the message, or use `BounceMode.RichBounce`.
- **Source**: ton-org/docs@a474c2a5 foundations/messages/internal.mdx §Default bounce, §New bounce format; tolk/features/message-handling.mdx §BounceMode

### TON-10 Wrong bounce flag choice · default P2
- **What to look for**: sending TON as bounceable to an address that may not be deployed (a new user wallet) — funds bounce back and the user receives nothing; sending a message that needs rollback to a contract as non-bounceable — after failure the funds stay with the counterparty or are lost; the frontend mixing bounceable (`EQ…`) and non-bounceable (`UQ…`) address formats.
- **How to confirm**: send to an uninitialized address and observe the result.
- **False positives**: the business accepts bounce-backs (the contract then records them as claimable).
- **Fix**: pay end users non-bounceable and confirm off-chain; inter-contract business messages bounceable + TON-08 rollback.
- **Source**: ton-org/docs@a474c2a5 foundations/messages/internal.mdx §Bounces; contracts/techniques/security.mdx §TON address representation issues

### TON-11 op routing defects: unknown ops silently accepted, text receiver conflicts · default P2
- **What to look for**: unknown ops do not `throw` (attached TON is swallowed and user mistakes cannot be refunded); confusing an empty body with a "text comment that is only 32 zero bits"; in Tact, constant text receivers overlapping a generic `receive(msg: String)` making branches unreachable (Misti detector: `stringReceiversOverlap`); Tact implicitly generated opcodes inconsistent with other contracts' conventions (Misti: `implicitOpcode`).
- **How to confirm**: send a random op, an empty body, and a text comment once each.
- **False positives**: the contract is designed to accept empty messages as donations.
- **Fix**: `else => { assert (in.body.isEmpty()) throw 0xFFFF }`; in Tact declare explicitly `message(0x12345678) Foo {}`.
- **Source**: ton-org/docs@a474c2a5 tolk/features/message-handling.mdx; misti@2d6a5613 stringReceiversOverlap.ts, implicitOpcode.ts

### TON-12 Using an async response as synchronous data · default P1
- **What to look for**: after "querying" another contract for a balance/price, the contract uses the response directly on arrival without verifying the response's `sender` and `query_id` and without considering state changes before the response arrives; or assumes it can read others' get methods.
- **How to confirm**: forge a response message (anyone can send the same op); insert a state-changing message between request and response.
- **False positives**: response source verified + required state locked at request time.
- **Fix**: the response handler verifies `sender == queried contract` and a matching `query_id` (stored in a pending map), and re-validates against the state snapshotted at request time.
- **Source**: ton-org/docs@a474c2a5 contracts/techniques/security.mdx §Pulling data from another contract

### TON-40 Generic executor reaches its own / child contracts' privileged entry points under its own identity · default P1
- **What to look for**: multisigs, DAOs, wallets and other contracts that can execute "arbitrary send_message actions", whose own address is also the privileged sender for some entry points: a child contract's (order / proposal) `init` / approve only checks `sender == parent`; the parent has a self-call entry point with `sender == myAddress()` (execute_internal and the like); a single batch of actions can first change parameters (add itself as signer / proposer, lower the threshold), then send itself new_order / approve, and finally change them back. The result: signers approve order A, but actions hidden in A bypass the thresholds of orders B / C.
- **How to confirm**: list every branch with `sender == this contract / parent / computed child address` and ask for each "can an already-approved order construct this message with send_message?". Write a malicious order in the sandbox: action1 = send `init` to another order (with arbitrary `signer_index`); or action1 = update_params (add self) + action2 = send new_order / approve to self + action3 = restore parameters, and see whether other orders' thresholds can be bypassed. Claims in code comments like "only trusts itself" or "no security issue" are hypotheses to falsify, not reasons to dismiss.
- **False positives**: the executor rejects destinations that are itself or a computable child address before sending (or allows only allowlisted ops); a child's "repeated init" branch does not count as approval, or requires the original signer's own signature. Self-administration that signers approved as that exact action (an order whose only purpose is the parameter change) is not a bypass; report only when another order's quorum can be skipped.
- **Fix**: in execute, reject `dest == myAddress()` and child addresses; repeated init does not count as a vote; a parameter-change action may only be the last in an order, or execution of the batch stops after the change.
  ```tolk
  assert (action.dest != contract.getAddress() && !isChildOrder(action.dest)) throw ERR_FORBIDDEN_DEST;
  ```
- **Source**: bench ton-2 TOB-TON-MSIG-6, TOB-TON-MSIG-7 (Trail of Bits 2024-03 multisig v2 audit)

### 2. Funds, gas and send modes

### TON-13 Mode 128 (`SEND_MODE_CARRY_ALL_BALANCE` / `SendRemainingBalance`) can be abused · default P0
- **What to look for**: a path triggerable by ordinary users replies/refunds with mode 128 — the entire contract balance (including other users' funds and the storage fee reserve) goes to the caller; in the same transaction other messages are sent first and then 128 is used, leaving earlier messages underfunded or breaking ordering assumptions (Misti detector: `suspiciousMessageMode`).
- **How to confirm**: trigger the path as an ordinary user and see whether the amount received far exceeds the attached value.
- **False positives**: an owner-only "sweep" operation where the whole balance belongs to the owner.
- **Fix**: refund with mode 64 (carry the remaining inbound value) or an explicit amount; when a balance must be kept, `raw_reserve` first and then mode 128 (see TON-19).
- **Source**: ton-org/docs@a474c2a5 foundations/messages/modes.mdx; contracts/techniques/security.mdx §Return gas excesses carefully; misti@2d6a5613 suspiciousMessageMode.ts

### TON-14 Wrong combination of mode 64 with multiple messages · default P1
- **What to look for**: mode 64 (`SEND_MODE_CARRY_ALL_REMAINING_MESSAGE_VALUE` / `SendRemainingValue`) used multiple times in one transaction — after the first, the remaining inbound value is zero, so later messages are paid from the contract balance or fail (exit 37); mode 64 and 128 used together (exit 34); not realizing mode 64 deducts this transaction's gas fee.
- **How to confirm**: list every message each handler sends and its mode, and compute each `final_value` using the algorithm in modes.mdx.
- **False positives**: only one message is sent.
- **Fix**: `raw_reserve` a fixed retention first, use explicit amounts for the other messages, and mode 64 or 128+reserve for the last.
- **Source**: ton-org/docs@a474c2a5 foundations/messages/modes.mdx §Behavior, §Errors

### TON-15 `+2` (IGNORE_ERRORS) swallows send failures · default P1
- **What to look for**: messages that transfer/return funds use mode `+2`; send failures (insufficient balance, invalid address) are ignored while local state has already been deducted — user funds vanish; or `+2` used to mask mode calculation errors.
- **How to confirm**: construct a send failure (invalid destination, insufficient balance) and check that state and funds stay consistent.
- **False positives**: used only for "best-effort" excess refunds (Jetton standard practice).
- **Fix**: no `+2` on critical funds messages; add `+16` (`SEND_MODE_BOUNCE_ON_ACTION_FAIL`) so an action failure rolls back/bounces as a whole.
- **Source**: ton-org/docs@a474c2a5 foundations/messages/modes.mdx (+2, +16 semantics)

### TON-16 Race and missing authentication in mode 128+32 self-destruct · default P0
- **What to look for**: `SEND_MODE_CARRY_ALL_BALANCE | SEND_MODE_DESTROY` (160) destroys the account: triggerable by non-owners, in-flight operations not settled, destination not verified; messages still in flight after destruction arrive at a deleted address (funds lost, or the address can be redeployed to its initial state with the same StateInit).
- **How to confirm**: who can trigger it; are there unfinished message chains at trigger time?
- **False positives**: one-shot contracts (e.g. a single escrow) destroyed by a trusted party in their terminal state.
- **Fix**: authenticate `in.senderAddress`, require an explicit terminal state, settle all pending items, verify the balance recipient; document handling of messages arriving after destruction.
- **Source**: ton-org/docs@a474c2a5 contracts/techniques/security.mdx §Account destruction

### TON-17 Entry point does not verify that attached TON covers the whole message chain · default P1
- **What to look for**: the entry contract only checks `msg_value > 0` or only estimates its own gas; later contracts fail mid-chain due to insufficient gas/forward fees/storage fees — earlier contracts' state is already committed and cannot be rolled back (partial execution).
- **How to confirm**: run the full flow with the minimum amount that just passes the entry check and see whether it fails at hop N leaving inconsistent state.
- **False positives**: every hop's failure has bounce rollback (TON-08).
- **Fix**: compute the entry minimum as `Σ(per-hop compute fee + forward fee) + n × freeze_due_limit + forward_ton_amount`; measure the constants in tests (`printTransactionFees`).
- **Source**: ton-org/docs@a474c2a5 contracts/techniques/gas.mdx §Receiver requirements; contracts/techniques/security.mdx §Gas limitation

### TON-18 Excess refund wrong or usable to drain the contract · default P1
- **What to look for**: refund computed from "the user's declared value" rather than the actual remainder, returning more TON than received; `response_destination` freely chosen by the user with the refund in mode 128; excess never refunded (funds accumulate in the contract); excess refunded to `sender()` instead of the original user (an intermediate contract collects it).
- **How to confirm**: call with very little TON attached and see whether the refund exceeds the attached value.
- **False positives**: Jetton standard: `excesses` (op `0xd53276db`) mode 64 + `+2` refunded to `response_destination`.
- **Fix**: refund excess with mode 64 (without +1) carrying the remaining inbound value; never refund by user-supplied numbers.
- **Source**: ton-org/docs@a474c2a5 contracts/techniques/security.mdx §Return gas excesses carefully; jettons/how-it-works.mdx

### TON-19 No storage fee reserve: frozen after balance is emptied · default P1
- **What to look for**: the contract transfers out its entire balance (mode 128 or computed exactly to 0) without `raw_reserve`; a long-idle contract whose storage debt exceeds `freeze_due_limit` gets **frozen** (state reduced to a hash; unfreezing requires the original StateInit), and is deleted when the debt grows further — user funds and Jetton wallets get locked.
- **How to confirm**: compute worst-case storage fees; check whether a minimum balance is reserved before sending.
- **False positives**: short-lived contracts with a self-destruct design.
- **Fix**: first `raw_reserve(MIN_TON_FOR_STORAGE, 2)` (`ReserveAtMost`: reserve at most this value, no error if the balance is insufficient; add `ReserveAddOriginalBalance`(4) when "keep the original balance" is needed), then mode 128; in Tolk/Tact use the corresponding reserve function (Tact `nativeReserve(amount, ReserveAtMost)`); the entry check ensures the attached value covers `freeze_due_limit`.
- **Source**: ton-org/docs@a474c2a5 contracts/techniques/gas.mdx (freeze_due_limit, TON Unfreezer); foundations/fees.mdx §Storage fees

### TON-20 Storage that users can grow without bound · default P1
- **What to look for**: users can write entries into a dict/map inside the contract (per user, per order) with no deletion/cap (Misti detector: `unboundMap`) — storage fees keep rising and per-cell/dictionary operation gas grows until critical operations exceed gas; use the sharded "one child contract per user" pattern (like jetton wallets).
- **How to confirm**: after stuffing in many entries, measure the gas and storage fees of key handlers.
- **False positives**: a hard cap on the number of entries.
- **Fix**: per-user child contracts; caps and deletion paths for maps; charge a storage deposit per entry.
- **Source**: misti@2d6a5613 unboundMap.ts; contracts/techniques/security.mdx §Gas limitation

### TON-21 User-controlled `forward_ton_amount` / forwarding parameters make the contract pay · default P2
- **What to look for**: when the contract sends jetton transfers on behalf of users, `forward_ton_amount`, `forward_payload` size and attached TON come from user parameters but are paid from the contract balance; the user can make the contract pay for large forwards or huge payloads.
- **How to confirm**: set a large `forward_ton_amount` and see who pays.
- **False positives**: the user's attached value already covers it and is checked at the entry point (TON-17).
- **Fix**: `assert (in.valueCoins >= fees + msg.forwardTonAmount)`; limit payload size.
- **Source**: ton-org/docs@a474c2a5 jettons/how-it-works.mdx (`forward_ton_amount` must be less than the attached value)

### TON-22 Sending messages in a loop, exceeding the action limit · default P2
- **What to look for**: sending messages inside a loop (batch dividends, airdrops) — a single transaction has a cap on the number of actions (about 255), and the action phase fails beyond it; user-controllable loop length (Misti detector: `sendInLoop`).
- **How to confirm**: run tests at maximum batch size and check `actionResultCode`.
- **False positives**: the loop count is a small constant.
- **Fix**: process in batches, continuing each batch via a self-sent message; pull-based claims.
- **Source**: misti@2d6a5613 sendInLoop.ts; corresponds to W3-38, W3-39 (the action limit value comes from memory; see README)

### TON-41 Balance sufficiency checked with `myBalance()` / `get_balance()`: already includes this message's attached TON · default P1
- **What to look for**: checks like `require(myBalance() > reserve + amount)`. The balance in the compute phase **already includes** the inbound message's value (and this transaction's gas has not yet been deducted), so the check is inflated by TON the caller attaches; if the contract then sends with mode 64 / `SendRemainingValue`, the actual outflow = the specified amount + the remaining inbound value, the check underestimates spending, and the contract can be drained below its reserve or the payment fails.
- **How to confirm**: call the entry point with a large amount of TON attached and see whether the balance check passes while, after sending, the contract balance falls below the reserve / the send fails; in the sandbox print both `myBalance()` and `myBalance() - context().value`.
- **False positives**: the check already uses `myBalance() - context().value`; or `nativeReserve` / `raw_reserve` locks the reserve before sending and payments use explicit amounts. A constant added in the check only offsets the inbound value if the entry point restricts `ctx.value` to equal that constant (or caps it); `require(ctx.value >= X)` is only a **lower bound**, the caller can attach far more than X, and it is not a reason to dismiss — re-derive with the extreme of the caller-controlled value (far above X), and if a sandbox is available, run "How to confirm" before concluding.
- **Fix**: available balance = `myBalance() - context().value`; lock the reserve before critical payments (Tact `nativeReserve(storageReserve, ReserveExact)`, FunC `raw_reserve`); pay explicit amounts, not stacked with mode 64.
- **Source**: bench ton-1 PAY-1 (a `>=` lower bound was mistaken for an equality and the finding wrongly dismissed); TON transaction phase semantics (the credit phase adds the inbound value to the balance before the compute phase)

### TON-42 Child / escrow contract balance unrecoverable in non-success terminal states · default P2
- **What to look for**: a factory contract deploying child contracts (order, proposal, escrow, vesting) forwards the user's entire attached value into them (`msg_value >= minimal_value`, no cap); the child sends out its balance only on the "successful execution" path. In terminal states such as expired, voided (after a threshold or signer change it can never gather enough votes), or marked completed after a downstream bounce, there is no withdraw / refund / self-destruct return.
- **How to confirm**: draw the child contract state machine and for each terminal state ask "where does the balance go, who can recover it?"; in the sandbox let an order expire, or change signers so the threshold is never reached, and confirm the balance is permanently nonzero and no op can move it out. Estimate the loss by the amount that can actually be sent in, not by a single fee.
- **False positives**: the child only holds a storage-reserve-level balance; the parent transfers only minimal_value at deployment and refunds the excess immediately.
- **Fix**: after expiry / voiding, allow anyone to trigger returning the balance (minus storage fee) non-bounceable to the creator or parent; on a bounce of execute, clear the executed flag or refund; the parent transfers only the minimum the child needs.
- **Source**: bench ton-2 TOB-TON-MSIG-4, TOB-TON-MSIG-5

### 3. State, arithmetic and concurrency

### TON-23 Cross-contract flow without compensation/rollback design (partial execution) · default P0
- **What to look for**: a business flow spanning several hops (user → router → pool → jetton wallet) where, if any hop fails, no one restores the state already committed earlier: the pool has deducted reserves but the transfer failed, shares were minted but the asset never arrived. Common with "change state first, then send a message, no bounce handling on failure".
- **How to confirm**: draw the full trace and ask for each hop "what happens if it fails here (insufficient gas, validation failure, frozen target)?"; inject failures hop by hop in the sandbox.
- **False positives**: every hop is idempotent or has a bounce rollback/refund path.
- **Fix**: carry-value pattern: value flows with the message and is booked finally only after the recipient confirms; every downstream message that can fail is bounceable and rolled back on bounce; keep a "pending confirmation" state instead of going straight to the final state.
- **Source**: ton-org/docs@a474c2a5 contracts/techniques/gas.mdx §Receiver requirements; contracts/techniques/security.mdx §Race condition of messages; corresponds to W3-53

### TON-24 Message race: check result stale by a later hop · default P1
- **What to look for**: hop 1 checks "balance sufficient / not yet claimed / price within range", but execution happens only at hop 3; meanwhile the attacker starts another message chain in parallel that consumes the same balance or moves the price (double-spend, double claim).
- **How to confirm**: send two flows in parallel in the sandbox and interleave the processing order with step-by-step execution.
- **False positives**: hop 1 already deducted/locked the required resources.
- **Severity note**: on TON, a swap sent to a DEX without min-out (W3-33) defaults to P2; when pricing happens at a later hop and other messages can be inserted in between (the case in this item), use W3-33's default P1.
- **Fix**: check and deduct in the same transaction (lock first, then send); use pending flags/nonces against duplicates; re-validate at final execution; if a multi-hop flow's check can be bypassed by the user taking another path (e.g. transferring jettons directly to the master's wallet), switch to a single-hop, owner-initiated flow (user transfer → master settles upon receiving `transfer_notification`) to reduce the attack surface of intermediate hops.
- **Source**: ton-org/docs@a474c2a5 contracts/techniques/security.mdx §Race condition of messages; bench ton-1 BCJ-5

### TON-25 Signed integers: negative amounts transfer in reverse · default P0
- **What to look for**: amounts/votes read as `int` (257-bit signed at runtime in Tolk) or with FunC `load_int`, without rejecting negatives — transferring out a negative amount equals transferring in; `fromBalance -= amount` increases the balance when amount is negative.
- **How to confirm**: send `amount = -1000`.
- **False positives**: the type is `coins`/`uint64` and parsing uses `load_coins`/`load_uint`.
- **Fix**: `assert (amount > 0) throw 997; assert (fromBalance >= amount) throw 998;` use `coins` / `uintN` field types.
- **Source**: ton-org/docs@a474c2a5 contracts/techniques/security.mdx §Signed/unsigned integer vulnerabilities

### TON-26 Division precision, divide-before-multiply and known FunC compiler issues · default P1
- **What to look for**: divide before multiply (Misti detector: `divideBeforeMultiply`); FunC `/` rounding toward negative infinity affecting negatives; precision loss in intermediates from not using `muldiv`; known FunC constant-folding issue: `muldiv(0, x, z)` is replaced by 0 without checking `z == 0`, and overflow exceptions of some expressions are optimized away — code relying on "division by zero/overflow will throw" as validation may fail.
- **How to confirm**: boundary-value unit tests; check whether "arithmetic exceptions" are used as input validation.
- **False positives**: explicit `throw_unless` validates the denominator and range.
- **Fix**: `muldiv(a, b, c)` with an explicit `throw_unless(ERR_ZERO, c > 0)`; rounding direction favors the protocol.
- **Source**: ton-org/docs@a474c2a5 languages/func/known-issues.mdx; misti@2d6a5613 divideBeforeMultiply.ts; corresponds to W3-17, W3-18

### TON-27 Cell parsing and serialization errors · default P2
- **What to look for**: not calling `end_parse()` after reading a message/storage (trailing extra data ignored, possibly a sign of format confusion); writing with `store_uint` and reading with `load_int` (type mismatch); reading past the slice (exit 9), writing over 1023 bits or 4 refs (exit 8) (Misti detector: `cellBounds`); storage layout inconsistent between load and save.
- **How to confirm**: compare read and write sequences for each structure; construct truncated or oversized bodies.
- **False positives**: Tolk/Tact auto-serialized structs (but still confirm the strictness setting of `fromSlice`).
- **Fix**: `in_msg_body.end_parse()`; write read and write functions in pairs and unit-test the round trip.
- **Source**: ton-org/docs@a474c2a5 contracts/techniques/security.mdx §Incorrect data type handling; misti@2d6a5613 cellBounds.ts

### TON-28 Randomness predictable or manipulable by validators · default P1
- **What to look for**: using `random()` / `rand()` / Tact `nativeRandom` without first calling `randomize_lt()` / `random.initialize()` / `nativeRandomizeLt()` (Misti detector: `ensurePrgSeed`) — predictable within the same block; randomness used in external message handlers; high-value lotteries using only single-block randomness (validators can choose the seed/which block to include).
- **How to confirm**: confirm the seed source; weigh the prize pool value against the validator's gain from manipulation.
- **False positives**: used only for cosmetic attributes.
- **Fix**: `randomize_lt()` first; for medium value, span blocks (block skipping); for high value, commit-reveal or an external VRF.
- **Source**: ton-org/docs@a474c2a5 contracts/techniques/random.mdx, security.mdx §Insecure random numbers; misti@2d6a5613 ensurePrgSeed.ts

### TON-29 Sensitive data on-chain · default P2
- **What to look for**: password hashes, private keys, answers, low-entropy secrets in storage or messages — contract state and messages are all public and can be read via emulation; low-entropy hashes can be brute-forced offline.
- **How to confirm**: search storage structures for secret/password/answer fields.
- **False positives**: encrypted with the key not on-chain.
- **Fix**: do not store secrets on-chain; when needed, use commit-reveal (`hash(value, salt)`).
- **Source**: ton-org/docs@a474c2a5 contracts/techniques/security.mdx §Sending sensitive data on-chain

### TON-30 throw uses reserved exit codes · default P3
- **What to look for**: `throw(0)`/`throw(1)` are treated as compute-phase success, so failures are mistaken for success; using TVM/compiler-reserved codes 2–255 makes errors hard to distinguish (Misti detector: `exitCodeUsage`).
- **How to confirm**: search the constants in `throw(`/`throw_if(`/`throw_unless(`.
- **False positives**: none.
- **Fix**: use custom error codes above 256 (ton-org suggests the developer range within 100–65535, Misti requires ≥256; ≥256 is the safer choice).
- **Source**: ton-org/docs@a474c2a5 contracts/techniques/security.mdx §Invalid throw values; misti@2d6a5613 exitCodeUsage.ts

### TON-31 Function return values (success flags) ignored · default P2
- **What to look for**: success flags returned by `dict.delete(key)`, `udict_delete?`, `slice_hash` comparisons, `check_signature`, etc. are not checked (Misti detector: `unusedExpressionResult`) — a deletion/validation assumed to succeed did not actually happen. A `check_signature` result not used in `throw_unless` is P0.
- **How to confirm**: search calls returning `int`/`(cell, int)` and check whether the result is assigned and used.
- **False positives**: the result genuinely does not matter.
- **Fix**: `val ok = infoDict.delete(index); assert (ok) throw ErrCode.DictDelete;`
- **Source**: ton-org/docs@a474c2a5 contracts/techniques/security.mdx §Missing function return value checks; misti@2d6a5613 unusedExpressionResult.ts

### TON-32 Unbounded loops and uncatchable out-of-gas · default P1
- **What to look for**: loop counts determined by user input or storage size (Misti detectors: `unboundLoop`, `suspiciousLoop`); out-of-gas (exit 13) cannot be caught in the contract, so critical paths (withdrawal, liquidation) that exceed gas fail permanently.
- **How to confirm**: measure gas with maximum-size data.
- **False positives**: the loop bound is a small constant.
- **Fix**: limit items processed per call; split work across multiple messages.
- **Source**: ton-org/docs@a474c2a5 contracts/techniques/security.mdx §Gas limitation; misti@2d6a5613 unboundLoop.ts, suspiciousLoop.ts; corresponds to W3-38

### 4. Upgrades and standard implementations

### TON-33 `set_code` / `set_data` upgrade without authentication, without delay, or with faulty migration · default P0
- **What to look for**: the upgrade handler does not verify admin; a single admin wallet can replace code immediately (no timelock, no exit window for users); new data written by `set_data` does not match the new code's layout; for high-frequency contracts (DEX pools) data prepared before the upgrade is stale (should be migrated in the new code); executing third-party code cells (`set_code` from the user, library cells).
- **How to confirm**: send an upgrade message as non-admin; compare old and new storage layouts.
- **False positives**: the contract is not upgradeable (no `set_code`).
- **Fix**: authentication + delayed upgrade (Request → wait → Approve/Reject); for hot upgrades use `setCodePostponed` and then call the new code's migration function in the same transaction; multisig admin.
- **Source**: ton-org/docs@a474c2a5 contracts/techniques/upgrades.mdx (Basic / Delayed / Hot upgrade), security.mdx §Contract code updates, §Executing third-party code; corresponds to W3-09

### TON-34 Jetton implementation defects · default P0
- **What to look for**: a custom jetton wallet's `internal_transfer` (op `0x178d4519`) does not verify that the sender is the master or "the wallet address computed from StateInit under the same master" → arbitrary minting; `burn_notification` not source-verified at the master → supply tampering; mint without admin check; `transfer` does not check `forward_ton_amount < attached value` and sufficient balance; wallet failure does not bounce to roll back the sender's balance; non-unique `query_id` confusing off-chain reconciliation.
- **How to confirm**: send `internal_transfer` directly from an attacker contract to some wallet; send `burn_notification` directly to the master.
- **False positives**: the official reference implementation (jetton standard / jetton 2.0) used without modifying core logic.
- **Fix**: in the wallet `assert (in.senderAddress == storage.minter || in.senderAddress == calcWalletAddress(msg.from, storage.minter, walletCode))`; verify the burn source the same way at the master.
- **Source**: ton-org/docs@a474c2a5 contracts/standard/tokens/jettons/how-it-works.mdx, transfer.mdx; TEP-74

### TON-35 NFT / SBT implementation defects · default P1
- **What to look for**: the item's `transfer` does not verify `sender == owner`; item initialization does not verify `sender == collection` (anyone can initialize/squat an item); SBTs are still transferable; collection mint without authentication or with repeatable indexes; the `ownership_assigned` notification trusted by the recipient (same as TON-02: verify the item address belongs to that collection).
- **How to confirm**: transfer an item as non-owner; send an initialization message directly to an uninitialized item address.
- **False positives**: official reference implementation.
- **Fix**: verify owner/collection in the item; contracts receiving `ownership_assigned` verify the address by computing it off-chain with the collection's `get_nft_address_by_index` or on-chain from the item code.
- **Source**: ton-org/docs@a474c2a5 contracts/standard/tokens/nft/how-it-works.mdx, sbt.mdx (index); TEP-62, TEP-85

### TON-36 Tact-specific pitfalls · default P1
- **What to look for**: using `Ownable` but forgetting `self.requireOwner()` in some receiver; `OwnableTransferable` transfers ownership in one step; function arguments are passed by value, so modifying a parameter does not affect the caller (Misti detector: `argCopyMutation`); directly modifying trait-inherited state bypasses trait invariants (Misti: `inheritedStateMutation`); modifying state in a getter (Misti: `stateMutationInGetter`; changes in get methods are not persisted); suspicious mode combinations in `send(SendParameters{ mode: ... })` (Misti: `suspiciousMessageMode`); inverted conditions in `require(cond, "msg")`.
- **How to confirm**: run Misti (all detectors: `-A`) and judge each hit.
- **False positives**: only gas / code-style detectors (e.g. `preferredStdlibApi`, `suboptimalSend`, `preferSenderFunction`, `optimalMathFunction`, `transitiveImport`) may be ignored as a whole detector group. Security detectors such as `argCopyMutation`, `inheritedStateMutation`, `stateMutationInGetter`, `suspiciousMessageMode`, `unprotectedCall` must be judged hit by hit, and confirmed hits are reported at least as P3; do not dismiss a whole group because most hits of the same detector are noise.
- **Fix**: first line of every state-changing receiver is `self.requireOwner()` or a role check; when a parameter needs modifying, return the new value or use a `self` field.
- **Source**: misti@2d6a5613 argCopyMutation.ts, inheritedStateMutation.ts, stateMutationInGetter.ts, suspiciousMessageMode.ts, unprotectedCall.ts; bench ton-1 PAY-3 (suspiciousMessageMode hits were dismissed as a whole group)

### TON-37 FunC-specific pitfalls · default P0
- **What to look for**: validation-only functions (only `throw_unless`) not marked `impure` whose return value is unused — the compiler may **delete the whole call**, skipping the validation; `throw_unless(err, cond)` and `throw_if` swapped; mixing modifying methods `~` and non-modifying `.` so the slice does not advance or modifications are lost; forgetting `save_data()`/`set_data` after modifying global storage variables; `recv_internal` not handling the empty body and bounced flag first.
- **How to confirm**: check that every validation function is `impure` and wrapped in `throw_unless`; compare the call paths of `load_data`/`save_data`.
- **False positives**: the validation function's return value is used (so it will not be deleted).
- **Fix**:
  ```func
  () check_owner(slice sender) impure inline { throw_unless(401, equal_slices_bits(sender, owner)); }
  ```
- **Source**: ton-org/docs@a474c2a5 languages/func/functions.mdx §impure specifier, known-issues.mdx

### TON-38 Wrappers / frontend and off-chain integration · default P2
- **What to look for**: hard-coded `value`/`mode`/`bounce` in `wrappers/*.ts` masking missing checks in the contract (the contract must validate itself; the wrapper is just a client); amounts as JS `number` instead of `bigint`/`toNano`; addresses not distinguishing bounceable/non-bounceable and the testnet flag; `query_id` fixed at 0 so off-chain correlation is impossible; off-chain crediting by `transfer_notification` without verifying its source wallet.
- **How to confirm**: review the default parameters of the wrapper's `sendXxx`; review off-chain crediting logic.
- **False positives**: test-only wrappers.
- **Fix**: amounts uniformly `bigint`; random/incrementing `query_id`; off-chain crediting keyed on the jetton wallet address and waiting for transaction confirmation.
- **Source**: ton-org/docs@a474c2a5 contracts/standard/tokens/jettons/how-it-works.mdx (query_id); contracts/techniques/security.mdx §TON address representation issues

### TON-39 Executing third-party code and library cells · default P1
- **What to look for**: the contract accepts and executes user-supplied code cells (`set_code`, `run_vm`, dynamic continuations), or uses user-supplied code when deploying child contracts; relies on library cells that others can update.
- **How to confirm**: trace the source of every code cell.
- **False positives**: code comes from the contract's own storage and can only be changed by an authenticated upgrade.
- **Fix**: execute only fixed code from storage or check a code hash allowlist (`cell_hash(code) == EXPECTED_HASH`).
- **Source**: ton-org/docs@a474c2a5 contracts/techniques/security.mdx §Executing third-party code

## PoC guide

See [refs/poc-guide.md](refs/poc-guide.md) for full templates. Key points:

1. Blueprint + `@ton/sandbox`: `Blockchain.create()` → `blockchain.treasury('attacker')` → `blockchain.openContract(...)`; run with `npx blueprint test`.
2. Assert the whole trace: `expect(res.transactions).toHaveTransaction({ from, to, op, success, exitCode, aborted })`; `printTransactionFees(res.transactions)` shows per-hop fees (TON-17).
3. Forged messages: send arbitrary ops directly from the attacker treasury to the target (TON-01/02/34), bypassing the normal jetton wallet.
4. Partial execution/races: control the attached value so hop N fails; use step-by-step processing (e.g. `sendMessageIter`) to interleave two message chains (TON-23/24).
5. External messages: `blockchain.sendMessage(external({ to, body }))` replays the same message twice (TON-05).
6. Assert the **impact**: contract and attacker balances (`getBalance()`), jetton balances, storage fields — not just `success`. P0/P1 reports attach the test name and `npx blueprint test <name>` output.

## Audit perspectives

Run the tools first: for Tact projects `misti --output-format json ...` (FunC/Tolk have no equivalent static analyzer; see README) + `npx blueprint test`; map detector names to items in this pack, then judge manually.

**Messages and senders** (TON-01~12, 40)
- For each contract, build an op table: op → allowed sender (owner / specific contract / computed child address / anyone) → bounceable or not → bounce handling.
- Do all "notification" messages (`transfer_notification`, `ownership_assigned`, `take_wallet_address`, custom callbacks) verify their source?
- External message entry points: validation before accept, seqno/valid_until/contract ID, signature coverage; are signed vouchers bound to the claim address (TON-07)?
- Every `sender == this contract / parent` branch: can the contract's own generic execution capability (arbitrary send_message actions) reach it (TON-40)? Developer comments like "only trusts itself / no security issue" are hypotheses to falsify, not reasons to dismiss.

**Funds and gas** (TON-13~22, 41~42)
- List of messages each handler sends: mode, value, bounce, destination; verify `final_value` using the algorithm in modes.mdx.
- Minimum attached value at the entry point vs measured fees of the whole trace; where excess goes; `raw_reserve` and storage fee reserve; whether `myBalance()` includes the inbound value (TON-41).
- Can the balance of each child / escrow contract be recovered in every terminal state (success, expired, voided, bounced) (TON-42)?
- Can users make the contract pay for them (forward_ton_amount, huge payloads, sending in loops)?

**State and concurrency** (TON-23~32)
- Draw the full trace of each business flow, mark the "state committed" point of each hop, and ask for each hop what failure and concurrent insertion would cause.
- Amount types (coins/uint vs int), division and rounding, cell reads and writes consistent in pairs, randomness source.

**Upgrades and standard implementations** (TON-33~39)
- Upgrade entry authentication, delay, data migration, code source; admin wallet type (multisig?).
- Jetton/NFT: diff against TEP-74/62/89 reference implementations, and check the sender verification and bounce rollback of each modified handler.
- Tact/FunC language pitfalls (TON-36/37); wrappers and off-chain crediting (TON-38).

## Further reading

- TON security best practices: https://docs.ton.org/contracts/techniques/security
- Send modes: https://docs.ton.org/foundations/messages/modes
- On-chain Jetton processing: https://docs.ton.org/contracts/techniques/on-chain-jetton-processing
- Gas estimation: https://docs.ton.org/contracts/techniques/gas
- Contract upgrades: https://docs.ton.org/contracts/techniques/upgrades
- TEPs (74 Jetton, 62 NFT, 85 SBT, 89 Wallet discovery): https://github.com/ton-blockchain/TEPs
- Misti docs and detector list: https://nowarp.io/tools/misti/docs
- Tact security best practices: https://docs.tact-lang.org/book/security-best-practices/
- SlowMist TON security best practices (link only): https://github.com/slowmist/Toncoin-Smart-Contract-Security-Best-Practices
- ton-community/ton-docs (GPL-3.0, archived, link only): https://github.com/ton-community/ton-docs
- TonBit blog: https://www.tonbit.xyz/ ; Zellic blog: https://www.zellic.io/blog ; OtterSec blog: https://osec.io/blog
