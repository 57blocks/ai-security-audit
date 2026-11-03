---
name: sec-web3-soroban
description: >-
  Security checklist for Stellar Soroban smart contracts (Rust + soroban-sdk). Triggers when Cargo.toml depends on soroban-sdk, or when writing/auditing Soroban contracts under contracts/: require_auth authorization, __check_auth custom accounts, initialization and upgrades, Instance/Persistent/Temporary storage and TTL, i128 arithmetic, SEP-41/SAC tokens, cross-contract calls, oracles, DoS and resource limits.
user-invocable: false
---

# sec-web3-soroban · Stellar Soroban contract security

## Scope

Writing and auditing Stellar smart contracts built on `soroban-sdk` (`#![no_std]` Rust -> `wasm32v1-none`). How to detect: `[dependencies]` in `Cargo.toml` contains `soroban-sdk`, or the source contains `#[contract]` / `#[contractimpl]`.

## Read first

- **Read `sec-web3-common` first** (cross-chain general: access control, economic attacks, oracles, keys and operations, report format). This pack covers only Soroban-specific parts and does not repeat general items.
- Severity follows [severity.md](../sec-core/severity.md); P0/P1 must give `file:line` + exploit path + impact.
- Pre-audit readiness (invariants, STRIDE, fuzzing, formal verification, Audit Bank): [refs/pre-audit-readiness.md](refs/pre-audit-readiness.md)
- Full PoC templates: [refs/poc-guide.md](refs/poc-guide.md)

## Attacker model and platform guarantees

**Assume the attacker controls**: all entry function arguments (including any `Address`, `Vec`, `Map`); transaction ordering and timing (can front-run, can sandwich); every account except those that must sign; deploying malicious contracts disguised with the same interface; shaping on-chain state (creating many entries, **extending the TTL of any entry**, since `ExtendFootprintTTLOp` needs no contract authorization).

**Already excluded by the platform — do not report**:

| Do not report | Reason | But still check |
|---|---|---|
| Classic reentrancy | The host forbids direct or indirect reentry into the same contract | External calls are still failure/budget/side-effect boundaries: the callee can panic, exhaust the budget, emit fake events |
| `delegatecall` / proxy hijacking / storage slot collisions | There is no `delegatecall`; a contract cannot execute external bytecode in its own context | The upgrade entry point `update_current_contract_wasm` (SOR-12) |
| Signature replay (standard `require_auth` flow) | Nonce and expiry are enforced by the host | **Hand-written** signature verification in the contract (SOR-09); intermediate-layer replay (SOR-03) |
| `tx.origin` / `msg.sender` misuse | Does not exist; caller identity must be passed explicitly as an `Address` and `require_auth`'d | Authenticating the wrong address (SOR-02) |
| Partial state writes | A transaction is an atomic boundary: panic / `Err` / budget exhaustion rolls back all writes, including nested calls | Swallowing callee errors with `try_*` and continuing (SOR-32) |
| Uninitialized `#[contract]` struct fields | Struct fields are never persisted; state lives only in `env.storage()` | Writing state into the struct and assuming it is saved (logic bug) |

**`require_auth()` is optional** - forgetting to call it, or calling it on the wrong address, is the main source of Soroban vulnerabilities.

## Checklist

### 1. Authorization

### SOR-01 Privileged or debiting function missing `require_auth` · default P0
- **What to look for**: any `pub fn` that reduces a balance, moves funds out, changes config, mints, sets roles, pauses, or upgrades without a corresponding `require_auth()` / `require_auth_for_args()`; writing state keyed by a user `Address` without authenticating that address (Scout detector: `set-contract-storage`, `unprotected-mapping-operation`).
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
- **How to confirm**: enumerate every path that "calls downstream on behalf of some address"; if tests only pass with `mock_all_auths_allowing_non_root_auth()`, it is highly suspicious (plain `mock_all_auths()` does not allow non-root authorization).
- **False positives**: the outer layer already calls `require_auth` on the same address (the authorization tree binds the inner call as a sub-invocation).
- **Fix**:
  ```rust
  pub fn settle(env: Env, user: Address, amount: i128) {
      user.require_auth(); // re-authenticate at every layer that uses user's authority
      token(&env).transfer(&user, &env.current_contract_address(), &amount);
  }
  ```
- **Source**: stellar/stellar-dev-skill@313832e9 security.md §2, development.md "Auth trees and cross-contract propagation"

### SOR-04 Incomplete arguments bound by `require_auth_for_args` · default P1
- **What to look for**: `require_auth_for_args` binds only some arguments (e.g. only `amount`, not `to` / `pool` / `min_out`), letting the attacker change unbound arguments while the user's signature stays valid.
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

### SOR-06 `__check_auth` does not verify `signature_payload` · default P0
- **What to look for**: the `__check_auth` of a custom account (smart wallet/multisig/passkey) verifies a custom message, a fixed string, or a hash carried in the signature arguments, rather than the `signature_payload` passed by the host; or the verification result is ignored (a hand-written check returns `bool` but it is not checked).
- **How to confirm**: whether a signature for operation A can pass authorization for operation B.
- **False positives**: uses the SDK `ed25519_verify` / `secp256r1_verify` (traps on failure) directly on `signature_payload`.
- **Fix**:
  ```rust
  fn __check_auth(env: Env, payload: Hash<32>, sig: BytesN<64>, ctx: Vec<Context>) -> Result<(), AccError> {
      let pk: BytesN<32> = env.storage().instance().get(&DataKey::Owner).ok_or(AccError::NoOwner)?;
      env.crypto().ed25519_verify(&pk, &payload.into(), &sig); // must be the payload
      enforce_policy(&env, &ctx)?;
      Ok(())
  }
  ```
- **Source**: stellar/stellar-dev-skill@313832e9 security.md §11, development.md "Custom accounts"

### SOR-07 `__check_auth` ignores `auth_contexts` or its policy can be bypassed · default P1
- **What to look for**: a wallet claiming limits/allowlists/session keys does not iterate `auth_contexts` to check `Context::Contract { contract, fn_name, args }`; only checks the first context; allows unknown variants such as `Context::CreateContractHostFn` by default; calls `require_auth` on the account itself inside `__check_auth`; no cap on the number of signers (verification cost adds up on every transaction).
- **How to confirm**: sign an authorization containing multiple contexts with a restricted session key, and see whether the second context escapes the limit.
- **False positives**: the wallet is by design single-signer with full authority, and this is documented.
- **Fix**: match on every context -> return `Err` for unknown types; cap `signers.len() <= MAX_SIGNERS`; accumulate limits across contexts rather than judging each one alone.
- **Source**: stellar/stellar-dev-skill@313832e9 security.md §11, §10; development.md "Custom accounts"

### SOR-08 CAP-71 delegated signers not validated · default P0
- **What to look for**: since protocol 27, `env.custom_account().get_delegated_signers()` returns **unsanitized** addresses supplied by the transaction; calling `delegate_auth(&addr)` on them directly lets anyone choose "who signs for me".
- **How to confirm**: the attacker supplies their own address as a delegate in the transaction; does `__check_auth` pass?
- **False positives**: every address is first compared against the registered delegate set in storage.
- **Fix**:
  ```rust
  for d in env.custom_account().get_delegated_signers().iter() {
      if !is_registered_delegate(&env, &d) { return Err(AccError::UnknownDelegate); }
      env.custom_account().delegate_auth(&d);
  }
  ```
- **Source**: stellar/stellar-dev-skill@313832e9 security.md §11, development.md "Custom accounts" (CAP-71)

### SOR-09 Hand-written signature verification without domain separation and replay protection · default P0
- **What to look for**: the contract verifies off-chain signatures (relayer, permit, oracle push, airdrop claim) with `ed25519_verify` / `secp256k1_recover`, and the message lacks a nonce, contract address, network identifier (network passphrase hash), or expiry. The host only prevents replay for the `require_auth` flow; hand-written schemes are unprotected.
- **How to confirm**: whether the same signature can be submitted twice, or reused on testnet / another deployment.
- **False positives**: the signature covers a one-time ID, and the ID is persistently marked as used (and not in temporary storage, see SOR-24).
- **Fix**: message = `sha256(contract_address ‖ network_id ‖ fn ‖ args ‖ nonce ‖ expiry)`; persist `UsedNonce(signer, nonce)` after verification; if `require_auth` can be used, do not hand-write.
- **Source**: stellar/stellar-dev-skill@313832e9 security.md "What the platform rules out" (the host only protects the require_auth flow); sec-web3-common signature replay

### SOR-10 Overly broad `authorize_as_current_contract` scope · default P1
- **What to look for**: contract A pre-authorizes with `env.authorize_as_current_contract` so that B can call `token.transfer` on A's behalf, but the arguments (amount, recipient, target contract) come from user input or are broader than this operation needs; or the B called after pre-authorization is an address passed in by the user.
- **How to confirm**: check whether `contract`, `fn_name`, and `args` of the `InvokerContractAuthEntry` are all determined by the contract itself and exact.
- **False positives**: pre-authorized arguments are computed entirely from contract state, and B is on an allowlist.
- **Fix**: pre-authorize only the exact `(from=self, to=known address, amount=computed value)`; the target contract comes from a stored allowlist.
- **Source**: stellar/stellar-dev-skill@313832e9 development.md "Auth trees and cross-contract propagation"

### 2. Initialization, upgrades, and admin

### SOR-11 `initialize` can be front-run or called repeatedly · default P0
- **What to look for**: uses `init` / `initialize` instead of `__constructor`; no "already initialized" check; or the key used for the check can expire (stored in temporary) (Scout detector: `init-instead-of-constructor`).
- **How to confirm**: when deployment and initialization are two transactions, can the attacker call `initialize` first and set themselves as admin; after initialization, can it be called again to overwrite admin?
- **False positives**: uses `__constructor` (runs atomically exactly once at deployment and does not run again on upgrade).
- **Fix**:
  ```rust
  pub fn __constructor(env: Env, admin: Address) {
      env.storage().instance().set(&DataKey::Admin, &admin);
  }
  // When a legacy contract must keep initialize:
  if env.storage().instance().has(&DataKey::Admin) { panic_with_error!(&env, Error::AlreadyInitialized); }
  ```
- **Source**: stellar/stellar-dev-skill@313832e9 security.md §3, development.md Constructors; coinfabrik/scout-audit@f99a7982 32-init-instead-of-constructor.md

### SOR-12 Unprotected upgrade entry point `update_current_contract_wasm` · default P0
- **What to look for**: the function calling `env.deployer().update_current_contract_wasm(hash)` has no admin/governance authentication, or authenticates an argument address (SOR-02) (Scout detector: `unprotected-update-current-contract-wasm`).
- **How to confirm**: whether anyone can replace the contract code with a WASM hash they uploaded (equivalent to taking over all funds and storage).
- **False positives**: none. If the contract is meant to be non-upgradeable, delete the entry point.
- **Fix**:
  ```rust
  pub fn upgrade(env: Env, new_wasm_hash: BytesN<32>) {
      require_admin(&env);           // or a governance/timelock contract address
      env.deployer().update_current_contract_wasm(new_wasm_hash);
  }
  ```
- **Source**: coinfabrik/scout-audit@f99a7982 6-unprotected-update-current-contract-wasm.md; stellar/stellar-dev-skill@313832e9 development.md Upgradeability

### SOR-13 Incompatible storage schema after upgrade / migrate can run repeatedly · default P1
- **What to look for**: the new version changes the fields of a stored `#[contracttype]` struct (adding a non-`Option` field -> reading old data traps, which can freeze funds permanently); writing back after removing a field loses data; `migrate` has no version gate, can be called repeatedly, or has no authentication; relying on the new WASM's `__constructor` (which **does not** run on upgrade).
- **How to confirm**: fork test: pull the old WASM with `stellar contract fetch`, write data with the old version in the same Env, then upgrade and read.
- **False positives**: only new enum variants / new keys are added; new fields are `Option`.
- **Fix**: store a `SchemaVersion`; `migrate` requires admin and `new_version > current`; new fields use `Option<T>`.
- **Source**: stellar/stellar-dev-skill@313832e9 development.md Upgradeability; OpenZeppelin/stellar-contracts@ddc327eb packages/contract-utils/src/upgradeable/mod.rs

### SOR-14 Upgrade loses upgradeability or does not pin the WASM source · default P2
- **What to look for**: the new WASM no longer contains the `upgrade` entry point (accidentally becomes immutable); the upgrade hash does not come from a reproducible build; the deployed WASM cannot be traced back to source (missing SEP-55 build metadata / build attestation).
- **How to confirm**: compare the live WASM hash with the release artifact; check the new version's exported function list.
- **False positives**: an intentional, announced "final version".
- **Fix**: before upgrading, assert in tests that the new WASM still exports `upgrade`; deploy from CI release artifacts and record the hash; `contractmeta!(key = "binver", val = "x.y.z")`.
- **Source**: OpenZeppelin/stellar-contracts@ddc327eb upgradeable/mod.rs (warning that the module does not perform these checks); stellar/stellar-dev-skill@313832e9 security.md Checklists

### SOR-15 Single-step admin transfer, new admin does not sign · default P2
- **What to look for**: `set_admin(new_admin)` only authenticates the old admin; a typo in the address loses admin control forever (Scout detector: `missing-new-admin-auth`).
- **How to confirm**: check whether the transfer flow requires confirmation from the new address.
- **False positives**: two-step transfer (propose + accept) or `new_admin.require_auth()`.
- **Fix**:
  ```rust
  pub fn set_admin(env: Env, new_admin: Address) {
      require_admin(&env);
      new_admin.require_auth();
      env.storage().instance().set(&DataKey::Admin, &new_admin);
  }
  ```
  Or use OZ `ownable::transfer_ownership` + `accept_ownership` (with `live_until_ledger`).
- **Source**: coinfabrik/scout-audit@f99a7982 30-missing-new-admin-auth.md; OpenZeppelin/stellar-contracts@ddc327eb packages/access/src/ownable/mod.rs

### SOR-16 Over-concentrated admin privileges, no timelock / no emergency switch · default P2
- **What to look for**: a single G address can instantly upgrade, change fees, change the oracle, withdraw funds; no pause; no timelock; the admin private key is a developer's local hot wallet.
- **How to confirm**: list everything the admin can do and assess the maximum loss if the admin is compromised (if compromise allows direct theft of funds, rate per sec-web3-common; key/funds issues are at least P1).
- **False positives**: the admin is a multisig account / governance contract / timelock, and the trust assumptions are documented.
- **Fix**: use a Stellar multisig account or a `__check_auth` multisig contract as admin; sensitive operations go `propose_*` -> `execute_*` (delayed) -> `cancel_*`; separate roles (OZ `access_control`).
- **Source**: stellar/stellar-dev-skill@313832e9 development.md Governance; OpenZeppelin/stellar-contracts@ddc327eb packages/access

### SOR-17 `pause` / `unpause` without authentication or not covering critical entry points · default P1
- **What to look for**: calling OZ `pausable::pause` directly without adding authentication (that low-level function **intentionally** does no authentication); `#[when_not_paused]` missing on entry points such as `withdraw_to`, `liquidate`; users cannot exit while paused and this is not documented.
- **How to confirm**: whether anyone can pause the protocol (DoS); whether any funds path remains usable after pausing.
- **False positives**: an "exit only" path intentionally kept open while paused.
- **Fix**: `fn pause(e: &Env, caller: Address) { access_control::ensure_role(e, &symbol_short!("pauser"), &caller); caller.require_auth(); pausable::pause(e); }`
- **Source**: OpenZeppelin/stellar-contracts@ddc327eb packages/contract-utils/src/pausable/mod.rs (Security Warning)

### 3. Storage and TTL

### SOR-18 Critical state in Temporary storage · default P0
- **What to look for**: balances, debt, collateral, ownership, lock records in `env.storage().temporary()` - on expiry they are **permanently deleted** and cannot be restored; or `get(..).unwrap_or(0)` reads "0" and logic continues (debt zeroed, lock disappears).
- **How to confirm**: in a test, advance `env.ledger().set_sequence_number(..)` past the TTL and read again.
- **False positives**: caches, quotes, data meant to become void on expiry (where voiding brings no gain).
- **Fix**: use `persistent()` for data that must live long; temporary holds only disposable data.
- **Source**: stellar/stellar-dev-skill@313832e9 development.md Storage (decision tree)

### SOR-19 Unbounded or per-user-growing data in Instance storage · default P1
- **What to look for**: `instance().set(&DataKey::Users, &vec)`, `Map<Address, i128>` in instance; instance is a **single** entry (64KB cap on mainnet), and every call reads and writes the whole entry. The attacker keeps adding elements -> every call gets more expensive until it fails permanently (Scout detector: `dynamic-instance-storage`, `dos-unexpected-revert-with-storage`).
- **How to confirm**: find `Vec` / `Map` / `String` / `Bytes` in instance and see whether their length is driven by user input.
- **False positives**: the length has a small hard cap (e.g. <=10 allowlisted tokens, admin-write only).
- **Fix**:
  ```rust
  env.storage().persistent().set(&DataKey::Balance(user.clone()), &bal); // one key per user
  ```
- **Source**: coinfabrik/scout-audit@f99a7982 25-dynamic-instance-storage.md, 17-dos-unexpected-revert-with-storage.md; Veridise "Soroban Security Checklist"; stellar/stellar-dev-skill@313832e9 development.md Storage

### SOR-20 A single persistent entry holding an unbounded collection · default P1
- **What to look for**: one persistent key stores an entire `Vec<Order>` / `Map<Address, Position>`; once it exceeds the 64KB entry cap or the read/write byte limits, writes fail -> protocol DoS, possibly locking funds.
- **How to confirm**: estimate the worst-case serialized size; observe read/write bytes with `env.cost_estimate().resources()`.
- **False positives**: the collection is maintained by the admin and capped.
- **Fix**: split into fine-grained keys (`Order(u64)`, `Position(Address)`), with a counter + pagination.
- **Source**: Veridise "Soroban Security Checklist" (storage distribution); stellar/stellar-dev-skill@313832e9 development.md "Typed storage keys", Fees and resource limits

### SOR-21 Treating TTL expiry as a security mechanism · default P1
- **What to look for**: using expiry of temporary entries to implement "authorization expires", "lock period ends", "quote becomes invalid", "blacklist lifted". Anyone can extend the TTL of any entry, so the expiry time cannot be trusted.
- **How to confirm**: after the attacker runs `ExtendFootprintTTLOp` on the key, is the permission still valid?
- **False positives**: the value also stores an explicit deadline that is checked on read.
- **Fix**:
  ```rust
  let a: Grant = env.storage().temporary().get(&key).ok_or(Error::NoGrant)?;
  if env.ledger().sequence() > a.expiration_ledger { return Err(Error::Expired); }
  ```
- **Source**: stellar/stellar-dev-skill@313832e9 security.md §8, development.md "TTL management"

### SOR-22 Critical entries never extended or ineffective extension parameters · default P2
- **What to look for**: admin, config, user balances never `extend_ttl` on hot paths, and are archived after a long period without interaction, so calls need extra restore fees and operations; `extend_to <= threshold` in `extend_ttl(threshold, extend_to)`, so every call pays an extension fee (Scout detector: `ineffective-extend-ttl`); letting the caller decide the extension length via an argument, so others can be forced to pay high rent.
- **How to confirm**: grep `extend_ttl` and check the constants; check whether instance is extended uniformly at entry points.
- **False positives**: after archival, RPC simulation restores automatically and this is acceptable to the business (since protocol 23, persistent entries in the read/write footprint are restored automatically). Note that temporary has no restore path.
- **Fix**:
  ```rust
  const DAY: u32 = 17_280;
  env.storage().instance().extend_ttl(30 * DAY, 120 * DAY); // threshold < extend_to
  env.storage().persistent().extend_ttl(&DataKey::Balance(u.clone()), 30 * DAY, 120 * DAY);
  ```
- **Source**: stellar/stellar-dev-skill@313832e9 development.md "TTL management"; coinfabrik/scout-audit@f99a7982 28-ineffective-extend-ttl.md

### SOR-23 Wrong default-value semantics when reading a missing entry · default P1
- **What to look for**: `get(&key).unwrap_or_default()` used for "already claimed", "already initialized", "debt", "nonce", etc.; after the entry is deleted/expires, the default value defeats the check (repeated claims, repeated initialization, debt reset to zero).
- **How to confirm**: for each `unwrap_or*` ask: does the default value on a missing entry benefit the attacker?
- **False positives**: the default value is unfavorable to the attacker (e.g. balance defaults to 0 for a pre-debit check).
- **Fix**: use `has()` to distinguish "never written" from "value is 0"; keep security flags in persistent; return an explicit error when missing.
- **Source**: stellar/stellar-dev-skill@313832e9 development.md "TTL management" (never assume an entry is present later)

### SOR-24 Replay-protection / claimed markers in Temporary storage · default P1
- **What to look for**: `Claimed(id)`, `UsedNonce(n)`, `Voted(addr, proposal)` stored in temporary; after they expire and are deleted, the same signature/proof/Merkle leaf can be used again.
- **How to confirm**: in a PoC, advance the ledger past the TTL and replay. If replay can directly claim funds, upgrade to P0.
- **False positives**: the signature/proof itself carries an explicit deadline that is <= the marker's minimum lifetime and is checked during verification.
- **Fix**: keep markers in `persistent()`; or include `expiry` in the signature and enforce in the contract that `expiry` comes before the marker expires.
- **Source**: stellar/stellar-dev-skill@313832e9 development.md Storage (temporary = deleted permanently)

### SOR-25 Storage key collisions or user-controlled keys · default P1
- **What to look for**: concatenating `Symbol` / strings / `Bytes` as keys; different modules using the same `symbol_short!("BAL")`; a user-supplied `Symbol`/`Bytes` used directly as a key (can overwrite system keys such as `Admin`) (Scout detector: `set-contract-storage`).
- **How to confirm**: list how `k` is built for every `storage().*.set(&k, ..)`, and see whether two semantically different values map to the same key.
- **False positives**: a single `#[contracttype] enum DataKey` with address-carrying variants.
- **Fix**:
  ```rust
  #[contracttype]
  #[derive(Clone)]
  pub enum DataKey { Admin, Balance(Address), Allowance(Address, Address) }
  ```
- **Source**: stellar/stellar-dev-skill@313832e9 security.md §6, development.md "Typed storage keys"; coinfabrik/scout-audit@f99a7982 8-set-contract-storage.md

### SOR-26 Read-modify then re-read gets a stale value · default P2
- **What to look for**: a storage value is read into a local and modified, then the same key is `get` again before writing back, and the computation/write-back is based on the old value, overwriting the earlier modification (Scout detector: `uncached-storage-modification`).
- **How to confirm**: multiple `get`s of the same key in one function, with a modification in between that was not `set`.
- **False positives**: no modification between the two reads.
- **Fix**: read once -> modify -> write once; or `set` before calling the helper.
- **Source**: coinfabrik/scout-audit@f99a7982 30-uncached-storage-modification.md

### 4. Arithmetic and numbers

### SOR-27 Release profile missing `overflow-checks = true` · default P1
- **What to look for**: `[profile.release]` in `Cargo.toml` lacks `overflow-checks = true`; in release builds `+ - *` wrap silently (Scout detector: `overflow-check`). In a workspace only the root `Cargo.toml` profile takes effect.
- **How to confirm**: check the profile actually used for the build (workspace root).
- **False positives**: all arithmetic already uses `checked_*` and handles `None` (still recommended to enable as a backstop).
- **Fix**:
  ```toml
  [profile.release]
  overflow-checks = true
  panic = "abort"
  ```
- **Source**: coinfabrik/scout-audit@f99a7982 4-overflow-check.md; stellar/stellar-dev-skill@313832e9 skills/smart-contracts/SKILL.md (release profile)

### SOR-28 Unchecked arithmetic and type truncation · default P1
- **What to look for**: funds-related `a * b / c` without `checked_*`; `as u32` / `as i64` truncating i128; subtracting times/ledger numbers can underflow (Scout detector: `integer-overflow-or-underflow`). Even with overflow-checks, an overflow panic DoSes liquidation/settlement paths that depend on it.
- **How to confirm**: find all arithmetic and `as` conversions on `i128`/`u64`/`u32`, and test with boundary values.
- **False positives**: the value range is provably bounded (e.g. multiplying constants).
- **Fix**:
  ```rust
  let out = amount.checked_mul(price).and_then(|v| v.checked_div(SCALE))
      .ok_or(Error::MathOverflow)?;
  let n: u32 = u32::try_from(len).map_err(|_| Error::Overflow)?;
  ```
  For 256-bit use `checked_*` on `U256`/`I256` (protocol 26+).
- **Source**: stellar/stellar-dev-skill@313832e9 security.md §5; coinfabrik/scout-audit@f99a7982 21-integer-overflow-or-underflow.md

### SOR-29 i128 amount not checked for non-negativity · default P0
- **What to look for**: an `amount: i128` argument without an `amount > 0` (or `>= 0`) check; `transfer(from, to, -1000)` pulls money from `to`; a negative deposit is a reverse withdrawal; a negative fee becomes a reward.
- **How to confirm**: call every entry point that takes an amount with a negative number.
- **False positives**: the amount is passed directly to a SAC/standard token and this contract's accounting does not depend on its sign (the SAC rejects negatives, but **this contract's accounting** may already have been modified).
- **Fix**:
  ```rust
  if amount <= 0 { return Err(Error::InvalidAmount); }
  ```
- **Source**: stellar/stellar-dev-skill@313832e9 security.md §5, development.md Data types

### SOR-30 Precision loss, wrong rounding direction, `^` mistaken for exponentiation · default P1
- **What to look for**: divide before multiply (Scout: `divide-before-multiply`); share mint/redeem rounding in the user's favor (first-depositor/donation attacks, see sec-web3-common); `10 ^ decimals` is actually XOR (Scout: `incorrect-exponentiation`).
- **How to confirm**: round-trip tests with small amounts and extreme ratios (does deposit -> withdraw yield a profit?).
- **False positives**: the error is bounded and favors the protocol.
- **Fix**: multiply before dividing; round mint down and the shares required for redeem up; `10_i128.checked_pow(d)`.
- **Source**: coinfabrik/scout-audit@f99a7982 1-divide-before-multiply.md, 20-incorrect-exponentiation.md; stellar/stellar-dev-skill@313832e9 development.md DeFi patterns

### 5. Error handling and panics

### SOR-31 `unwrap` / `expect` / `panic!` / `assert!` instead of typed errors · default P3
- **What to look for**: `.unwrap()`, `.expect("..")`, `panic!("..")`, `assert!`, `Map::get(..).unwrap()` / `get_unchecked` on entry paths (Scout detectors: `unsafe-unwrap`, `unsafe-expect`, `avoid-panic-error`, `assert-violation`, `unsafe-map-get`). Because transactions roll back atomically, this usually does **not** cause inconsistent state - the actual impact is that callers cannot distinguish errors, fuzzing is noisy, and calling contracts cannot handle it with `try_`.
- **How to confirm**: if the panic can be triggered by the attacker and blocks other users' critical flows (liquidation, withdrawal), upgrade to DoS per SOR-34.
- **False positives**: test code; logically impossible to fail (e.g. `get` right after `set`).
- **Fix**:
  ```rust
  #[contracterror]
  #[derive(Copy, Clone, Debug, Eq, PartialEq)]
  #[repr(u32)]
  pub enum Error { NotInitialized = 1, InvalidAmount = 2 }

  let admin: Address = env.storage().instance().get(&DataKey::Admin)
      .unwrap_or_else(|| panic_with_error!(&env, Error::NotInitialized));
  ```
- **Source**: coinfabrik/scout-audit@f99a7982 2-unsafe-unwrap.md, 3-unsafe-expect.md, 9-avoid-panic-error.md, 15-assert-violation.md, 19-unsafe-map-get.md; stellar/stellar-dev-skill@313832e9 development.md Error handling

### SOR-32 `try_*` swallows the callee's error and execution continues · default P1
- **What to look for**: `let _ = client.try_transfer(..);` or `if let Ok(..)` ignoring the failure branch while still updating local accounting (assuming the transfer succeeded); results of internal functions returning `Result` are discarded (Scout detector: `unused-return-enum`).
- **How to confirm**: make the external call fail (frozen SAC account, no trustline) and see whether this contract's state is still modified.
- **False positives**: the failure branch is handled explicitly and state stays consistent (e.g. recorded as pending claim).
- **Fix**: return an error on failure; or record the failure in `Pending(user)` and use a pull pattern.
- **Source**: stellar/stellar-dev-skill@313832e9 development.md Cross-contract calls / Error handling; coinfabrik/scout-audit@f99a7982 13-unused-return-enum.md

### SOR-33 Error codes renumbered on upgrade · default P3
- **What to look for**: `#[contracterror]` numeric values are changed or reused in a new version, breaking integrators' logic that handles errors by code.
- **How to confirm**: diff the enum values between old and new versions.
- **False positives**: new variants are only appended at the end.
- **Fix**: treat error codes as public ABI; add only, never change.
- **Source**: stellar/stellar-dev-skill@313832e9 development.md Error handling

### 6. DoS and resource limits

### SOR-34 Unbounded iteration over user-growable collections · default P1
- **What to look for**: `for x in list.iter()` where the length of `list` is driven by user writes (holder lists, order books, voters); each iteration reads/writes storage or emits events; recursion without termination (Scout detectors: `dos-unbounded-operation`, `infinite-recursion-over-storage`, `iterators-over-indexing`). Once CPU (about 400M instructions/tx on mainnet) or read/write entry limits are exceeded, the function fails permanently.
- **How to confirm**: `Env::default()` already enforces mainnet resource limits in tests (SDK 25+); create N entries, call, and observe when it fails.
- **False positives**: the cap is controlled by the admin and the constant is small.
- **Fix**: explicit cap `if list.len() > MAX { return Err(..) }`; paginated processing (`start, limit`); switch to a pull pattern where each user claims for themselves.
- **Source**: stellar/stellar-dev-skill@313832e9 security.md §10, development.md Fees and resource limits; coinfabrik/scout-audit@f99a7982 11-dos-unbounded-operation.md, 32-infinite-recursion-over-storage.md

### SOR-35 `Vec` / `Map` inputs stored without per-element validation · default P2
- **What to look for**: `pub fn set_list(env, items: Vec<Address>)` stores directly; the host passes collection elements as untyped `Val`, so elements may not convert back to the expected type and later reads trap (permanent DoS); no length cap (Scout detector: `avoid-vec-map-input`).
- **How to confirm**: call with a `Vec<Val>` argument mixing in wrong types, then call the read path.
- **False positives**: each element is `try_into_val`'d / accessed by iteration before storing, with a length cap.
- **Fix**: cap input length + validate each element (e.g. `for a in items.iter() { validate(&a)?; }`) before storing as fine-grained keys.
- **Source**: coinfabrik/scout-audit@f99a7982 27-avoid-vec-map-input.md; Veridise "Soroban Security Checklist"

### SOR-36 External dependency failure blocks critical flows (push payments) · default P1
- **What to look for**: one call does `transfer` to multiple recipients; any recipient failing (SAC account without trustline, frozen by the issuer / not authorized under `AUTH_REQUIRED`, blacklisting token, malicious contract trap) rolls back the whole call - liquidations, distributions, auction settlements get stuck on a single user.
- **How to confirm**: in a PoC remove or freeze a recipient's trustline (`StellarAssetClient::set_authorized(&addr, &false)`) and see whether the main flow fails.
- **False positives**: transfers only to the caller themselves.
- **Fix**: pull pattern (record `Claimable(user)` and let users `claim` themselves); for third-party transfers use `try_transfer` and record failures as pending claims.
- **Source**: stellar/stellar-dev-skill@313832e9 development.md "Tokens from the contract side", security.md Token-consumer review

### 7. External calls and tokens

### SOR-37 Calling an arbitrary user-supplied contract address · default P1
- **What to look for**: `token: Address`, `pool: Address`, `oracle: Address` come from arguments and are used directly to build a client and call it; a forged contract can return arbitrary values, emit fake events, exhaust the budget (it cannot reenter, but it can lie).
- **How to confirm**: deploy a malicious contract with the same interface (`env.register(FakeToken, ())` in tests) and pass it as the argument.
- **False positives**: the address comes from a stored allowlist or a factory registry; the call result does not affect this contract's funds.
- **Fix**:
  ```rust
  let allowed: bool = env.storage().persistent().has(&DataKey::AllowedToken(token.clone()));
  if !allowed { return Err(Error::TokenNotAllowed); }
  ```
- **Source**: stellar/stellar-dev-skill@313832e9 security.md §4

### SOR-38 Trusting cross-contract return values · default P1
- **What to look for**: using `balance`, `price`, `shares`, `amount_out` returned by an external contract directly for accounting, with no sign, range, or consistency checks.
- **How to confirm**: have a mock contract return 0 / negative / huge values and observe this contract's behavior.
- **False positives**: return values are display only.
- **Fix**: `if v <= 0 || v > MAX_REASONABLE { return Err(Error::InvalidExternal); }`; for funds, rely on the balance change observed by this contract (SOR-39).
- **Source**: stellar/stellar-dev-skill@313832e9 security.md §9

### SOR-39 Not reconciling against the amount actually received (non-standard / fee-on-transfer tokens) · default P1
- **What to look for**: `credit(user, amount)` directly after `token.transfer(&user, &this, &amount)`; a custom token may deliver less, or its transfer hook may behave abnormally.
- **How to confirm**: deposit with a fee-charging test token and compare the accounting with the contract's actual balance.
- **False positives**: only allowlisted SACs or audited standard SEP-41 tokens are accepted.
- **Fix**:
  ```rust
  let before = tk.balance(&this);
  tk.transfer(&user, &this, &amount);
  let received = tk.balance(&this).checked_sub(before).ok_or(Error::Math)?;
  ```
- **Source**: stellar/stellar-dev-skill@313832e9 security.md Token-consumer review

### SOR-40 Stellar Asset Contract (SAC) properties not handled · default P2
- **What to look for**: accepting SACs of arbitrary classic assets without considering: issuer **clawback** (assets held by the contract can be clawed back -> accounting exceeds the actual balance); `AUTH_REQUIRED` / `AUTH_REVOCABLE` freezing; G accounts need a trustline to receive and balances are capped at i64; transferring to the issuer burns, transferring out from the issuer mints; native XLM is also a SAC.
- **How to confirm**: in tests, after `env.register_stellar_asset_contract_v2(issuer)`, call `clawback` and `set_authorized(false)`, and observe the protocol's solvency and availability.
- **False positives**: the asset allowlist contains only assets without clawback or freeze flags, and this is documented.
- **Fix**: reconcile against actual balances; isolate or reject clawback-enabled assets; prompt for trustlines before paying G addresses (client side) + pull pattern (SOR-36).
- **Source**: stellar/stellar-dev-skill@313832e9 development.md "Tokens from the contract side", security.md Token-consumer review

### SOR-41 Assuming decimals is 7 · default P1
- **What to look for**: hard-coding `10_000_000` / `1e7` as the precision of every token. Classic asset SACs have 7, but custom SEP-41 tokens can have any `decimals()`; cross-token pricing and oracle prices also differ in precision.
- **How to confirm**: run the pricing/liquidation path with an 18- or 6-decimal token.
- **False positives**: the protocol accepts only SACs, with an allowlist.
- **Fix**: read and store `decimals()` at registration and scale uniformly in calculations; read oracle precision separately (SOR-45).
- **Source**: stellar/stellar-dev-skill@313832e9 security.md Token-consumer review (never assume 7)

### SOR-42 Self-implemented SEP-41 token: allowance expiry, approve race, interface deviations · default P1
- **What to look for**: `approve` does not validate `expiration_ledger >= env.ledger().sequence()` (when `amount > 0`); reading the allowance does not check expiry (relies only on temporary TTL - anyone can extend the TTL, see SOR-21); `transfer_from` does not deduct the allowance or does not authenticate `spender`; same for `burn_from`; missing standard event format (Scout detector: `token-interface-events`); `to` in `transfer` does not use `MuxedAddress` (new interface).
- **How to confirm**: after approve, advance the ledger past `expiration_ledger` and see whether `transfer_from` still succeeds.
- **False positives**: uses the OZ `stellar-tokens` or `soroban-token-sdk` implementation directly.
- **Fix**:
  ```rust
  fn allowance(env: &Env, from: &Address, spender: &Address) -> i128 {
      match env.storage().temporary().get::<_, AllowanceValue>(&DataKey::Allowance(from.clone(), spender.clone())) {
          Some(a) if a.expiration_ledger >= env.ledger().sequence() => a.amount,
          _ => 0,
      }
  }
  ```
  Calling protocols should prefer exact-amount `require_auth` over long-lived allowances; approve 0 before lowering an allowance.
- **Source**: stellar/stellar-dev-skill@313832e9 development.md "Tokens from the contract side", security.md §7; coinfabrik/scout-audit@f99a7982 23-token-interface-events.md; SEP-41

### SOR-43 Missing caller constraints such as slippage and deadline (check-then-act) · default P1
- **What to look for**: swap / exchange / withdrawal compute the output amount from live on-chain state with no `min_out` / `max_in` / `deadline` parameters (Scout detector: `front-running`); the state check and its use are split across two transactions (e.g. `quote` then `execute`, with state changeable in between).
- **How to confirm**: insert a transaction that changes the pool state before the user's transaction; does the user still trade at the worse price?
- **False positives**: the amount is exactly specified by the user with no price dependency.
- **Fix**:
  ```rust
  if env.ledger().timestamp() > deadline { return Err(Error::Expired); }
  if amount_out < min_out { return Err(Error::SlippageExceeded); }
  ```
- **Source**: stellar/stellar-dev-skill@313832e9 security.md §7; coinfabrik/scout-audit@f99a7982 24-front-running.md

### SOR-44 Value-relevant randomness from `env.prng()` or ledger data · default P1
- **What to look for**: lotteries, NFT rarity, liquidator selection using `env.prng()`, `ledger().timestamp()`, `ledger().sequence()` (Scout detector: `insufficiently-random-values`). The `prng` seed comes from ledger state and is predictable; the submitter can simulate and submit selectively.
- **How to confirm**: whether the result can be known by simulation before submission.
- **False positives**: the randomness does not affect value (e.g. UI shuffling).
- **Fix**: commit-reveal (user submits a hash, reveals in a later phase) or a verifiable randomness source (VRF oracle) with proof verification.
- **Source**: stellar/stellar-dev-skill@313832e9 development.md Execution model (prng predictable); coinfabrik/scout-audit@f99a7982 5-insufficiently-random-values.md

### SOR-45 Oracle price freshness, precision, and source not validated · default P1 (P2 for inconsistent provider partial-update semantics)
- **What to look for**: calling `lastprice(asset)` on an oracle such as Reflector returns `Option<PriceData { price, timestamp }>`, and the code `unwrap`s it directly without checking the difference between `timestamp` and the current time, without reading `decimals()`, and without checking `price > 0`; the oracle address can be passed in by the user; a single source with no circuit breaker. **When the audit target is the oracle provider itself (this variant defaults to P2)**, first write down the semantics of "latest price" under partial updates (a round reports only some assets): is it the **global** last reported timestamp, or the most recent valid value **for this asset / this pair**? Then check that every read function is consistent:
  - Single-asset queries (`lastprice`) should use that asset's own last timestamp; when queried only by the global last timestamp, assets not reported in this round return `None` outright.
  - Cross prices (`x_last_price`, `x_price`, `x_twap`) and batch queries (`prices`) that look up both sides using only the global last timestamp return `None` after a partial update even when both assets have valid prices; if each side uses its own timestamp, specify which timestamp is returned (the older side) so consumers can judge freshness.
  - Compare the timestamp selection item by item for every family of single-asset / cross reads (latest, at a given timestamp, last N records, TWAP); any inconsistent pair is a candidate issue. README notes such as "prices may be stale / callers judge freshness themselves" only cover "returns an old value", not "returns `None` although a price exists", and a known issue in the single-asset variant cannot be used to dismiss the cross variant.
- **How to confirm**: test the lending liquidation path with a mock oracle returning an old timestamp / zero price. Take timestamp units from the documentation of the oracle contract in use; do not assume. Provider: write prices for assets A and B, then update only A, and for every family of read functions call both the single-asset and cross versions (`lastprice(B)`, `x_last_price(A,B)`, `x_prices(A,B,N)`, `x_twap(A,B,N)`) to see which return `None` or an old value.
- **False positives**: display only, or there is independent TWAP/multi-source validation.
- **Fix**:
  ```rust
  let p = oracle.lastprice(&asset).ok_or(Error::NoPrice)?;
  let now = env.ledger().timestamp();
  if p.price <= 0 || now.saturating_sub(p.timestamp) > MAX_AGE { return Err(Error::StalePrice); }
  ```
  Store the oracle address in an allowlist; take the median of multiple sources; pause on excessive deviation. Provider: cross price / batch queries fetch each asset's price at its own last timestamp, and return the older of the two timestamps.
- **Source**: stellar/stellar-dev-skill@313832e9 security.md §9, development.md DeFi patterns (Oracles); sec-web3-common oracle items; bench soroban-1 M-05

### SOR-46 Critical state changes emit no events or wrongly formatted events · default P2
- **What to look for**: no events for admin changes, upgrades, fees, pause, role grants, funds in/out (Scout detector: `storage-change-events`); token events not in SEP-41 shape (wallets/indexers cannot see them); using `log!` diagnostic events for logic (not part of consensus, off by default).
- **How to confirm**: for each privileged function that writes storage, check whether it publishes a `#[contractevent]`.
- **False positives**: purely internal counters.
- **Fix**:
  ```rust
  #[contractevent]
  pub struct AdminChanged { #[topic] pub old: Address, pub new: Address }
  AdminChanged { old, new: new_admin.clone() }.publish(&env);
  ```
- **Source**: coinfabrik/scout-audit@f99a7982 22-storage-change-events.md, 23-token-interface-events.md; stellar/stellar-dev-skill@313832e9 development.md Events

### SOR-47 Dependency and imported contract versions not pinned · default P2
- **What to look for**: `soroban-sdk` too old (contains fixed vulnerabilities) or not locked with `Cargo.lock` (Scout detector: `soroban-version`); the WASM referenced by `contractimport!(file = "../x.wasm")` is not tracked as a dependency, so the one used in tests differs from the one embedded at launch (Scout: `contract-import-dependency`); a dependent external contract is **itself upgradeable** and this contract does not pin/monitor its WASM hash.
- **How to confirm**: `cargo tree -p soroban-sdk`; check whether the `contractimport!` path is produced by the build script; check whether the dependent contract has an `upgrade` entry point and who its admin is.
- **False positives**: the dependent contract is non-upgradeable or under the same governance.
- **Fix**: pin the SDK version and follow security advisories; make imported contracts build dependencies in the workspace so CI builds them before this contract; record the expected WASM hash of critical external contracts and alert on changes in monitoring.
- **Source**: coinfabrik/scout-audit@f99a7982 12-soroban-version.md, 29-contract-import-dependency.md; Veridise "Soroban Security Checklist" (contract dependencies)

### SOR-48 `unsafe` blocks and `core::mem::forget` · default P3
- **What to look for**: `unsafe { .. }`, `core::mem::forget`, hand-written FFI in the contract (Scout detectors: `avoid-unsafe-block`, `avoid-core-mem-forget`).
- **How to confirm**: explain why it is needed and whether a safe SDK API can replace it. If the `unsafe` code handles funds-related data, upgrade according to actual impact.
- **False positives**: none (almost never needed in contracts).
- **Fix**: remove `unsafe` and use `soroban_sdk` types; `let _ = v;` instead of `forget`.
- **Source**: coinfabrik/scout-audit@f99a7982 10-avoid-unsafe-block.md, 7-avoid-core-mem-forget.md

## PoC guide (soroban-sdk testutils)

Full templates in [refs/poc-guide.md](refs/poc-guide.md). Key points:

1. In `src/test.rs` (`#![cfg(test)]`) use `Env::default()` + `env.register(Contract, (args,))` + the generated `ContractClient`. `Env::default()` already applies mainnet CPU/memory limits, so DoS PoCs reproduce directly.
2. **`mock_all_auths()` hides authorization bugs**: it allows any `require_auth` on any address - tests for missing `require_auth` (SOR-01) or authenticating the wrong address (SOR-02) still pass. Rules:
   - To prove "authorization is missing": **do not mock any authorization**; call `try_xxx` as the attacker, and if it returns `Ok` the vulnerability is confirmed.
   - To prove "the authorized party is correct": **immediately** after the call, assert that `env.auths()` (keeps only the most recent call; any later call, including read-only ones, clears it) equals the expected `(Address, AuthorizedInvocation)` tree.
   - Exact authorization: `env.mock_auths(&[MockAuth { address, invoke: &MockAuthInvoke { contract, fn_name, args, sub_invokes } }])` approves only the specified call; the attacker path should fail.
   - Needing `mock_all_auths_allowing_non_root_auth()` to make it pass -> check SOR-03.
3. Time/TTL: `env.ledger().set_sequence_number(..)` / `set_timestamp(..)`; read TTL with `env.as_contract(&id, || env.storage().persistent().get_ttl(&key))`.
4. Tokens: `env.register_stellar_asset_contract_v2(issuer)` gives a real SAC, so clawback / `set_authorized` can be tested.
5. Malicious external contracts: define a same-interface `#[contract] struct Evil` in tests and `env.register(Evil, ())`.
6. Resources: read consumption with `env.cost_estimate().resources()`; assert that inputs exceeding the limits fail.
7. Assert **impact** (balance changes, admin replaced), not just "the call succeeded". P0/P1 reports attach the test function name and `cargo test <name>` output.

## Audit perspectives

Go through the following four dimensions item by item; for each dimension, run the tools first (`cargo scout-audit --output-format json`), then manually review the business logic the tools cannot judge.

**Access and authorization** (SOR-01~10, 15~17)
- Draw a table of every entry function x every `Address` argument: whose authority is consumed, who is authenticated, and whether the authenticated party comes from an argument or from storage.
- Trace cross-contract authorization trees: which downstream calls execute on the user's behalf, whether the outer layer re-authenticates; the scope of `authorize_as_current_contract`.
- Custom accounts: payload, contexts, delegated signers, signer cap.
- Admin lifecycle: how it is set (constructor), how it is transferred (two-step), what it can do (whether it can touch user funds directly), whether there is a timelock/multisig.

**Funds and tokens** (SOR-05, 28~30, 36~45)
- List every funds inflow/outflow point; for each, check amount sign, precision, amount actually received, and behavior when the recipient fails.
- Set of supported tokens: allowlist or arbitrary? Can SAC clawback/freeze/trustline break solvency or block flows?
- Pricing: oracle freshness and precision, slippage and deadline, rounding direction, first-depositor attacks.
- Write down the conservation-of-funds invariant (see refs/pre-audit-readiness.md) and verify it with proptest/fuzz.

**Storage and TTL** (SOR-18~26, 34~35)
- List all storage keys: type (instance/persistent/temporary), growth pattern (fixed/per-user/unbounded), who can write, consequence of expiry.
- Any "invalid on expiry" design must carry an explicit deadline inside the value.
- Estimate the worst-case instance entry size and the read/write entry count/bytes per transaction.

**Upgrades and external calls** (SOR-11~14, 32, 37~38, 47)
- Upgrade entry authentication, migrate version gate, schema compatibility (rehearse with a fork test), whether the new WASM keeps upgradeability.
- Each external call: source of the target address (storage/argument), whether return values are validated, whether failures are swallowed by `try_`, whether the dependent contract can be upgraded by its admin.
- Consistency between deployed WASM and source (SEP-55 metadata, release artifact hash).

## Further reading

- Stellar contract security: https://developers.stellar.org/docs/build/security-docs
- Stellar authorization model: https://developers.stellar.org/docs/learn/fundamentals/contract-development/authorization
- Scout Soroban detectors: https://coinfabrik.github.io/scout-audit/docs/intro
- OpenZeppelin Stellar Contracts: https://docs.openzeppelin.com/stellar-contracts
- Certora, "Your Roadmap to a Soroban Security Audit": https://www.certora.com/blog/roadmap-to-a-soroban-security-audit
- Veridise, "Soroban Security Checklist: Prepare for Your Audit": https://veridise.com/blog/audit-insights/building-on-stellar-soroban-grab-this-security-checklist-to-avoid-vulnerabilities/
- Stellar Security Portal (formerly sorobansecurity.com, audit reports and vulnerability database): https://stellarsecurityportal.com/
- SEP-41 Token Interface: https://stellar.org/protocol/sep-41
