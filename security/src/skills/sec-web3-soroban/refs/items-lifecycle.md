# sec-web3-soroban items: initialization, upgrades, admin, deployment and macros

Part of [sec-web3-soroban](../SKILL.md). Its "Read first" section, attacker model and platform guarantees apply to every item here.

### SOR-11 `initialize` can be front-run or called repeatedly · default P0
- **What to look for**: uses `init` / `initialize` instead of `__constructor`; no "already initialized" check; or the key used for the check can expire (stored in temporary) (Scout detector: `init-instead-of-constructor`).
- **Also check**: a contract that has both `__constructor` and an `initialize`/`init` path, or sets budgets and supplies lazily on first use instead of in the constructor (Runtime Verification Matrixdock XAUm finding 924; RV Escrow finding 683, via stellarsecurityportal.com). "Only the factory calls `initialize`" is not a protection: anyone can deploy the same uploaded WASM directly and initialize it, so `initialize` still needs `admin.require_auth()` (blend-capital/blend-contracts@0a88dad). A factory that forwards caller-chosen constructor args together with a caller-chosen salt reintroduces front-running at the predicted address (SOR-64; Blend v1 OtterSec OS-BCL-ADV-03). Detect initialization with a dedicated flag, not "admin is set" (Blend v1 Certora BLRC-004).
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

### SOR-12 Unprotected upgrade entry point (`update_current_contract` / `update_current_contract_wasm`) · default P0
- **What to look for**: a function that calls `env.deployer().update_current_contract(ContractExecutable::Wasm(hash))` (SDK ≥ 28, CAP-85) or the deprecated `update_current_contract_wasm(hash)` without admin/governance authentication, or that authenticates an argument address (SOR-02). Grep for both names: the Scout detector `unprotected-update-current-contract-wasm` only knows the old one. `update_current_contract(ContractExecutable::ExternalRef { .. })` and an owner's `env.executable_refs().set(..)` are upgrade entry points too (SOR-66). The swap is not immediate: the new executable applies only after the current contract function returns successfully, so code after the call in the same function still runs the old WASM, and a `migrate` that exists only in the new WASM must be a separate contract call (SOR-13).
- **Also check**: governance dispatchers where several message kinds share one entry point: every match arm that reaches the upgrade call must apply the same signer-set or role check (Zellic Pyth Pro Stellar 3.1: a retired guardian set inside its grace window could still run the upgrade branch).
- **How to confirm**: `let h = env.deployer().upload_contract_wasm(EVIL_WASM);` then call `upgrade(&h)` with no `mock_auths` (or with only the attacker's auth); if it succeeds, the attacker can replace the code (equivalent to taking all funds and storage).
- **False positives**: none. If the contract is meant to be non-upgradeable, delete the entry point.
- **Fix**:
  ```rust
  pub fn upgrade(env: Env, new_wasm_hash: BytesN<32>) {
      require_admin(&env);           // stored admin, or a governance/timelock contract address
      env.deployer().update_current_contract(ContractExecutable::Wasm(new_wasm_hash));
  }
  ```
- **Source**: stellar/rs-soroban-sdk@bd6cc60f soroban-sdk/src/deploy.rs (`update_current_contract`, deprecation of `update_current_contract_wasm`, "only updated after the invocation has successfully finished"), soroban-sdk/src/_migrating.rs v27→v28 item 4; CAP-85 https://github.com/stellar/stellar-protocol/blob/master/core/cap-0085.md; coinfabrik/scout-audit@f99a7982 6-unprotected-update-current-contract-wasm.md; Zellic Pyth Pro Stellar 3.1 (github.com/Zellic/publications)

### SOR-13 Incompatible storage schema after upgrade / migrate can run repeatedly · default P1
- **What to look for**: the new version changes the fields of a stored `#[contracttype]` struct. The effect depends on the SDK version that reads the data:
  - **SDK < 28**: the stored map must match the struct exactly. Adding any field (even an `Option`), removing or renaming one makes every read of old data trap, which can freeze funds permanently.
  - **SDK ≥ 28**: unpacking is tolerant. A missing field reads as void (`None` for `Option`, an error for other types); a stored key the struct does not have is silently discarded, and is lost if the value is written back. When two code versions read the same entry (staged rollout, shared library, contracts on one `ExternalRef`), only the fields of the struct that last wrote survive. Do not rely on decode failure to detect a schema mismatch (SOR-72).
  - Tuple structs and enums are encoded as vecs on every version and stay strict: renaming an enum variant, changing an integer enum's discriminant, or inserting/reordering tuple-struct fields breaks or changes the meaning of stored data.
  Also: `migrate` has no version gate, can be called repeatedly, or has no authentication; reliance on the new WASM's `__constructor` (it **does not** run on upgrade).
- **Also check**: (a) upgrade and migrate must run together, under one auth tree. The swap applies only when the `upgrade` call returns (SOR-12), so `migrate` is a second call: from an upgrader contract in the same root invocation, or a later transaction. If a permissionless wrapper calls `target.upgrade` and the target's admin auth is a separate top-level entry, anyone can lift that entry and upgrade without running `migrate` (bench soroban-8 Axelar amplifier-stellar OtterSec OS-AXT-ADV-00). (b) Migration state "not started" must differ from "initial/finished", and `migrate` must not be callable without a pending upgrade (OZ stellar-contracts v0.2.0 audit L-01/L-02).
- **How to confirm**: fork test: pull the old WASM with `stellar contract fetch`, register it, write data, upgrade with `update_current_contract`, then read and write back with the new code; on SDK ≥ 28 re-read with the old struct to see dropped fields. Check the `soroban-sdk` version in both builds' `Cargo.lock`.
- **False positives**: only new enum variants / new keys are added; on SDK ≥ 28, new fields are `Option` and no older code path writes the struct back.
- **Fix**: store a `SchemaVersion`; `migrate` requires admin and `new_version > current` and marks completion; upgrade and migrate run from one authorized call; new fields use `Option<T>`; never let an older code path write back a newer struct.
- **Source**: stellar/rs-soroban-sdk@bd6cc60f soroban-sdk/src/_migrating.rs v27→v28 item 2, _migrating/v28_contracttype_unpacking.rs; stellar/stellar-dev-skill@313832e9 development.md Upgradeability; OpenZeppelin/stellar-contracts@ddc327eb packages/contract-utils/src/upgradeable/mod.rs; Axelar OtterSec 2025-04 OS-AXT-ADV-00 https://github.com/axelarnetwork/audits/blob/main/audits/2025-04%20axelar_cgp_soroban_stellar_audit_final.pdf; OZ audits https://github.com/OpenZeppelin/stellar-contracts/tree/main/audits

### SOR-14 Upgrade loses upgradeability or does not pin the WASM source · default P2
- **What to look for**: the new WASM no longer contains the `upgrade` entry point (accidentally becomes immutable); the upgrade hash does not come from a reproducible build; the deployed WASM cannot be traced back to source (missing SEP-55 build metadata / build attestation).
- **Also check**: a contract cannot verify on-chain that a proposed WASM hash has been uploaded (or what it contains), so a governance proposal or timelock storing a hash must be validated off-chain before it executes (Zellic Volta Wallet discussion 4.4). A factory's stored child-WASM hash is upgrade power over every future child and needs the same gate and timelock as `upgrade` (SOR-65; Peridot Halborn HAL-49, bench soroban-3). Contracts and monitors can read a dependency's current code with `Address::executable()` (CAP-68) instead of trusting it off-chain only.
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
- **Also check**: a commit/apply timelock on fees, admin or oracle means nothing if the same key can call `upgrade` instantly and replace the code that enforces it; the timelock must cover the upgrade path too (Certora Aquarius H-01; Peridot Halborn HAL-52, bench soroban-3; Certora Slender M-4). Roles meant to be independent (admin, pause guardian, oracle setter) assigned to one address are effectively one key (CoinFabrik soroban-audit-harness soroban-core).
- **How to confirm**: list everything the admin can do and assess the maximum loss if the admin is compromised (if compromise allows direct theft of funds, rate per sec-web3-common; key/funds issues are at least P1).
- **False positives**: the admin is a multisig account / governance contract / timelock, and the trust assumptions are documented.
- **Fix**: use a Stellar multisig account or a `__check_auth` multisig contract as admin; sensitive operations go `propose_*` -> `execute_*` (delayed) -> `cancel_*`; separate roles (OZ `access_control`).
- **Source**: stellar/stellar-dev-skill@313832e9 development.md Governance; OpenZeppelin/stellar-contracts@ddc327eb packages/access

### SOR-17 `pause` / `unpause` without authentication or not covering critical entry points · default P1
- **What to look for**: calling OZ `pausable::pause` directly without adding authentication (that low-level function **intentionally** does no authentication); `#[when_not_paused]` missing on entry points such as `withdraw_to`, `liquidate`; users cannot exit while paused and this is not documented.
- **Also check**: a pause flag held in a router or aggregator does not protect pools or adapters that can be called directly; the flag must be checked in the contract that moves funds (RV Soroswap Aggregator B1.6). Flash-loan entry points often re-implement the request pipeline and skip the pool status or frozen check (Blend v2 Code4rena M-01 and Certora M-01, bench soroban-2). Liquidation paths not gated by pause (eq-lab/slender@dc05add).
- **How to confirm**: whether anyone can pause the protocol (DoS); whether any funds path remains usable after pausing.
- **False positives**: an "exit only" path intentionally kept open while paused.
- **Fix**: `fn pause(e: &Env, caller: Address) { access_control::ensure_role(e, &symbol_short!("pauser"), &caller); caller.require_auth(); pausable::pause(e); }`
- **Source**: OpenZeppelin/stellar-contracts@ddc327eb packages/contract-utils/src/pausable/mod.rs (Security Warning)

### SOR-64 Factory salt is predictable or can be squatted; pre-deployed SAC traps a critical flow · default P2 (P1 when the squatter fixes admin, fee or oracle of the instance others will use)
- **What to look for**: `env.deployer().with_current_contract(salt)` or `with_address(addr, salt)` where `salt` is caller-chosen, constant, empty, or derived only from public data such as `(token_a, token_b)`, while constructor/init args (admin, fee, oracle) are not part of the salt. Off-chain flows that pre-compute `deployed_address()` and send funds or approvals there before deployment. Critical paths ("create market", "list asset") that call `with_stellar_asset(..).deploy()` or deploy a pool unconditionally. Why: contract id = hash(network id, deployer, salt); the WASM and constructor args are not inputs. Whoever deploys first with that salt picks the constructor args at the address others expect, and the victim's deploy then fails forever. Any classic asset's SAC can be deployed by anyone without auth, so a later `deploy` in the protocol's flow traps.
- **How to confirm**: in a test, the attacker calls `factory.deploy(&victim_salt, &attacker_admin)` first; the victim's call fails, or the expected address is attacker-controlled. For SAC: deploy the SAC first (`env.register_stellar_asset_contract_v2`), then run the protocol's create path.
- **False positives**: salt binds the deployer or owner and every identity field; `with_address(user, salt)` (requires the user's auth); the flow checks for an existing contract and reuses it.
- **Fix**: `salt = sha256(owner ‖ constructor args ‖ user_salt)`, or deploy via `with_address(user, salt)`; check whether the SAC exists (`Address::executable()`) before deploying, never deploy unconditionally.
- **Source**: CAP-46-02 https://github.com/stellar/stellar-protocol/blob/master/core/cap-0046-02.md; stellar/rs-soroban-sdk@bd6cc60f soroban-sdk/src/deploy.rs (`with_current_contract`, `with_address`, `with_stellar_asset`); Blend v1 OtterSec OS-BCL-ADV-03 https://github.com/blend-capital/blend-contracts/blob/main/audits/blend_capital_final.pdf; Phoenix Veridise V-PHX-VUL-005 (bench soroban-4) https://github.com/Phoenix-Protocol-Group/phoenix-contracts/blob/main/docs/VAR_MoonBite_240103_OfficialR.pdf; Certora Aquarius L-01, L-03

### SOR-65 Factory deploys from a caller-supplied WASM hash, or "deployed by our factory" is trusted without checking · default P1 (P0 when other contracts grant privileges to factory-deployed instances)
- **What to look for**: factory or pool `initialize`/`__constructor` taking `wasm_hash: BytesN<32>` from an untrusted caller and passing it to `deploy_contract` / `deploy_v2` (including child token or staking contracts); a stored child-WASM hash the admin can swap instantly with no timelock; consumers (backstop, router, registry) that accept any address as "a pool" without checking it was deployed by the factory. Why: anyone can upload any WASM, and deploy accepts any uploaded hash. Every child carries the trusted factory as deployer, so a registry that trusts "created via factory" accepts arbitrary code.
- **How to confirm**: `env.deployer().upload_contract_wasm(EVIL)` (or `env.upload`), call the factory with that hash, then use the resulting "pool" with the router/backstop. For the consumer side, register a fresh `#[contract] Evil` and pass it where a pool is expected.
- **False positives**: the hash comes only from admin-controlled storage behind a timelock; consumers check a factory registry (`factory.is_pool(addr)`) or the code hash with `Address::executable()`.
- **Fix**: store allowed WASM hashes in the factory and gate changes like `upgrade` (SOR-14/16); consumers verify membership in the factory's registry before trusting a contract.
- **Source**: Phoenix Veridise V-PHX-VUL-004 (bench soroban-4) https://github.com/Phoenix-Protocol-Group/phoenix-contracts/blob/main/docs/VAR_MoonBite_240103_OfficialR.pdf; Peridot Halborn HAL-49 (bench soroban-3) https://www.halborn.com/audits/peridot-protocol/smart-contract-assessment-e9c4bc; Blend v1 Certora BL-003 https://github.com/blend-capital/blend-contracts/blob/main/audits/BlendCertoraReport.pdf

### SOR-66 Executable references (CAP-85): the owner contract holds the code of every contract using its tag; tag keys can collide with caller-supplied storage keys · default P1 (P0 when an attacker can write the owner's tag entry)
- **What to look for**: `deploy_contract(ContractExecutable::ExternalRef(..), ..)` or `update_current_contract(ContractExecutable::ExternalRef(..))`; owner contracts calling `env.executable_refs().set(tag, wasm_hash)`; in an owner contract, any `persistent().set(&key, ..)` where `key` is a caller-supplied `Val` (or an enum carrying one); custom accounts whose `__check_auth` allowlists deployments by WASM hash. Why: one `executable_refs().set` switches the code of every contract using that tag at its next invocation, and the entry can never be removed. The entries live in the owner's persistent storage under the protocol `ExecutableTag` key type; the SDK warns that callers can build such keys off-chain and pass them as a `Val`, which collides if used as a storage key (the value must be an uploaded WASM hash, and anyone can upload one). Since SDK 28 `__check_auth` also sees `ContractExecutable::ExternalRef` in deploy contexts: an allowlisted ExternalRef deploy can change code later.
- **How to confirm**: upload Evil WASM, call the owner's generic storage setter with an `ExecutableTag`-typed key and the Evil hash, invoke a dependent contract, observe Evil code running. For the trust case, resolve each dependency's `Address::executable()` and audit the owner's admin path.
- **False positives**: the owner never writes caller-supplied `Val` keys, `executable_refs().set` is gated like `upgrade`, and the owner's admin is in the documented trust model.
- **Fix**: treat the owner as part of every dependent contract's trusted code; gate `executable_refs().set` with admin + timelock; type all storage keys with a `#[contracttype] enum`; custom accounts reject `ExternalRef` unless the owner is allowlisted.
- **Source**: CAP-85 https://github.com/stellar/stellar-protocol/blob/master/core/cap-0085.md; stellar/rs-soroban-sdk@bd6cc60f soroban-sdk/src/executable_refs.rs (module docs), deploy.rs `update_current_contract`, _migrating.rs v27→v28 items 4 and 6

### SOR-67 Security macros do less than they appear to · default P1 (P2 when the guarded function moves no value)
- **What to look for**: `#[has_role(caller, "minter")]` without `caller.require_auth()` (it checks membership only; `#[only_role]` also authenticates); stacked attribute macros where one drops the attributes after it (`#[when_paused] #[only_owner]` losing the owner check); macros that accept and ignore an argument; macros that identify the `Env` parameter by type name only (bypassed by a type alias); framework `#[contractimpl]` wrappers that auto-extend only the instance TTL while persistent config keys archive; a manual `require_auth` added inside a macro that already calls it (duplicate auth for one address in one frame fails, so the function is bricked).
- **How to confirm**: `cargo expand` the contract and read the generated body of each guarded entry point; in a test, call it from a role holder without `mock_auths` (should fail) and from a non-holder.
- **False positives**: the expanded code contains the expected `require_auth` and checks, in the expected order.
- **Fix**: prefer macros that authenticate (`#[only_role]`, `#[only_owner]`); pin and audit the macro crate version; put critical checks in plain code where the order is visible; extend persistent config TTLs explicitly (SOR-22).
- **Source**: OpenZeppelin stellar-contracts audits 0.1.0-RC H-01, v0.3.0-rc.2 H-01 and L-02 https://github.com/OpenZeppelin/stellar-contracts/tree/main/audits; LayerZero Stellar endpoint Code4rena L-04 https://code4rena.com/reports/2026-04-layerzero-stellar-endpoint

### SOR-68 Inherent and trait functions with the same name in `#[contractimpl]`: the export calls the inherent one (GHSA-4chv) · default P0
- **What to look for**: `#[contractimpl] impl SomeTrait for MyContract { fn f(..) }` together with a plain `impl MyContract { fn f(..) }` (no `#[contractimpl]`) using the same name, on soroban-sdk ≤ 22.0.9, 23.0.0–23.5.1 or 25.0.0–25.1.0. The generated export calls `MyContract::f`, which Rust resolves to the inherent function, so auth checks in the trait version are skipped. Common with OZ `#[contracttrait]` / `#[default_impl]` traits plus internal helpers named like trait methods.
- **How to confirm**: check the `soroban-sdk-macros` version in `Cargo.lock`; list inherent functions sharing a name with any trait function in a `#[contractimpl]` block; call the exported function from an unauthorized address in a test.
- **False positives**: patched SDK (22.0.10, 23.5.2, 25.1.1 or later); no name overlap.
- **Fix**: upgrade the SDK; rename inherent helpers so no name overlaps a trait method.
- **Source**: GHSA-4chv-4c6w-w254 https://github.com/stellar/rs-soroban-sdk/security/advisories/GHSA-4chv-4c6w-w254

### SOR-89 Role and membership lifecycle: no revoke path, revoked roles still pass, counters moved by no-op toggles · default P1 (P0 when a revoked or unrevokable role can move funds, mint or upgrade)
- **What to look for**: for every role, admin set, signer set, whitelist or membership map, list the grant path and the revoke path, then check each against the guard that reads it.
  - **No revoke**: `add_admin` / `grant_*` exists but nothing removes or demotes an entry, so a leaked key or departed operator keeps the role for the life of the contract (upgrade is the only remedy).
  - **Presence checked, value ignored**: roles kept as `Map<Address, bool>` or a `DataKey::Admin(addr) -> bool` entry, revoked by writing `false`, while the guard tests `has(&key)`, `get(..).is_some()` or `contains_key`. The revoked address still passes every admin check.
  - **Counters out of step with the set**: `set_admin(addr, false)` on an address that is not in the set inserts it and decrements `admin_count`; enabling an already enabled entry increments again. Once the counter drifts, a `count > 1` / quorum assertion blocks every later revoke, and a hostile admin can use this to make itself irremovable.
- **How to confirm**: in a test, grant then revoke, and call every guarded function as the revoked address; call the toggle with an absent address and with the current value, then read the counter and try a legitimate revoke; for each role ask "how is a compromised holder removed?".
- **False positives**: revocation removes the key (`remove`) and the guard reads the value (`get(..).unwrap_or(false)`); counters are derived from the set length, or change only on a real `false -> true` / `true -> false` transition; a role that is deliberately permanent (immutable issuer) is documented in the trust model.
- **Fix**: one `is_admin(env, addr) -> bool { storage.get(&DataKey::Admin(addr)).unwrap_or(false) }` helper used by every guard; revoke with `remove`; `let was = is_admin(..); if was == enabled { return; }` before touching counters; enforce the minimum-admins check after the transition, not on raw input; or use OZ `access_control` (`grant_role` / `revoke_role` / `renounce_role`). General role-chain issues: W3-03 "Roles can escalate themselves / role admin chain too broad".
- **Source**: TokenOps vesting Runtime Verification 2025-03 A2, A3 https://d3qv7503rlaw88.cloudfront.net/uploads/Token_Ops_47d2e960c9.pdf; Verseprop Veridise 2025-12 V-VSPR-VUL-001 https://veridise.com/wp-content/uploads/2026/02/VAR-TheBrookesProject-20251013-Verseprop-V2.pdf; principle: sec-web3-common W3-117
