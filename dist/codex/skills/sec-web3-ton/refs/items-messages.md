# sec-web3-ton items: messages and senders

Part of [sec-web3-ton](../SKILL.md). Its "Read first" section, attacker model and platform guarantees apply to every item here.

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
- **Source**: nowarp/misti@2d6a5613 src/detectors/builtin/unprotectedCall.ts; reference: TON docs security page https://docs.ton.org/contracts/techniques/security (CC-BY-SA-4.0, link only); corresponds to W3-01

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
- **Source**: TEP-74 (`transfer_notification#7362d09c` is sent by the recipient's jetton wallet) https://github.com/ton-blockchain/TEPs/blob/master/text/0074-jettons-standard.md ; TEP-89 https://github.com/ton-blockchain/TEPs/blob/master/text/0089-jetton-wallet-discovery.md ; reference: TON docs on-chain jetton processing https://docs.ton.org/contracts/techniques/on-chain-jetton-processing (CC-BY-SA-4.0, link only); corresponds to W3-45

### TON-03 Unreliable source of the trusted jetton wallet address · default P1
- **What to look for**: the contract's "own jetton wallet address" is set by any caller, read from a user message, or compared directly against the jetton master address; multi-jetton contracts do not bind master and wallet one-to-one (token A's wallet impersonating token B).
- **Also check**: **Jetton 2.0** (recommended for new projects since 2025-08) deploys each wallet into its owner's shard using `fixed_prefix_length` (TVM v10): the first up-to-8 address bits are taken from the owner's address, not from `hash(StateInit)`. On-chain derivation that hashes StateInit naively (or an off-chain `calcWalletAddress`) then never matches the real wallet (legitimate deposits rejected or credited to nobody), and a comparison that ignores the prefix bits but not the rest is correct only if it uses the same `closeTo`/prefix as the master (Tolk `AutoDeployAddress { toShard: { closeTo, fixedPrefixLength } }`). Systems that accept a wallet by "it answers like a jetton wallet" must also pin the wallet **code hash** and the canonical address derived from the official master: the TAC TON↔TAC bridge (2026-05, ~$2.85M) accepted notifications from a counterfeit wallet in its off-chain sequencer (see TON-38).
- **How to confirm**: trace where the stored wallet address comes from. Acceptable origins: an owner-only setter, a TEP-89 `take_wallet_address` reply whose sender is checked against the master, or an on-chain derivation from the master's wallet code. Any other origin (any caller, a field in a user message) is the bug. For Jetton 2.0 masters, deploy a wallet for an owner in a non-zero shard in the sandbox and check that the contract's derived address equals the real one.
- **False positives**: a trusted deployer computes the wallet address off-chain and the owner sets it once, right after deployment.
- **Fix**: at initialization send `provide_wallet_address` (op `0x2c76b973`) to the master, accept only `take_wallet_address` (op `0xd1735400`) with `sender == jettonMaster`, and make it immutable once written. When deriving on-chain, reproduce the master's exact StateInit including the shard prefix.
- **Source**: TEP-89 (`provide_wallet_address#2c76b973`, `take_wallet_address#d1735400`) https://github.com/ton-blockchain/TEPs/blob/master/text/0089-jetton-wallet-discovery.md ; ton-blockchain/jetton-contract@f2fb1fbb (branch `jetton-2.0`) contracts/jetton-utils.fc (`SHARD_DEPTH` 8, StateInit with `fixed_prefix_length`, address = owner prefix + hash tail); ton-blockchain/ton doc/GlobalVersions.md v10 §Anycast addresses and address rewrite (`fixed_prefix_length`); ton-blockchain/ton@857b8a5 crypto/smartcont/tolk-stdlib/common.tolk (`AutoDeployAddress`, `toShard`); TAC post-mortem https://tac.build/blog/post-mortem-report-tac-bridge ; reference (Jetton 2.0 release and recommendation): TON docs jetton comparison https://docs.ton.org/contracts/standard/tokens/jettons/comparison and on-chain jetton processing https://docs.ton.org/contracts/techniques/on-chain-jetton-processing (CC-BY-SA-4.0, link only)

### TON-04 Address workchain or format not verified · default P2
- **What to look for**: accepting user-supplied destination addresses without checking the workchain (basechain = 0), allowing masterchain (-1, expensive) or invalid workchain addresses that make fund transfers fail/get stuck; `addr_none` treated as a valid address (Misti detector: `zeroAddress`).
- **Also check**: platform changes narrow this item. Since TVM v10 (mainnet 2025-05-07) anycast addresses cannot appear in a message `dest` and `LDMSGADDR`/`REWRITESTDADDR` no longer accept anycast or `addr_var`; since Tolk 1.2 the `address` type is internal-only (`addr_std`), and TVM v12 added `LDSTDADDR`, which throws on anything else. So for Tolk code typed as `address`, do not report "external/var address accepted"; still check the **workchain** (`address` does not restrict it) and look at `any_address` / `any_address?` fields (external and none allowed), FunC `load_msg_addr` (still returns `addr_none` and `addr_extern`), and Tact `Address` parsing.
- **How to confirm**: pass `-1:...` or `addr_none` as the payee address.
- **False positives**: the protocol explicitly supports masterchain; Tolk `address` fields rejected "for being external" (impossible since 1.2).
- **Fix**: Tolk `assert (addr.getWorkchain() == BASECHAIN)`; FunC: take the workchain from `parse_std_addr` and require 0 (the reference jetton wallet's `force_chain` helper).
- **Source**: misti@2d6a5613 zeroAddress.ts; ton-blockchain/ton doc/GlobalVersions.md v10 §Anycast addresses, v12 §New TVM instructions; ton-blockchain/ton@857b8a5 crypto/smartcont/tolk-stdlib/common.tolk (`address` = `addr_std` only, `any_address`, `address.getWorkchain`, `BASECHAIN`); ton-blockchain/token-contract@1182ad9 ft/params.fc (`force_chain`); reference (Tolk version that made `address` internal-only): TON docs Tolk changelog https://docs.ton.org/tolk/changelog (CC-BY-SA-4.0, link only)

### TON-05 External messages lack replay protection · default P0
- **What to look for**: `recv_external` / `onExternalMessage` verifies the signature and executes, but the signed data does not include `seqno` (or it is not incremented), `valid_until`, or a contract/subwallet ID — anyone can rebroadcast the same external message; the signature covers only some parameters (see TON-07).
- **Also check**: off-chain services that dedupe or track external messages by the plain message hash: the external-in hash is malleable (relaying nodes can repack the message); use the TEP-467 normalized hash, and remember it is not globally unique either (identical messages can start several traces on contracts without seqno). Key-related checks are in TON-57 (zero/identity public key).
- **How to confirm**: send the same external message twice and see whether it executes twice.
- **False positives**: standard wallet contracts.
- **Fix**: the signed payload must carry a wallet or contract id, the expected seqno, an expiry and every business parameter; check all of them before accepting, then store `seqno + 1` and call `commit()` (Tolk `commitContractDataAndActions()`) so an exception later in the handler cannot undo the increment.
- **Source**: ton-blockchain/ton@857b8a5 crypto/smartcont/wallet3-code.fc (subwallet id, `valid_until` and seqno checked before `accept_message`, seqno stored + 1), crypto/smartcont/stdlib.fc (`commit`); ton-blockchain/wallet-contract-v5@ff2a9cd contracts/wallet_v5.fc; TEP-467 https://github.com/ton-blockchain/TEPs/blob/master/text/0467-normalized-message-hash.md ; reference: TON docs external messages https://docs.ton.org/foundations/messages/external-in (CC-BY-SA-4.0, link only); corresponds to W3-28~31

### TON-06 `accept_message` before validation · default P1
- **What to look for**: the external message handler calls `accept_message()` / `acceptExternalMessage()` (or `set_gas_limit`) before verifying the signature/seqno. After accepting, the contract balance pays all gas, and an attacker can send unlimited invalid external messages to drain the balance.
- **How to confirm**: send an external message with a wrong signature and see whether the contract balance decreases.
- **False positives**: validation before accept is complete (signature, seqno, expiry, subwallet ID).
- **Fix**: put all validation before accept (done within the free `gas_credit`).
- **Source**: ton-blockchain/ton@857b8a5 crypto/smartcont/stdlib.fc (`accept_message` = `ACCEPT`; `set_gas_limit` with a limit ≥ 2^63−1 is equivalent), crypto/smartcont/wallet3-code.fc (every check runs before `accept_message`); reference: TON docs external messages https://docs.ton.org/foundations/messages/external-in (CC-BY-SA-4.0, link only)

### TON-07 Signature not bound to recipient and key parameters · default P0
- **What to look for**: internal or external messages carrying signed authorization (e.g. claim vouchers, off-chain signed withdrawals) where the signature covers only `data` and the payee is `sender()` or another unsigned field — anyone who sees the message before it is included can lift the signature, put their own address in the unsigned payee field and get their copy processed first. Claim / payment vouchers (tickets, off-chain signed payout / claim) that sign an `address` but never compare it with `sender()`, or whose signed data lacks the contract address, network (`global_id` / workchain) and a one-time nonce and do not record used vouchers — anyone who obtains a public ticket (or the same person with a new wallet, or against a newly deployed contract) can claim repeatedly: rate **P0**.
- **Also check**: unset, zero or identity verifying keys: TON-57. Signed vouchers relayed through internal messages need their own opcode, distinct from the external one (TON-52).
- **How to confirm**: copy the victim's signature and submit it with your own address; for tickets: submit the same ticket from a brand-new wallet (especially when a counter / beacon derived from sender starts at 0), then submit it to another deployment.
- **False positives**: the signature covers `to`, amount, seqno, and contract ID.
- **Fix**: the signed data structure includes `to`, `amount`, `seqno`, `validUntil`, contract address/ID; at claim `require(ticket.address == sender())` and record used payout_ids / signature hashes.
- **Source**: corresponds to W3-30; reference: TON docs security page https://docs.ton.org/contracts/techniques/security (CC-BY-SA-4.0, link only); bench ton-1 SEC-001 (a real Critical missed by the reference report); ton-blockchain/ton doc/GlobalVersions.md v14 §TVM changes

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
- **Source**: ton-blockchain/token-contract@1182ad9 ft/jetton-wallet.fc `on_bounce` (restores the balance from a bounced `internal_transfer` / `burn_notification`); ton-blockchain/ton@857b8a5 crypto/smartcont/tolk-stdlib/common.tolk (`onBouncedMessage`, `InMessageBounced`, `skipBouncedPrefix`), crypto/block/transaction.cpp `prepare_bounce_phase`; TEP-74; reference: TON docs internal messages https://docs.ton.org/foundations/messages/internal (CC-BY-SA-4.0, link only)

### TON-09 Bounce message parsed incorrectly or treated as a normal message · default P1
- **What to look for**: FunC `recv_internal` does not check the bounced flag first, so a bounce message (body starting with `0xFFFFFFFF`) falls into a normal op branch; the legacy format returns only the **first 256 bits** of the original body, so rollback fields (amount, address) after 256 bits or in a ref cannot be read; Tact `bounced<T>` keeps only the fields that fit in the remaining bits; mixing old and new bounce formats (`0xFFFFFFFF` vs `0xFFFFFFFE`).
- **Also check**: the **rich bounce format** (TVM v12, mainnet 2025-11-13). A message sent with `extra_flags & 1` bounces as `new_bounce_body#fffffffe original_body:^Cell original_info:^NewBounceOriginalInfo bounced_by_phase:uint8 exit_code:int32 ...`; the whole original body comes back only when `extra_flags & 3 == 3`, otherwise only the root cell without refs. In Tolk 1.2+ this is `BounceMode.RichBounce` / `RichBounceOnlyRootCell` vs `Only256BitsOfBody`. Bugs: a handler that parses every bounce as `0xFFFFFFFF + 256 bits` while some sends use a rich mode (or the reverse); `RichBounceOnlyRootCell` with rollback fields in a ref; `original_info.value` (value of the original message) used as the refund amount instead of the value actually returned; branching on `exit_code` from `bounced_by_phase = 0` (skip reasons are negative: -1 no state, -2 bad state, -3 no gas). Tact `bounced<T>` keeps only the first 224 usable bits after the 32-bit bounce prefix and op.
- **How to confirm**: compare against the outgoing message layout and confirm the rollback fields are within the first 256 bits (op 32 + query_id 64 + coins ≤124 bits usually fits); list every send with its bounce mode and check the handler accepts each format.
- **False positives**: RichBounce / new format used and fully parsed.
- **Fix**: put FunC `if (flags & 1) { on_bounce(in_msg_body); return (); }` first; place key fields at the front of the message, or use one rich mode for all bounceable sends and parse with a single union in `onBouncedMessage`.
- **Source**: ton-blockchain/ton doc/GlobalVersions.md v12 §Extra message flags and new bounce format; ton-blockchain/ton@857b8a5 crypto/block/transaction.cpp `prepare_bounce_phase` (`0xffffffff` tag + truncated body, or `new_bounce_body`), crypto/smartcont/tolk-stdlib/common.tolk (`BounceMode`, `RichBounceBody`)

### TON-10 Wrong bounce flag choice · default P2
- **What to look for**: sending TON as bounceable to an address that may not be deployed (a new user wallet) — funds bounce back and the user receives nothing; sending a message that needs rollback to a contract as non-bounceable — after failure the funds stay with the counterparty or are lost; the frontend mixing bounceable (`EQ…`) and non-bounceable (`UQ…`) address formats.
- **Also check**: the bounce choice now has two parts: the classic `bounce` bit and, since TVM v12, the rich-bounce flags in `extra_flags` (Tolk `BounceMode`). Choosing `Only256BitsOfBody` for a message whose rollback needs fields beyond 256 bits, or `NoBounce` for an inter-contract value transfer, is the same class of bug (TON-09).
- **How to confirm**: send to an uninitialized address and observe the result.
- **False positives**: the business accepts bounce-backs (the contract then records them as claimable).
- **Fix**: pay end users non-bounceable and confirm off-chain; inter-contract business messages bounceable + TON-08 rollback.
- **Source**: ton-blockchain/ton@857b8a5 crypto/block/transaction.cpp `prepare_bounce_phase`, crypto/smartcont/tolk-stdlib/common.tolk (`BounceMode`); TEP-2 (bounceable / non-bounceable user-friendly address flag) https://github.com/ton-blockchain/TEPs/blob/master/text/0002-address.md

### TON-11 op routing defects: unknown ops silently accepted, text receiver conflicts · default P2
- **What to look for**: unknown ops do not `throw` (attached TON is swallowed and user mistakes cannot be refunded); confusing an empty body with a "text comment that is only 32 zero bits"; in Tact, constant text receivers overlapping a generic `receive(msg: String)` making branches unreachable (Misti detector: `stringReceiversOverlap`); Tact implicitly generated opcodes inconsistent with other contracts' conventions (Misti: `implicitOpcode`).
- **Also check**: sub-op dispatch inside a notification that has already moved value (`burn_notification`, the `forward_payload` or `custom_payload` of `transfer_notification`) must be `if / elseif / else` ending in a refund (or a throw that the refund path catches, TON-59); an unmatched sub-op that falls through after the burn or credit silently keeps the user's value (Crouton Finance StableSwap, Quantstamp 2025-02, `handle_burn_notification` missing error case: https://certificate.quantstamp.com/full/crouton-finance-stable-swap/14a85512-535f-4145-bbe9-1069ef8ce9a9/index.html).
- **How to confirm**: send a random op, an empty body, and a text comment once each, and an unknown sub-op inside each value-carrying notification.
- **False positives**: the contract is designed to accept empty messages as donations.
- **Fix**: `else => { assert (in.body.isEmpty()) throw 0xFFFF }`; in Tact declare explicitly `message(0x12345678) Foo {}`.
- **Source**: misti@2d6a5613 stringReceiversOverlap.ts, implicitOpcode.ts; ton-blockchain/token-contract@1182ad9 ft/jetton-wallet.fc (`throw(0xffff)` on unknown ops); ton-blockchain/ton@857b8a5 crypto/smartcont/tolk-stdlib/common.tolk (`UnpackOptions.throwIfOpcodeDoesNotMatch`); reference: TON docs Tolk message handling https://docs.ton.org/tolk/features/message-handling (CC-BY-SA-4.0, link only)

### TON-12 Using an async response as synchronous data · default P1
- **What to look for**: after "querying" another contract for a balance/price, the contract uses the response directly on arrival without verifying the response's `sender` and `query_id` and without considering state changes before the response arrives; or assumes it can read others' get methods.
- **How to confirm**: forge a response message (anyone can send the same op); insert a state-changing message between request and response.
- **False positives**: response source verified + required state locked at request time.
- **Fix**: the response handler verifies `sender == queried contract` and a matching `query_id` (stored in a pending map), and re-validates against the state snapshotted at request time.
- **Source**: reference: TON docs security page https://docs.ton.org/contracts/techniques/security (CC-BY-SA-4.0, link only); related TON-50

### TON-40 Generic executor reaches its own / child contracts' privileged entry points under its own identity · default P1
- **What to look for**: multisigs, DAOs, wallets and other contracts that can execute "arbitrary send_message actions", whose own address is also the privileged sender for some entry points: a child contract's (order / proposal) `init` / approve only checks `sender == parent`; the parent has a self-call entry point with `sender == myAddress()` (execute_internal and the like); a batch that changes parameters, acts as the executor itself, then restores them is TON-46.
- **How to confirm**: list every branch with `sender == this contract / parent / computed child address` and ask for each "can an already-approved order construct this message with send_message?". Write a malicious order in the sandbox: action1 = send `init` to another order (with arbitrary `signer_index`). Claims in code comments like "only trusts itself" or "no security issue" are hypotheses to falsify, not reasons to dismiss.
- **False positives**: the executor rejects destinations that are itself or a computable child address before sending (or allows only allowlisted ops); a child's "repeated init" branch does not count as approval, or requires the original signer's own signature. Self-administration that signers approved as that exact action (an order whose only purpose is the parameter change) is not a bypass; report only when another order's quorum can be skipped.
- **Fix**: in execute, reject `dest == myAddress()` and child addresses; repeated init does not count as a vote; a parameter-change action may only be the last in an order, or execution of the batch stops after the change.
  ```tolk
  assert (action.dest != contract.getAddress() && !isChildOrder(action.dest)) throw ERR_FORBIDDEN_DEST;
  ```
- **Source**: bench ton-2 TOB-TON-MSIG-6, TOB-TON-MSIG-7 (Trail of Bits 2024-03 multisig v2 audit)

### TON-43 Bounce handler rolls back with relative arithmetic (`nonce -= 1`, `counter -= 1`) · default P1
- **What to look for**: there is a `bounced(msg: ...)` / `onBouncedMessage` / FunC `flags & 1` branch, but rollback is written as relative arithmetic (`self.nonce -= 1`, `counter -= 1`, `balance += fixed value`) instead of restoring the exact values carried in the bounce body (nonce, amount, order ID). With several messages in flight at once, the rollback lands in the wrong place: an already-used nonce / voucher becomes usable again (replayable claims), or someone else's count is changed. The preconditions for triggering a bounce (downstream rejection, `Stop`, the counterparty contract's insufficient balance) can usually be created by an ordinary user — e.g. draining the counterparty's balance through normal withdrawals, or racing other withdrawals — and are not privileged preconditions.
- **Also check**: with rich bounces (TVM v12 / Tolk `BounceMode.RichBounce`) the whole original body is returned, so "the field did not fit in the bounce" is no longer a reason for relative rollback; restore from `originalBody`.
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
- **Source**: bench ton-1 PAY-2 (`nonce -= 1` in Payouts.tact `bounced(PayoutOk)`; it was downgraded two levels from TON-08's P0 to P2, hence a separate item); ton-blockchain/ton@857b8a5 crypto/block/transaction.cpp `prepare_bounce_phase`, crypto/smartcont/tolk-stdlib/common.tolk (`BounceMode`)

### TON-46 One order's actions run in sequence: an early action changes the authority that later actions rely on · default P1
- **What to look for**: multisigs, DAOs and governors that execute an approved order as a list of actions (`send_message`, `update_multisig_params`, `set_admin`, upgrade) **in order inside one transaction**, where action *k* changes who is a signer/proposer, the threshold, or the executor's own allowlist, and action *k+1* uses the new state. The canonical pattern: action 1 adds the multisig itself as a proposer (or signer); action 2 sends `new_order` (or `approve`) from the multisig to itself, so a second order is created or approved under the multisig's own identity; action 3 restores the original parameters. Signers reviewed one order, but the batch also creates or passes another order that never reached its own quorum. Also look for "temporary" parameter changes in the middle of any batch (threshold lowered, timelock zeroed, pause lifted) followed by privileged actions.
- **How to confirm**: read the execute loop and mark every action type that writes authorization state; for each, ask what the *following* actions can do with the new state, including messages addressed to the executor itself or to its child contracts (TON-40). In the sandbox, build one order `[update_params(add self as proposer), send_message(self, new_order{...}), update_params(restore)]` and check whether the inner order exists afterwards or executes without the configured number of signer approvals. Do not dismiss it because "signers approved the outer order": they approved the visible parameter change, not the hidden inner order.
- **False positives**: parameter-change actions are only allowed as the last action of an order (or the loop stops after one); the executor rejects messages to itself and to computable child addresses; the multisig cannot be its own proposer/signer by construction (address checked on update).
- **Severity**: default P1 (quorum bypass that needs one approved order); P0 when any single proposer can get such an order approved without the other signers seeing the inner actions (e.g. auto-approve by proposer with threshold 1 at that moment).
- **Fix**: validate the parameter set on update (`!signers.contains(myAddress)`, `!proposers.contains(myAddress)`, threshold in range), and stop executing the action list after any authority change.
  ```func
  throw_if(error::self_in_params, is_member(new_signers, my_address()) | is_member(new_proposers, my_address()));
  ```
- **Source**: bench ton-2 TOB-TON-MSIG-7 (Trail of Bits 2024-03 review of ton-blockchain/multisig-contract-v2, https://github.com/trailofbits/publications/blob/master/reviews/2024-03-tonfoundation-multisignaturewallet-securityreview.pdf); companion to TON-40

### TON-50 Response handlers are not idempotent: `query_id` used as authorization, no pending-operation record · default P1
- **What to look for**: request/response flows (withdraw → `withdraw_ok`, stake → `stake_confirmed`, swap → `swap_result`, oracle request → answer) where the response handler credits, releases or refunds based only on `op` and `query_id`, or on `query_id` plus an amount from the body. Specific shapes: no "pending" record written at request time; the record is not deleted or marked done when the response is processed (a second, duplicated or late response credits again); a response that arrives after a cancel/timeout refund is credited as well; `query_id` chosen by the user, reused across in-flight operations, or global across users so one user's response settles another's; parallel operations writing a single `pendingAmount` with `=` instead of a keyed map; no timeout or cancel path, so a lost response locks funds forever.
- **Also check**: pending children that collect several legs (two-asset deposits, PT + YT redemption) and are addressed by the recipient instead of the initiator: TON-60.
- **How to confirm**: list every response op and write the state machine (states: none, pending, done, cancelled) with who may move it; then in the sandbox deliver the same response twice, deliver it after a cancel, and run two concurrent requests with the same `query_id` from two users. Check the sender check too (TON-12); this item is about what happens when the sender is legitimate but the message is a duplicate or arrives late.
- **False positives**: the counterparty is a fixed contract that provably sends exactly one response per request and the handler deletes the pending entry atomically; `query_id` is only used for off-chain correlation and the handler does not move value.
- **Fix**: key pending operations by `(user, query_id)` or by an internal counter; store expected sender, amount and deadline; on response `assert(pending.exists)` → apply → delete; add a timeout path that only the owner of the operation can trigger and that marks the record cancelled so a later response is rejected.
- **Source**: PositiveSecurity/ton-audit-guide@55827b9 README (query_id is a correlation key, not authorization; idempotency) https://github.com/PositiveSecurity/ton-audit-guide (link only); Storm Trade Quantstamp 2024 (reward race) https://certificate.quantstamp.com/full/storm-trade/21e4074a-b2cb-409d-b5df-48f683d0e8f3/index.html; related TON-12, TON-24

### TON-57 Default, zero or "renounced" credentials still grant or block authority · default P1 (P0 when an unset or default credential makes the check pass for anyone; P2 when the only effect is a permanently disabled path)
- **What to look for**: public keys stored as `0` or left at the deploy-time default and still accepted by a signature path; admin/owner fields of type `address?` / `addr_none` where `null` is meant as "disabled" but some branch treats it as "no check" (`if (admin != null) { assert(sender == admin) }` skips the check entirely when null); `renounceOwnership` that clears the admin while another privileged path (upgrade, fee withdraw) checks a different field that is still set; "zero address" sentinels compared with a sender built from user input; deploy scripts that leave a test key or the deployer's hot wallet as permanent admin.
- **Also check**: since TVM v14 (mainnet 2026-06-05) `CHKSIGNS`/`CHKSIGNU` return false for the zero key and for the canonical Ed25519 identity key, so a zero key no longer verifies forged signatures on current mainnet; the finding is then either a bricked signature path (P2) or, in code that branches on the key being unset (`if (pubkey == 0) { skip check }`), a missing check (P0). Contracts that run on other TON-compatible chains or older global versions keep the original risk.
- **How to confirm**: list every authority field (key, admin, owner, operator, oracle), its initial value in StateInit / deploy script, and every branch that reads it; test each privileged op with the field at its default and after renounce.
- **False positives**: null admin is an intentional, documented "immutable" state and every privileged branch rejects when it is null.
- **Fix**: require non-zero keys and non-null admins at deploy (`assert(pubkey != 0)`), write "disabled" as an explicit flag, and make every privileged branch fail closed when the authority field is unset.
- **Source**: ton-blockchain/ton doc/GlobalVersions.md v14 §TVM changes; PositiveSecurity/ton-audit-guide@55827b9 (null/zero/default identity) https://github.com/PositiveSecurity/ton-audit-guide (link only); corresponds to W3-01

### TON-60 Multi-leg pending contract keyed by a field the attacker can choose · default P1 (P0 when the attacker's leg can redirect the completed operation's output or take the victim's first leg)
- **What to look for**: child contracts that collect several legs before acting (two-asset LP deposit, PT + YT redemption, two-sided order or escrow) whose address (StateInit data) is derived from the **recipient**, a pool or order id, or another payload field, instead of from the initiator of the first leg. Anyone who names the same recipient lands in the same child and can add a dust leg that completes the operation with the victim's half (wrong ratio, too few LP, refund loop), supply the slippage or `min_out` parameter of the completing leg, or keep the child in a state the victim cannot finish. Also: leg handlers that accept a leg without comparing its original sender with a stored requester; `recipient` and `owner` treated as the same field.
- **How to confirm**: read the StateInit builder for each pending child and list its data fields; if no field is the sender of the first leg (the `from` in `transfer_notification`), send the first leg as the victim and a 1-unit second leg as the attacker with the victim as recipient and `min_out = 1`; check the victim's output and whether the parameters used came from the attacker's leg.
- **False positives**: the child is keyed by `(initiator, …)` and every leg handler asserts `leg.from == stored_initiator`; completion takes slippage parameters only from the initiator's legs.
- **Fix**: include the initiator in the child's StateInit; store the requester and check every leg against it; take completion parameters (slippage, recipient) from the first leg and ignore them in later legs; give the initiator a cancel and refund path (TON-42).
- **Source**: FIVA yield tokenization (Trail of Bits, 2025-05) TOB-FIVA-3 (RedeemDeposit keyed by minter and recipient) and TOB-FIVA-9 (LP Deposit keyed by pool and recipient, attacker supplies `min_lp_out`): https://github.com/trailofbits/publications/blob/master/reviews/2025-05-FIVA-yieldtokenizationprotocol-securityreview.pdf ; related TON-50, proto-dex-jetton-vaults "LP account and two-leg deposits"
