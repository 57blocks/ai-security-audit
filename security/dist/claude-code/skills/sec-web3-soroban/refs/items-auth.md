# sec-web3-soroban items: authorization and the auth tree

Part of [sec-web3-soroban](../SKILL.md). Its "Read first" section, attacker model and platform guarantees apply to every item here.

### SOR-01 Privileged or debiting function missing `require_auth` · default P0
- **What to look for**: any `pub fn` that reduces a balance, moves funds out, changes config, mints, sets roles, pauses, or upgrades without a corresponding `require_auth()` / `require_auth_for_args()`; writing state keyed by a user `Address` without authenticating that address (Scout detector: `set-contract-storage`, `unprotected-mapping-operation`).
- **Also check**: walk every setter of a config family one by one, because the late additions are the ones missed (bench soroban-1 Reflector v3 C4 H-01, fix reflector-contract@342f776 `set_invocation_costs_config`); wallet self-admin functions such as `update_signer` need `env.current_contract_address().require_auth()` (passkey-kit@dcc6e3d); grep for commented-out auth (`// .*require_auth`), left in to dodge "frame is already authorized" (soroswap/core@590e746); `require_auth(A)` followed by writes keyed by a different address B (XOXNO Scout `auth-address-mismatch`). Do not "fix" by adding a second `require_auth` for the same address in the same frame: each call needs its own node in the signed tree, so the entry point breaks (see SOR-53).
- **How to confirm**: for each entry function, list every `Address` argument and ask "whose things does this call spend/reduce/reconfigure?" - that address must be authenticated. Call it directly without mocking any authorization; if it succeeds, the issue is confirmed (see the PoC guide).
- **False positives**: pure reads, only **increasing** some address's balance (e.g. anyone may deposit on someone else's behalf), one-time setup performed by `__constructor`.
- **Fix**:
  ```rust
  pub fn withdraw(env: Env, user: Address, amount: i128) -> Result<(), Error> {
      user.require_auth();
      // ...
  }
  ```
- **Source**: stellar/stellar-dev-skill@313832e9 skills/smart-contracts/security.md §1; coinfabrik/scout-audit@f99a7982 docs/docs/detectors/soroban/8-set-contract-storage.md, 16-unprotected-mapping-operation.md

### SOR-02 Authenticating the wrong address (admin passed in by the caller) · default P0
- **What to look for**: `fn set_fee(env, admin: Address, ..) { admin.require_auth(); .. }` - `admin` comes from an argument rather than storage; or authenticating the wrong party such as `to` or `spender`. `x.require_auth()` only proves the caller controls `x`, not that `x` has the privilege (Scout detector: `unnecessary-admin-parameter`).
- **Also check**: a caller-passed `sender` compared with the stored admin (`if sender != admin { .. }`) but only `sender.require_auth()` or no auth at all; equality alone proves nothing without authenticating the stored address (bench soroban-4 Phoenix Veridise V-PHX-VUL-001). Hook or satellite contracts (stake rewards, emissions) must authenticate the calling sibling contract (`config.staking_contract.require_auth()`), not the admin or end user (phoenix-contracts@cf931f9).
- **How to confirm**: the attacker passes their own address as `admin`, signs, and the call succeeds.
- **False positives**: the argument address is then compared for equality with the stored admin / role (`ensure_role`).
- **Fix**:
  ```rust
  fn require_admin(env: &Env) {
      let admin: Address = env.storage().instance().get(&DataKey::Admin)
          .unwrap_or_else(|| panic_with_error!(env, Error::NotInitialized));
      admin.require_auth();
  }
  ```
- **Source**: stellar/stellar-dev-skill@313832e9 development.md Authorization; coinfabrik/scout-audit@f99a7982 26-unnecesary-admin-parameter.md; OpenZeppelin/stellar-contracts@ddc327eb packages/access (`enforce_admin_auth` / `ensure_role` + `caller.require_auth()`)

### SOR-03 Intermediate layer/router does not re-authenticate, so a pre-signed authorization is consumed by someone else (auth replay through middleware) · default P0
- **What to look for**: an entry function receives `user: Address` and internally calls `token.transfer(&user, ..)` or another contract's function that does `user.require_auth()`, but **this layer** has no `user.require_auth()`. The authorization tree the user signed includes the inner `transfer`, and anyone can call the outer function to consume it.
- **Also check**: (a) a permissionless wrapper (upgrader, governance executor, batch executor) that calls a target needing a third party's auth forces that auth into a separate top-level entry, which anyone can lift and consume on its own, e.g. upgrade without the paired migrate (bench soroban-8 Axelar OtterSec OS-AXT-ADV-00; Pyth Pro Stellar Zellic 3.2). (b) Implicit contract-invoker auth covers only the direct caller: `require_auth` on contract A passes without an entry only when A is the immediate invoker of the current frame; deeper calls need `authorize_as_current_contract`, and a contract's own invoker entries never authorize the contract itself (rs-soroban-env@0c99950e `auth.rs:1164-1222` `maybe_check_invoker_contract_auth`). Do not report a missing re-auth for a contract address that is the direct invoker.
- **How to confirm**: enumerate every path that "calls downstream on behalf of some address"; if tests only pass with `mock_all_auths_allowing_non_root_auth()`, it is highly suspicious (plain `mock_all_auths()` does not allow non-root authorization).
- **False positives**: the outer layer already calls `require_auth` on the same address (the authorization tree binds the inner call as a sub-invocation).
- **Fix**:
  ```rust
  pub fn settle(env: Env, user: Address, amount: i128) {
      user.require_auth(); // re-authenticate at every layer that uses user's authority
      token(&env).transfer(&user, &env.current_contract_address(), &amount);
  }
  ```
- **Source**: stellar/stellar-dev-skill@313832e9 security.md §2, development.md "Auth trees and cross-contract propagation"; https://developers.stellar.org/docs/learn/fundamentals/contract-development/authorization ("Contract Invoker")

### SOR-04 Incomplete arguments bound by `require_auth_for_args` · default P1
- **What to look for**: `require_auth_for_args` binds only some arguments (e.g. only `amount`, not `to` / `pool` / `min_out`), letting the attacker change unbound arguments while the user's signature stays valid.
- **Also check**: (a) the protocol omits the amount or recipient from its own args and relies on the token's `transfer` auth to bind it; that holds only for SAC/SEP-41 tokens that enforce `from` auth (RV Moonlight 1097). (b) The SDK asks for a deterministic, ledger-state-independent mapping from call args to auth args; args computed from live state (accrued interest, current price, balance) change between simulation and execution, so the call reverts or a front-runner moves state so that the signed values still match a worse outcome (rs-soroban-sdk@bd6cc60f `address.rs:234-239`; see SOR-53). (c) Calling `require_auth` / `require_auth_for_args` twice for the same address in one frame needs two nodes in the signed tree (docs "Duplicate Addresses").
- **How to confirm**: compare the set of arguments covered by the signature with the set of arguments that affect where funds go.
- **False positives**: the unbound arguments are genuinely irrelevant to security, or are constrained inside the contract (e.g. `actual <= signed_max`).
- **Fix**:
  ```rust
  user.require_auth_for_args((to.clone(), max_amount, deadline).into_val(&env));
  if amount > max_amount { panic_with_error!(&env, Error::ExceedsSigned); }
  ```
- **Source**: stellar/stellar-dev-skill@313832e9 development.md Authorization

### SOR-05 `from` in `transfer_from` can be chosen by any caller · default P0
- **What to look for**: the protocol contract pulls user funds with `token.transfer_from(&env.current_contract_address(), &from, ..)`, where `from` comes from an argument and is not authenticated - any user with an allowance to this contract can be robbed (Scout detector: `unrestricted-transfer-from`). The reverse mistake in a self-implemented token: `transfer_from` requires `from` to sign instead of `spender` (Scout: `delegated-spending-from-auth`, a functional issue).
- **Also check**: routers that make users `approve` the router and then `transfer_from(router, user, pair)`: any caller can name a victim with a live allowance, and a malicious path token can do the same mid-swap (soroswap/core@a54d572, @d16cad7: fixed with `to.require_auth()` plus a direct `transfer`).
- **How to confirm**: after user A approves the contract, attacker B calls `deposit(from = A)` to credit A's money to B or move it out.
- **False positives**: `from` is already `require_auth`'d, and the credited party is `from`.
- **Fix**:
  ```rust
  pub fn deposit(env: Env, from: Address, amount: i128) {
      from.require_auth();
      token(&env).transfer(&from, &env.current_contract_address(), &amount); // prefer exact authorization over allowance
      credit(&env, &from, amount);
  }
  ```
- **Source**: coinfabrik/scout-audit@f99a7982 18-unrestricted-transfer-from.md, 31-delegated-spending-from-auth.md; stellar/stellar-dev-skill@313832e9 security.md Token-consumer review

### SOR-09 Hand-written signature verification without domain separation and replay protection · default P0
- **What to look for**: the contract verifies off-chain signatures (relayer, permit, oracle push, airdrop claim) with `ed25519_verify` / `secp256k1_recover`, and the message lacks a nonce, contract address, network identifier (network passphrase hash), or expiry. The host only prevents replay for the `require_auth` flow; hand-written schemes are unprotected.
- **Also check**: separate the message *types* signed by one key (deposit vs withdraw, mint vs burn, price vs config) with a type tag, not only chain and contract; without it one message can be replayed as another or used to burn another flow's nonce (Veridise HOT Bridge V-HOTB-VUL-001; RedStone Veridise APP-004). Encodings built by concatenating variable-length `Bytes` with no length prefix are not injective (RV Moonlight 1085); hash `to_xdr()` of one `#[contracttype]` enum instead.
- **How to confirm**: whether the same signature can be submitted twice, or reused on testnet / another deployment.
- **False positives**: the signature covers a one-time ID, and the ID is persistently marked as used (and not in temporary storage, see SOR-24).
- **Fix**: message = `sha256(contract_address ‖ network_id ‖ fn ‖ args ‖ nonce ‖ expiry)`; persist `UsedNonce(signer, nonce)` after verification; if `require_auth` can be used, do not hand-write.
- **Source**: stellar/stellar-dev-skill@313832e9 security.md "What the platform rules out" (the host only protects the require_auth flow); sec-web3-common signature replay

### SOR-10 Overly broad `authorize_as_current_contract` scope · default P1
- **What to look for**: contract A pre-authorizes with `env.authorize_as_current_contract` so that B can call `token.transfer` on A's behalf, but the arguments (amount, recipient, target contract) come from user input or are broader than this operation needs; or the B called after pre-authorization is an address passed in by the user.
- **Also check**: (a) entry lifetime: the host keeps the entries for the next sub-contract call this contract makes and drops them when that call returns (rs-soroban-env@0c99950e `auth.rs:1142-1160`, `pop_frame` 1698-1722). Unused entries stay usable by any contract in that call's subtree, so a user-chosen B can spend an entry meant for a different contract further down; call `authorize_as_current_contract` right before the call that needs it and authorize nothing extra. (b) Entries with non-empty `sub_invocations` widen the scope (XOXNO Scout `unscoped-authorize-as-current-contract`). (c) The allowance alternative: near-infinite `approve` amounts or expirations granted to routers or adapters (XOXNO Scout `excessive-token-approval`; SOR-56). (d) Contract-as-signer flows such as upgrade plus migrate of managed contracts must name the exact fn and args (axelar-amplifier-stellar@53a2fee; blend-contracts@de6ce25).
- **How to confirm**: check whether `contract`, `fn_name`, and `args` of the `InvokerContractAuthEntry` are all determined by the contract itself and exact.
- **False positives**: pre-authorized arguments are computed entirely from contract state, and B is on an allowlist.
- **Fix**: pre-authorize only the exact `(from=self, to=known address, amount=computed value)`; the target contract comes from a stored allowlist.
- **Source**: stellar/stellar-dev-skill@313832e9 development.md "Auth trees and cross-contract propagation"

### SOR-49 Signed auth entry used as a bearer instrument: nested in an attacker's call, sandwiched in one transaction, not revocable · default P1 (P0 when the signed call moves funds with no bound on price, amount or recipient)
- **What to look for**: entry points users sign (`swap`, `deposit`, `borrow`, `liquidate`, `claim`, `vote`) whose outcome depends on mutable state (reserves, oracle price, share price, queue position) but whose authorized args carry no `min_out` / `max_in` / expected price / `deadline`; designs that assume "the user's call is the top-level call" or "the user chooses when it runs"; off-chain order books, relayers or intent services that hold signed entries. Why it works: an address-credential `SorobanAuthorizationEntry` is not bound to the transaction (source, fee, other entries). In enforcing mode, when no active tracker for the address exists, the signed root may match a `require_auth` at any depth of the call stack (`require_auth_enforcing` passes `allow_matching_root = !has_active_tracker`; only recording mode with `disable_non_root_auth` rejects non-root auth). So anyone holding the entry can run `Evil.run() { move price; pool.swap(<user's exact args>); move back; }` atomically, no ordering power needed. Address credentials have no cancel operation: the entry stays usable until `signature_expiration_ledger` (the host only rejects expirations past `max_live_until_ledger`), and the nonce is consumed only when used.
- **How to confirm**: register `Evil` that moves the price, calls `pool.swap(user, ..)`, and restores it; `env.mock_auths(&[MockAuth { address: &user, invoke: &MockAuthInvoke { contract: &pool, fn_name: "swap", args, sub_invokes } }])`; call `evil.run()` (not `pool.swap`). Success with a worse fill than the un-manipulated price confirms it.
- **False positives**: every state-dependent outcome is bounded by signed args (`min_out`, `max_in`, `deadline`), or the call is state-independent (plain transfer of a fixed amount to a fixed recipient).
- **Fix**: put slippage bounds and a deadline in the args covered by `require_auth`; clients sign with a short `signature_expiration_ledger`; for long-lived intents keep a contract-side per-user nonce or cancel flag the user can bump.
- **Source**: rs-soroban-env@0c99950e `soroban-env-host/src/auth.rs` `require_auth_enforcing` (1227-1302), `maybe_extend_invocation_match`, `verify_and_consume_nonce` ("signature expiration is too late"); https://developers.stellar.org/docs/learn/fundamentals/contract-development/authorization ("Matching Authorized Invocation Trees"); GHSA-3p8h-7v82-ffvq https://github.com/stellar/stellar-core/security/advisories/GHSA-3p8h-7v82-ffvq (memo not bound to auth, same root property)

### SOR-50 `require_auth` on a contract address runs that contract's `__check_auth` (an external call) between reading and using state · default P2 (P1 when state read before the auth is used after it for pricing or accounting)
- **What to look for**: `x.require_auth()` where `x` may be a C-address, placed after the function has read prices, balances, reserves or oracle data that it uses afterwards; code or comments that treat `require_auth` as a cheap, side-effect-free check. Why it works: for a contract address the host calls `x.__check_auth(payload, signatures, contexts)` synchronously. That is arbitrary code: it can call any contract not already on the stack (DEX pools, permissionless oracle updates, other pools of the same protocol), emit events and burn budget. Re-entry into contracts already on the stack is still blocked, so this is a read-then-external-call-then-use ordering bug, not classic reentrancy.
- **How to confirm**: register a custom account whose `__check_auth` swaps on a pool the target reads; use that account as `user` with a real entry via `env.set_auths` so that `__check_auth` actually runs; compare the result with a G-address user.
- **False positives**: all `require_auth` calls happen at function entry before any manipulable read; the address is fixed to a trusted G-account or a known contract.
- **Fix**: authenticate first, read state after; treat budget consumed in `__check_auth` as attacker-controlled (it only fails the user's own transaction).
- **Source**: rs-soroban-env@0c99950e `builtin_contracts/account_contract.rs:151-170` `check_account_contract_auth`; `host/frame.rs:1150-1180` (re-entry rule)

### SOR-51 Implicit auth of the direct caller satisfies a delegated signer, policy or self/mutual delegation without any key · default P0
- **What to look for**: smart accounts or protocols that authenticate a configured address with `addr.require_auth()` inside `__check_auth` or a policy, where `addr` can be the contract that requested the auth (the context's `contract`), the account itself, or a partner account that delegates back; delegate or policy addresses that a signer or user can register. Why it works: the host returns success for `require_auth` on the direct invoker of the current frame (`maybe_check_invoker_contract_auth`), and the frame that requested auth is the invoker of the `__check_auth` frame. If the requesting contract is registered as a delegated signer, its own call authorizes the account with no signature; self and mutual delegation cycles collapse the same way. Guards that compare the delegate with the context contracts miss cycles through CAP-71 `delegate_auth` and through a partner calling `require_auth` inside its own `__check_auth`.
- **How to confirm**: register contract `X` (e.g. a vault that calls `a.require_auth()` and then moves A's funds) as a delegated signer of account `A`; call `X.withdraw(A, ..)` with an auth entry for `A` via `env.set_auths` whose signature value names `X` as the signer and carries no key material. Success confirms it.
- **False positives**: delegates are restricted to G-addresses or to verifier contracts that never call into the account; the account rejects any delegate equal to itself or to any `Context::Contract.contract` in `auth_contexts`, and delegation depth is bounded.
- **Fix**: use the CAP-71 `env.custom_account().delegate_auth()` flow for registered delegates and reject delegates that equal the account, any context contract, or anything that delegates back; forbid registering protocol contracts as signers.
- **Source**: GHSA-jpg9-m7w4-c7wc https://github.com/OpenZeppelin/stellar-contracts/security/advisories/GHSA-jpg9-m7w4-c7wc (fixed in stellar-accounts 0.7.3 / 0.8.0; OpenZeppelin/stellar-contracts@18f1b9e, @d09765f); rs-soroban-env@0c99950e `auth.rs:1164-1222`

### SOR-52 Auth-tree overreach: user-chosen or upgradeable contracts under a user-signed root add their own `user.require_auth` calls · default P1 (routers, aggregators, wallets-as-contracts; P2 when every contract on the path is allow-listed and immutable)
- **What to look for**: `router.swap`, `aggregator.swap`, zap or batch entry points that call `user.require_auth()` at the root, then call user-supplied tokens, pairs or adapters, or third-party upgradeable contracts; frontends and wallets that sign whatever `simulateTransaction` returns. Why it works: simulation records every `require_auth` reached for the user, including ones a malicious token or adapter adds (`other_token.transfer(user, attacker, balance)` nested under the root). The user signs the whole recorded tree, and the host accepts the nested call because it is in the signed tree. Nothing in the protocol limits which nested contracts may request the user's auth.
- **How to confirm**: register an `Evil` token whose `transfer` also calls `xlm.transfer(&user, &attacker, &x)`; route through it; run in recording mode (`env.mock_all_auths()`), print `env.auths()` and check that the extra transfer is in the user's tree.
- **False positives**: the root uses a narrow `require_auth_for_args` and the path is restricted to an allow-list; funds are pulled by the router with its own `authorize_as_current_contract` rather than with user auth deep in the tree.
- **Fix**: allow-list pools, tokens and adapters; keep user auth at the root with exact args; pull funds into the router first and pay out from the router's balance; wallets must show the full `SorobanAuthorizedInvocation` tree.
- **Source**: Soroswap core OtterSec 2024-02 OS-SWP-SUG-02 https://github.com/soroswap/core/blob/main/audits/2024-02-22_soroswap_ottersec_audit.pdf; Aquarius Certora 2024-12 M-02 (cites rs-soroban-sdk issue #1092); Soroswap Aggregator RV 2024-08 A3 https://github.com/soroswap/aggregator/tree/main/audits

### SOR-53 Nested authorization that cannot be satisfied in practice (live-state args, duplicate auth in one frame, child init under a factory) · default P2 (P1 when it blocks liquidation, repayment or withdrawal)
- **What to look for**: (a) `user.require_auth_for_args(..)` or a nested `token.transfer(user, ..)` whose bound values the contract computes from state that changes every ledger (accrued interest, close factor, exchange rate, live balance); (b) two `require_auth` calls for the same address in one function, often a manual call plus one inside a macro or helper; (c) a factory whose child `initialize` / `__constructor` calls `owner.require_auth()` while the user signed only `factory.create(..)`. Why it works: auth entries commit to exact arg values and tree shape recorded at simulation. Values that move between simulation and execution break the match, and anyone can poke accrual to grief pending transactions. Each `require_auth` for an address needs its own node; in recording mode a second call on the same `Address` object fails with "frame is already authorized" (`auth.rs` `record_invocation`), so simulation of the entry point fails outright.
- **How to confirm**: simulate with `mock_all_auths()` and capture `env.auths()`; advance `env.ledger().set_sequence_number(..)` / `set_timestamp(..)` so interest accrues; replay with `env.mock_auths` built from the captured args; the call should fail. For (b), the recording run itself errors.
- **False positives**: the signed value is a cap (`max_repay`) and the contract computes `actual <= cap`; the nested call is authorized by the contract itself, not the user.
- **Fix**: have users authorize caps, not exact live values; authenticate each address once per frame; make the factory, not the user, the authorizer of child init (or include the child call in the user's signed tree explicitly).
- **Source**: bench soroban-3 Peridot Halborn HAL-16 https://www.halborn.com/audits/peridot-protocol/smart-contract-assessment-e9c4bc; Stellar Security Portal 1033, 1060 (Peridot); rs-soroban-sdk@bd6cc60f `address.rs:234-239`; https://developers.stellar.org/docs/learn/fundamentals/contract-development/authorization ("Duplicate Addresses")

### SOR-54 Transaction-source credentials turn a fee sponsor, relayer or channel account into a confused deputy · default P1 (P0 when the sponsor account holds funds or protocol roles)
- **What to look for**: relayer, paymaster, fee-forwarder or x402-style services in scope that become the transaction (or operation) source of user-built transactions; contracts that treat `require_auth` on the relayer or channel account as proof of intent; flows that copy the simulated auth entries into the submitted transaction without inspection. Why it works: an entry with `SorobanCredentials::SourceAccount` is satisfied by the transaction source's signature and has no nonce or expiry check (`verify_and_consume_nonce` returns early). If the sponsor signs as source a transaction whose tree contains `token.transfer(sponsor, ..)` or `vault.withdraw(sponsor, ..)`, the sponsor has authorized it. A fee bump lets the sponsor pay without being the inner source, which avoids this.
- **How to confirm**: code-read the service: does it reject auth entries with `SourceAccount` credentials, or entries whose address equals the sponsor or channel account? In tests, build the transaction with the relayer as source and check whether a contract call that requires the relayer's auth succeeds.
- **False positives**: sponsorship via fee-bump only, with the user as inner source; the service builds transactions server-side from a fixed allow-list of contracts and functions and drops any entry naming its own accounts.
- **Fix**: sponsor via fee bump; allow-list contracts, Wasm hashes and functions; never sign `SourceAccount` auth that matches the sponsor; cap resources per user.
- **Source**: https://stellar.org/blog/developers/fee-bump-bug-disclosure (SDF sponsor guidance); https://developers.stellar.org/docs/learn/fundamentals/contract-development/authorization ("Transaction Invoker"); rs-soroban-env@0c99950e `auth.rs:2586-2589`

### SOR-55 Cross-account replay of a signed entry between accounts sharing a key · default P2 (P1 when a factory deploys many wallets with one signer and the protected args omit the account)
- **What to look for**: wallet factories where one passkey or ed25519 key controls several account contracts; protocol calls such as `user.require_auth_for_args(().into_val(&env))`, `(amount,)`, `(proposal_id,)` whose args do not include `user` or the contract; `__check_auth` that verifies only the signature over `signature_payload` and does not tie it to its own address. Why it works: the legacy `ENVELOPE_TYPE_SOROBAN_AUTHORIZATION` preimage is network id + nonce + expiration + invocation, without the authorizing address; nonces are per address. An entry signed for account A can be relabelled as account B's (same key, unused nonce) when the invocation is identical. CAP-71-02 (protocol 27) adds `SOROBAN_CREDENTIALS_ADDRESS_V2` with `ENVELOPE_TYPE_SOROBAN_AUTHORIZATION_WITH_ADDRESS`, but the legacy type is not deprecated, so the submitter picks the type.
- **How to confirm**: two account contracts with the same signer; build one entry for A with `env.set_auths`, change only `credentials.address` to B, and call the function for B. Success confirms it.
- **False positives**: the authorized args include the account address (as with `transfer(from, ..)`); each wallet has its own key.
- **Fix**: always include the authorized address, and where useful `env.current_contract_address()`, in `require_auth_for_args`; use per-wallet keys; clients sign `ADDRESS_V2` credentials.
- **Source**: CAP-71-02 https://github.com/stellar/stellar-protocol/blob/master/core/cap-0071-02.md (Motivation; "No deprecation of SOROBAN_CREDENTIALS_ADDRESS")

### SOR-56 Residual allowance or pre-authorization left live across a call to an arbitrary target · default P1
- **What to look for**: a contract that approves `max_fee`, `max_in` or a large amount (or pre-authorizes with `authorize_as_current_contract`), spends less, and then calls a caller-chosen target or returns control; fee forwarders, relayers, routers, zaps, LP-join helpers; `approve(spender, amount, seq + N)` used as a one-shot transfer. Why it works: SEP-41 allowances persist until `expiration_ledger`. Whatever is left can be pulled by the arbitrary target in the same transaction or by any later call from the approved spender.
- **How to confirm**: register an `Evil` target that calls `token.transfer_from(&evil, &forwarder_or_user, &evil, &leftover)`; run the flow with `fee < max_fee`; check `token.allowance(..)` after the call and whether `Evil` received funds.
- **False positives**: the exact amount is approved and fully consumed, or the allowance is reset to 0 before any external call.
- **Fix**: approve exactly what is pulled, or pull the full approved amount and refund; prefer a scoped `authorize_as_current_contract` with exact args over an allowance.
- **Source**: OpenZeppelin/stellar-contracts@7b44552 (#873, fee forwarder); blend-capital/blend-contracts@de6ce25 (`approve(.., seq+10)` replaced by scoped `authorize_as_current_contract`); XOXNO Scout `excessive-token-approval` https://github.com/mihaieremia/scout-audit

### SOR-57 Forced callback: flash loan or pay-and-call pushes funds to an unauthenticated receiver and triggers its hook · default P2 (P1 when the callback target can be a protocol component or another user's contract that holds funds)
- **What to look for**: `flash_loan(receiver, ..)`, `pay_and_call(target, ..)`, `deposit_and_notify(..)` that transfer to a caller-chosen contract and invoke `on_flash_loan` / `exec_op` / a hook with caller-chosen args, without `receiver.require_auth()` or `receiver == initiator`. Why it works: Soroban has no `msg.sender`; a receiver cannot easily tell who started the flow. An attacker drives a third-party receiver's callback with chosen args and unsolicited funds (e.g. makes it take and repay a loan with fees, or run its strategy at a bad moment). W3-45 covers the receiver side; this is the initiator-side check.
- **How to confirm**: register a receiver whose `exec_op` records calls and pays the fee from its own balance; call `pool.flash_loan(receiver, ..)` from a different address without any auth for `receiver`. Success confirms it.
- **False positives**: the lender requires `receiver.require_auth()`; the callback carries no value and the receiver authenticates the initiator itself.
- **Fix**: `receiver.require_auth()` in the lender (cheap on Soroban, and implicit when the receiver is the direct caller).
- **Source**: bench soroban-3 Peridot Halborn, Stellar Security Portal 1053 "Flash Loan Missing Receiver Authorization Enables Forced Callbacks On Third-Party Contracts" https://www.halborn.com/audits/peridot-protocol/smart-contract-assessment-e9c4bc
