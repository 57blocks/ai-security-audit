---
name: sec-web3-move
description: >-
  Security checklist for Move smart contracts (Sui, Aptos and Initia). Triggers when the project contains Move.toml or sources/**/*.move: capabilities and abilities (copy/drop/store/key), object ownership and shared objects, visibility (public/public(package)/friend/entry), init/OTW, Coin/Balance/TreasuryCap, Aptos signer/SignerCapability/ConstructorRef, Fungible Asset and dispatchable hooks, randomness, upgrade policy and version gating, oracles, flash-loan hot potato, PTB composition attacks.
globs: ["**/Move.toml", "**/sources/**/*.move"]
user-invocable: false
---

# sec-web3-move · Sui / Aptos Move contract security

## Scope

Writing and auditing Sui Move and Aptos Move contracts. Chain detection: `Move.toml` depends on `Sui`/`MystenLabs/sui`, or `sui::object::UID` / `TxContext` appears → **[Sui]**; depends on `AptosFramework`, or `&signer`, `acquires`, `move_to`, `aptos_framework::` appear → **[Aptos]**. Items tagged **[General]** apply to both chains. Depends on `InitiaStdlib` / `initia_std::` appears → **Initia Move**: review with the [Aptos] + [General] items, and also read "Initia differences" below.

## Read first

- **Read `sec-web3-common` first** ([../sec-web3-common/SKILL.md](../sec-web3-common/SKILL.md)): access control W3-01~06, oracles W3-11~16, precision W3-17~21, accounting W3-22~27, MEV/slippage W3-33~37, DoS W3-38~42, centralization W3-46~48. This pack covers only what is Move-specific.
- Severity follows [severity.md](../sec-core/severity.md); P0/P1 must include `file:line` + exploit path + impact.
- PoC template: [refs/poc-guide.md](refs/poc-guide.md)

## Attacker model and platform guarantees

**Assume the attacker controls**: every argument of any `public`/`entry` function; **[Sui]** chaining your `public` functions in a PTB in any order, passing any object they own or any shared object, taking every return value, and aborting the whole transaction after seeing intermediate results; **[Aptos]** publishing their own module that calls your `public` functions, passing any `Object<T>`, composing calls in a script; creating their own objects of the same type (if a constructor is reachable) and tokens/metadata with the same name; transaction ordering and gas limits.

**Already excluded by the platform — do not report**:

| Do not report | Why | But still check |
|---|---|---|
| Resource duplicated / created from nothing / double-spent | Linear types: without `copy` it cannot be copied, without `drop` it cannot be discarded | `copy`/`drop` added to a value type (MOV-02, MOV-29) |
| Silent integer overflow | `+ - *` overflow, underflow and division by zero abort; out-of-range downcasts with Move `as` also abort | `<<` overflow **does not abort** (MOV-28); triggerable aborts as DoS (MOV-36) |
| EVM-style reentrancy, `delegatecall`, storage slot collisions | No dynamic dispatch (Sui); Aptos dispatchable FA native dispatch locks "modules already on the call stack" | **[Aptos]** function-value (closure) callbacks **can** reenter (MOV-32) |
| Transaction signature replay | Chain-level sequence numbers / transaction digest dedup | Contract-implemented signature verification (W3-28~31) |
| Partial state writes | When a transaction (including a whole PTB / script) aborts, everything is rolled back | Intermediate state between two transactions (MOV-46 upgrades, MOV-42 front-running) |
| `tx.origin` phishing | Does not exist; Sui `ctx.sender()` is the transaction signer | Authorizing only by `sender()` makes it non-composable (design issue, not a vulnerability) |
| Reading a missing global resource returns zero | **[Aptos]** `borrow_global` aborts if missing; **[Sui]** missing dynamic field aborts | Whether an attacker can cause the missing-value abort (MOV-21, MOV-36) |

**Core mental model**: on Sui, "holding the object = permission", and anyone can pass a shared object as `&mut`; on Aptos, "`&signer` = account permission", and anyone can pass an `Object<T>`. So the vast majority of P0s are: **leaked permission objects / overly broad abilities / no check of the identity and owner of passed-in objects**.

## Initia differences

Initia's MoveVM is derived from Aptos Move (`initia_std` corresponds to `aptos_framework` / `aptos_std`: signer, `Object<T>`, Fungible Asset, `primary_fungible_store`), so the [Aptos] and [General] items above apply too. Framework semantics follow the `initia-labs/movevm` / `move-natives` source pinned by the project; do not rely on Aptos memory. Key differences:

- **Deferred Cosmos message execution**: `cosmos::move_execute`, `cosmos::stargate`, `cosmos::delegate`, etc. only enqueue a message, which executes after the current Move call returns. State modified after enqueuing within the same entry function is visible to the queued callback; how callback failure is handled (full rollback or only recording failure) must be confirmed per API used. Similar to the Sui PTB call-order issue (MOV-43).
- **Staking goes through Cosmos modules**: delegate / undelegate / redelegate are sent to mstaking via Cosmos messages, and delegated amounts and rewards are read via stargate queries. **Slashing can only be observed from live delegation queries**; protocol-maintained accumulators such as `staked_amounts` and `pool.amount` do not decrease on slashing. Accumulator used in pricing, minting, redemption, or as the amount in undelegate / redelegate messages → candidate issue; redemption amount fixed at request time and not recomputed from the live value at claim → slashing losses are borne by later exiters. "Slashing risk handled" in the README is not evidence; find the code line that reads the live query.
- **`table::iter` direction**: `order` parameter 1 = ascending, 2 = descending; for "first record ≥ h" lookups, check the direction and start/end bounds.
- **Constraints of dependency modules**: when the protocol uses a shared proxy account (StakePool / vault object) to call a downstream function limited to "once per block / per account" (e.g. a reentrancy lock keyed by block height), the second user's operation in the same block reverts. Read the assert / abort conditions of out-of-scope modules being called.
- **Tools**: `initiad move build` / `initiad move test` (see tools.yaml `initiad`); if not installed, record `skipped`, fall back to static review, and cap P0/P1 confidence at `likely`.

## Checklist

### 1. Abilities and capabilities

### MOV-01 [General] Privileged entry point lacks authorization · default P0
- **What to look for**: **[Sui]** a `public`/`entry` function taking `&mut SharedObj` (mint, withdraw, set_fee, pause, change owner, change deny list) with neither a `&XxxCap` parameter nor a `ctx.sender()` comparison; **[Aptos]** takes `&signer` but does not compare it with the stored admin or `@pkg_addr` — receiving `&signer` only proves "the caller is some account".
- **How to confirm**: list every entry point that modifies shared/global state and ask "what happens if an unknown address calls it directly"; checks elsewhere in the module do not compensate for one missing in this function.
- **False positives**: comments and design explicitly make it permissionless (e.g. `crank`/liquidation callable by anyone) and it cannot be used for profit.
- **Fix**:
  ```move
  public fun set_fee(_: &AdminCap, cfg: &mut Config, bps: u64) { assert!(bps <= MAX_BPS, EBps); cfg.fee_bps = bps; } // Sui
  public entry fun set_fee(admin: &signer, bps: u64) acquires Config { assert!(signer::address_of(admin) == borrow_global<Config>(@pkg).admin, ENotAdmin); /* ... */ } // Aptos
  ```
- **Source**: MystenLabs/sui@4f46db79 sui-move-security-review/access-control.md SM-A2; aptos-labs/aptos-docs@07181b6c move-security-guidelines.mdx §Global Storage Access Control; corresponds to W3-01

### MOV-02 [General] Permission or value type has `copy` / `drop` · default P0
- **What to look for**: `AdminCap`, `TreasuryCap` wrappers, `MintCap`, `Ticket`, `Receipt`, token/share structs declaring `copy` (permission can be copied / unbacked minting) or `drop` (can be silently discarded: debt receipts, liability records, the only admin lost). Judge by role, not name: any struct used as "proof" or "value" counts.
- **How to confirm**: `grep -nE 'struct\s+\w+.*has[^{]*\b(copy|drop)\b'`, then judge for each type whether it carries permission or value.
- **False positives**: event structs (should be `copy, drop`), pure config/read-view types.
- **Fix**: `public struct AdminCap has key { id: UID }` (Sui); for `struct MintCap has key, store {}` also evaluate `store` (MOV-03).
- **Source**: sui-move-security-review/access-control.md SM-A1, abilities-and-types.md SM-B1; aptos-docs@07181b6c move-security-guidelines.mdx §Move Abilities

### MOV-03 [Sui] `store` lets permission/soulbound objects be freely transferred, shared, frozen · default P1
- **What to look for**: Caps, soulbound (SBT), lockup/escrow objects with `key + store`. `store` lets any module call `transfer::public_transfer` / `public_share_object` / `public_freeze_object` / `public_receive` on it, bypassing this module's custom transfer rules; and `store` cannot be removed in an upgrade once published.
- **How to confirm**: is the object intended to be "non-transferable" or "transferable only via this module"? If it has `store`, a direct `public_transfer` in a PTB breaks the invariant.
- **False positives**: assets that genuinely need to be listed on marketplaces, put in a Kiosk, or wrapped by other protocols.
- **Fix**: remove `store`; implement a checked transfer function in the module using `transfer::transfer`.
- **Source**: sui-move-security-review/abilities-and-types.md SM-B2; Sui lint `freezing_capability`, `share_owned`

### MOV-04 [Sui] Capability not bound to the object it governs · default P0
- **What to look for**: `PoolCap`/`VaultOwnerCap` does not store the `ID` of the governed object, or stores it but functions do not compare it, so whoever holds a Cap for their own pool can operate on someone else's pool.
- **How to confirm**: every "`&Cap` + target object" function must have `cap.pool_id == object::id(pool)`.
- **False positives**: a globally unique singleton (confirm there really is only one instance and no more can be created).
- **Fix**:
  ```move
  public fun withdraw(cap: &PoolCap, pool: &mut Pool, amt: u64, ctx: &mut TxContext): Coin<SUI> {
      assert!(cap.pool_id == object::id(pool), EWrongPool);
      coin::take(&mut pool.reserve, amt, ctx)
  }
  ```
- **Source**: sui-move-security-review/access-control.md SM-A3; MystenLabs/sui-docs@1c8d524f security/best-practices.mdx "Validate capability and object relationships"

### MOV-05 [General] Forgeable witness / authorization type · default P0
- **What to look for**: a function uses an instance of `W: drop` as proof of authorization, but `W` is `public struct W has drop {}` (anyone can construct it), or the generic `<W: drop>` is chosen by the caller; malformed OTW struct (name is not the module name in uppercase, has fields, has abilities other than `drop`, obtainable outside `init`).
- **How to confirm**: can an attacker module construct a value of this type and pass the check?
- **False positives**: in Move 2024 struct fields are module-private by default and only the declaring module can pack — confirm packing happens only inside this module and no constructor is exposed.
- **Fix**: construct witnesses only in this module; when "one-time" is needed use an OTW and `assert!(sui::types::is_one_time_witness(&otw), ENotOTW)`; for generic authorization use `type_name::get<W>() == expected` or a fixed type.
- **Source**: sui-move-security-review/access-control.md SM-A5, init-otw-upgrades.md SM-H1

### MOV-06 [Sui] Cap misrouting: `init` or a factory function gives the permission object to the wrong party · default P0
- **What to look for**: `init` sends `AdminCap`/`TreasuryCap`/`UpgradeCap` to a constant address, `@0x0`, or a caller-supplied address, or calls `share_object` and then offers ungated mutators; a public `new_pool()` returns / transfers out a Cap with global permissions (it should only grant permission over this pool); `TreasuryCap` wrapped in a shared object but exposing an ungated `mint`.
- **How to confirm**: trace each Cap from creation to its final holder; it holds if any unauthorized path can obtain a global Cap.
- **False positives**: Cap sent to `ctx.sender()` (the publisher) and the deployment script then moves it to a multisig.
- **Fix**: `transfer::transfer(AdminCap { id: object::new(ctx) }, ctx.sender());`; factory functions return only a local Cap bound to the new object's ID.
- **Source**: sui-move-security-review/init-otw-upgrades.md SM-H2, access-control.md SM-G1-custody, arithmetic-and-coins.md SM-G1

### MOV-07 [General] One-step permission transfer, no revocation path · default P2
- **What to look for**: `public_transfer(admin_cap, new_admin)` or `config.admin = new_admin` done in one step; a leaked Cap cannot be invalidated (no registry, no version/epoch field).
- **How to confirm**: can you recover after a typo in the address or a leaked key?
- **False positives**: Cap held by a multisig with a documented emergency procedure.
- **Fix**: two-step `propose`/`accept` (`accept` checks `ctx.sender() == pending`); privileged functions check `cap.epoch == registry.cap_epoch`, incremented on rotation.
- **Source**: sui-move-security-review/access-control.md SM-A4; sui-docs@1c8d524f security/best-practices.mdx "Include a revocation path"; corresponds to W3-04

### MOV-08 [General] Overly broad visibility / leaking `&mut` · default P0
- **What to look for**: internal functions meant to be called only by this package (accounting, mint core, `set_balance`) written as `public`, callable by any external package; they should be private, `public(package)` (Sui / Aptos Move 2), or `public(friend)` (Aptos). `public fun xxx_mut(..): &mut Field` hands invariant-carrying fields (balances, supply, config) to outsiders. **[Aptos]** `#[view]` functions can be called indirectly by other modules; do not assume they are read-only.
- **How to confirm**: list all `public` functions and ask for each "what invariant breaks if an external package calls it directly"; note that **[Sui]** `public` function signatures cannot be changed or removed in upgrades (only the body), so a wrong visibility choice is hard to take back.
- **False positives**: pure getters returning immutable references or copied values.
- **Fix**: `public(package) fun credit(..)`; remove `_mut` getters and replace them with dedicated checked mutators.
- **Source**: aptos-docs@07181b6c move-security-guidelines.mdx §Function visibility; sui-move-security-review/composability-and-ptb.md SM-J2

### MOV-09 [General] Test helpers shipped in published bytecode · default P0
- **What to look for**: `init_for_testing`, `mint_for_testing`, `set_price_for_testing`, debug setters that are `public`/`entry` without `#[test_only]` (or with the annotation only on the `use`).
- **How to confirm**: after `sui move build` / `aptos move compile`, search the bytecode for the function name; or simply call it as an ordinary account.
- **False positives**: the function body has full authorization and it really is a production feature.
- **Fix**: `#[test_only] public fun init_for_testing(ctx: &mut TxContext) { init(ctx) }`
- **Source**: sui-move-security-review/test-and-offchain.md SM-M1

### 2. Aptos signer, Refs and global storage

### MOV-10 [Aptos] Handing `&signer` to untrusted code · default P1
- **What to look for**: passing a user's or the protocol's `&signer` to a user-specified module, function value (closure), or upgradeable third-party package; receiving `&signer` in a `public fun` and passing it on externally — the callee can do anything as that account (move out FA, publish modules).
- **How to confirm**: trace the downstream calls of each `&signer`; is the target fixed, trusted and non-upgradeable?
- **False positives**: passed only to fixed functions inside `aptos_framework`.
- **Fix**: pass only minimally privileged values (e.g. an already-extracted `FungibleAsset`), not the signer; when it must be passed, the target module is fixed and version-pinned.
- **Source**: aptos-docs@07181b6c move-security-guidelines.mdx §Mutable References / §Function Values (generalization of the trust-boundary principle)

### MOV-11 [Aptos] `SignerCapability` / `ExtendRef` leak · default P0
- **What to look for**: a resource account's `SignerCapability` or an object's `ExtendRef` returned by a `public fun`, lent out via `&SignerCapability`, stored in an extractable struct with `copy`/`store`, or `public fun get_signer(): signer { account::create_signer_with_capability(..) }` without authentication. Getting it = getting the protocol's treasury account.
- **How to confirm**: search for `create_signer_with_capability` and `generate_signer_for_extending`; confirm every call path has an admin check and the result does not escape.
- **False positives**: signer generated only inside a private function and used immediately.
- **Fix**:
  ```move
  fun vault_signer(): signer acquires Vault { account::create_signer_with_capability(&borrow_global<Vault>(@pkg).cap) } // private
  ```
- **Source**: aptos-docs@07181b6c resource-accounts.mdx; move-security-guidelines.mdx §ConstructorRef leak (same principle)

### MOV-12 [Aptos] `ConstructorRef` / `TransferRef` / `MintRef` / `BurnRef` leak · default P0
- **What to look for**: `public fun mint(..): ConstructorRef` hands the constructor ref to the caller — it can generate a `TransferRef` (transfer back after selling), use `object::generate_signer` to `move_to` resources into the object, or generate a `MintRef` (unlimited FA minting); `MintRef`/`TransferRef`/`BurnRef` stored where it can be lent out externally.
- **How to confirm**: every path that returns or stores a Ref; a `TransferRef` holder can bypass `ungated_transfer` and freezing.
- **False positives**: Ref stored in a module-private resource and used only through authenticated functions.
- **Fix**: extract the required Refs at creation and store them in a private resource; functions return `Object<T>` rather than `ConstructorRef`.
- **Source**: aptos-docs@07181b6c move-security-guidelines.mdx §ConstructorRef leak

### MOV-13 [Aptos] `Object<T>` owner not verified · default P0
- **What to look for**: `entry fun use(user: &signer, obj: Object<Subscription>)` reads `obj`'s resources directly without checking `object::owner(obj) == signer::address_of(user)`; anyone can pass in someone else's object (subscription, position, NFT, FungibleStore).
- **How to confirm**: the attacker passes the victim's object address and checks whether they can consume its entitlements or funds.
- **False positives**: the object is public by design (e.g. pool metadata).
- **Fix**: `assert!(object::owner(obj) == signer::address_of(user), ENotOwner);` (for nested ownership use `object::is_owner` / `owns`)
- **Source**: aptos-docs@07181b6c move-security-guidelines.mdx §Object Ownership Check

### MOV-14 [Aptos] Global storage read/written at a caller-supplied address · default P0
- **What to look for**: `addr` in `borrow_global_mut<Position>(user_addr)` or `move_from<T>(addr)` comes from a parameter instead of `signer::address_of(s)`; delete/modify functions take a resource by value without verifying its origin.
- **How to confirm**: can you modify/extract someone else's resource by calling with their address?
- **False positives**: operations that only increase the other party's balance (deposit on behalf).
- **Fix**: `let pos = borrow_global_mut<Position>(signer::address_of(user));`
- **Source**: aptos-docs@07181b6c move-security-guidelines.mdx §Global Storage Access Control

### MOV-15 [Aptos] Explicit `initialize` can be front-run or called twice; resource account address squatted · default P0
- **What to look for**: `init_module` is officially marked deprecated, and new code uses an `entry fun initialize` called separately after publishing — missing either the `signer::address_of(s) == @pkg` or the `!exists<Config>(@pkg)` check lets anyone initialize first or re-initialize; dependent functions do not assert "initialized". If the resource account seed is predictable, the address can be squatted.
- **How to confirm**: call `initialize` as a non-publisher; call it again after initialization.
- **False positives**: still using `init_module` (runs once automatically at publish; but it does **not** run again on upgrade, so new state needs a separate migration).
- **Fix**:
  ```move
  entry fun initialize(p: &signer) {
      assert!(signer::address_of(p) == @pkg, ENotAuthorized);
      assert!(!exists<Config>(@pkg), EAlreadyInit);
      move_to(p, Config { /* ... */ });
  }
  ```
- **Source**: aptos-docs@07181b6c modules-on-aptos.mdx (`init_module` deprecated / explicit initialize); resource-accounts.mdx; corresponds to W3-07/08

### 3. Objects, types and storage

### MOV-16 [Sui] Type confusion: trusting a non-canonical object instance · default P0
- **What to look for**: a function takes `&Pool` / `&Oracle` / `&Registry` and reads its reserves, price or permissions without verifying it is "the" canonical instance. If the type can be constructed by others (public constructor, leaked test function, factory), the attacker can pass a self-made fake object.
- **How to confirm**: can you create an object of the same type and make it pass the price/solvency check?
- **False positives**: the type can only be created once in `init` (singleton) with no other construction path.
- **Fix**: `assert!(registry.pools.contains(object::id(pool)), EUnknownPool);` or store the expected ID and compare.
- **Source**: sui-move-security-review/abilities-and-types.md SM-B4

### MOV-17 [General] Unconstrained generic type parameter · default P0
- **What to look for**: `deposit<T>(pool: &mut Pool<USDC>, c: Coin<T>)` credits the USDC balance by `coin::value`; flash-loan `repay<T>(r: Receipt, c: Coin<T>)` does not check the coin type (`Receipt` lacks `phantom T`); in Aptos the generic `CoinType` is not compared with the stored expected type. Even for a mere "deposit", an unsupported `T` leaves orphaned `BalanceStore` / dynamic fields and unrecoverable funds; do not dismiss it as "anyone can deposit, harmless".
- **How to confirm**: call with a self-issued junk coin and see whether it is accounted as the real coin.
- **False positives**: the generic is tied to the object's type parameter (`Pool<T>` + `Coin<T>`), so the type system guarantees consistency.
- **Fix**: `public fun repay<T>(pool: &mut Pool<T>, r: Receipt<T>, c: Coin<T>)`; at runtime `assert!(type_name::get<T>() == pool.coin_type, EType)`.
- **Source**: aptos-docs@07181b6c move-security-guidelines.mdx §Generics type check; sui-move-security-review/abilities-and-types.md SM-B5

### MOV-18 [Sui] Wrong share/freeze decision and ungated by-value shared objects · default P1
- **What to look for**: an object that should have a single owner is `share_object`ed (irreversible; from then on anyone can pass it as `&mut`); `freeze_object` freezes an object that contains a Cap or needs updates; `public fun destroy(obj: SharedThing)` takes a shared object by value and deletes it without authorization.
- **How to confirm**: list all `share_object` / `freeze_object` / by-value shared object parameters.
- **False positives**: designed as a global pool/registry, and every mutator has its own authorization (MOV-01).
- **Fix**: use owned objects + Cap; gate functions that delete shared objects with a Cap and clean up dynamic fields first (MOV-20).
- **Source**: sui-move-security-review/object-lifecycle.md SM-C2, SM-C3; Sui lint `share_owned`, `freeze_wrapped`, `freezing_capability`

### MOV-19 [Sui] Assets sent to the wrong address or transferred out inside a composable function · default P1
- **What to look for**: a `public fun` creates an asset and internally calls `transfer::public_transfer(x, ctx.sender())` (the caller cannot keep using it in the PTB, and sponsored/proxy scenarios send it to the wrong party); transfer to a caller-supplied `recipient` without checks; sending an object to another object's ID address while the receiving module implements no `receive` path → permanently locked; sending to `@0x0`.
- **How to confirm**: the source of the destination address of each `transfer::*`; when an object is the recipient, is there `Receiving<T>` handling?
- **False positives**: an `entry` finalizer transferring the result to the sender is common (Sui lint `self_transfer` flags it).
- **Fix**: `public fun` returns the asset so the caller decides where it goes; before transferring to an object address, confirm the target module has a checked `receive`.
- **Source**: sui-move-security-review/composability-and-ptb.md SM-J2; sui-docs@1c8d524f security/best-practices.mdx "Verify recipient addresses carefully"; Sui lint `self_transfer`

### MOV-20 [Sui] Dynamic fields or wrapped objects orphaned when deleting/unpacking the parent · default P0
- **What to look for**: `object::delete(id)` or by-value unpacking without first removing all `dynamic_field` / `dynamic_object_field` entries or calling `destroy_empty` on `Table`/`Bag`; assets wrapped inside other objects disappear with the parent or become unrecoverable.
- **How to confirm**: before every delete / unpack path, are children cleared on the same path? Where do funds go after deleting a collection holding balances?
- **False positives**: the collection is asserted empty before deletion (`table::destroy_empty` aborts on non-empty).
- **Fix**: first `dynamic_field::remove` / `bag::remove` all children and return them to users, then `table::destroy_empty(t); object::delete(id);`
- **Source**: sui-move-security-review/object-lifecycle.md SM-C1

### MOV-21 [Sui] User-controlled dynamic field keys, missing existence checks · default P1
- **What to look for**: the key in `dynamic_field::add(&mut uid, user_key, v)` comes from the user without a namespace — others' slots can be squatted (a duplicate add aborts → blocks the victim) or overwritten; no `exists_`/`contains` check before `borrow`/`remove`, so an attacker can make "field missing" abort others' transactions; `derived_object` addresses are predictable and assets can be sent there in advance.
- **How to confirm**: can you write with someone else's key first? Can you make a key entry point abort permanently due to a missing field?
- **False positives**: key derived from `ctx.sender()` or an object ID.
- **Fix**: key as a `(sender, nonce)` or object `ID` combination; before access, `if (!df::exists_(&uid, k)) return/abort(named error)`.
- **Source**: sui-move-security-review/dynamic-fields.md SM-E1, SM-E4

### MOV-22 [Sui] `Receiving<T>` without checking origin and type · default P2
- **What to look for**: when an object acts as an "inbox", `transfer::receive` accepts any object sent to it without checking type/sender; lots of junk objects pollute or confuse business logic.
- **How to confirm**: send arbitrary objects to the parent object's address and see whether they are treated as valid input.
- **False positives**: only a specific type is received and each one is checked.
- **Fix**: fix the type parameter of `receive` to the business type and check fields inside the object (source pool ID, etc.).
- **Source**: sui-move-security-review/object-lifecycle.md SM-C4

### MOV-23 [Aptos] Multiple resources in the same object account get transferred together · default P1
- **What to look for**: two logically independent assets (e.g. `Monkey` and `Toad`) stored at the same object address via the same `ConstructorRef`; `object::transfer` acts on `ObjectCore`, so transferring one moves every resource at that address.
- **How to confirm**: check whether each `move_to(&obj_signer, ..)` shares the same object.
- **False positives**: resource group members that are meant to live and die together (e.g. a Token + its properties).
- **Fix**: create each independent asset with its own `object::create_object(..)`.
- **Source**: aptos-docs@07181b6c move-security-guidelines.mdx §Object Accounts

### MOV-24 [General] Name/symbol concatenation used as an asset or pool identifier · default P1
- **What to look for**: pool seeds, sort keys or allowlist keys built by concatenating `symbol`, `name` or `type_name` strings — anyone can create fake FA metadata with the same symbol, or exploit concatenation ambiguity (`"AB"+"C"` vs `"A"+"BC"`) to cause collisions.
- **How to confirm**: can you construct a different set of assets yielding the same seed, to create the pool first or confuse pools?
- **False positives**: only `object::object_address(metadata)` / fully qualified `type_name` with separators are used.
- **Fix**: seed = `bcs::to_bytes(&object::object_address(&a))` + separator + second address, sorted by address.
- **Source**: aptos-docs@07181b6c move-security-guidelines.mdx §Token Identifier Collision

### MOV-25 [General] Object's own state not checked before privileged release/state change · default P1
- **What to look for**: functions for releasing escrow, redeeming at maturity, liquidating, closing positions, claiming rewards, etc. do not assert the object's state (`unlocked`, `expiry < now`, `repaid`, `!claimed`, `finalized`), so they can run in forbidden states.
- **How to confirm**: call directly when the state condition is not met.
- **False positives**: typestate machine guarantees it (different states are different types).
- **Fix**: `assert!(item.unlocked, ELocked); transfer::transfer(item, to);`
- **Source**: sui-move-security-review/access-control.md SM-A6; corresponds to W3-25

### MOV-52 [General] Public getter takes a reference the caller cannot obtain · default P3
- **What to look for**: `public fun f(x: &Inner)`, where `Inner` only lives in a Table / dynamic field / private field and the module has no public function returning `&Inner` or `Inner` — external callers can never obtain the argument, the getter is useless, and integrators that rely on it (frontends, other contracts) have to guess the state.
- **How to confirm**: for each public getter taking a reference parameter, search for a public function returning that type (`&Inner` / `Inner`); if there is none, it is uncallable.
- **False positives**: intended for in-package use only (`public(package)` / `friend`); or a `borrow_xxx(&Outer, key): &Inner` already exists.
- **Fix**: change to `public fun f(mgmt: &Mgmt, user: address): u64` that looks up the table internally; or add a read-only `borrow_inner`.
- **Source**: bench sui-1 L-05

### 4. Funds and assets

### MOV-26 [Sui] Improper control of mint/burn and DenyCap · default P0
- **What to look for**: `coin::mint` / `coin::burn` reachable from an unauthorized path (`TreasuryCap` wrapped in a shared object with an ungated mint); `TreasuryCap`/`MetadataCap`/`DenyCapV2` in a single hot wallet; a custom blocklist that is only written and never read in the transfer path.
- **How to confirm**: trace backwards from each `coin::mint` to where `TreasuryCap` comes from and how it is gated.
- **False positives**: fixed supply: `TreasuryCap` destroyed or frozen after issuance (and confirm there is no other mint path).
- **Fix**: mint functions require `&MinterCap` and enforce a cap; give `TreasuryCap` to a multisig; for blocklist checks see MOV-50: check both sender and receiver, and re-check at claim time for two-step exits.
- **Source**: sui-move-security-review/arithmetic-and-coins.md SM-G1, SM-G2; sui-docs@1c8d524f security/best-practices.mdx "Protect TreasuryCap"; corresponds to W3-46

### MOV-27 [General] Rounding direction and small amounts rounding to 0 · default P1
- **What to look for**: `fee = size * FEE_BPS / 10000` is 0 for small orders (split orders to avoid fees); share calculation `amount * supply / total` rounds down in the direction unfavorable to the protocol (withdrawals should round up, deposits down); divide before multiply; zero values and dust in `coin::split` / `balance::split` not handled; when the invariant function contains truncating division internally (e.g. a stable curve's `lp_value`), `assert!(after >= before)` allows value outflow masked by truncation, and the attacker accumulates extraction by repeatedly swapping minimal units.
- **How to confirm**: compute with 1, boundary values, `10000/FEE_BPS - 1`; can a round trip (deposit → withdraw) net a profit? For invariant checks, swap minimal units repeatedly and see whether the pool's real value drops while `after == before`.
- **Severity**: grade by the **worst reachable state** (new pool, small reserves, high-/low-decimal coin combinations), not a typical pool. If in that state the pre-check value (e.g. `before`) truncates to 0, or ≥ 1 minimal unit can be taken per call and repeated indefinitely, so that any swap passes the check → rate P0 / P1 by the consequence in that state; downgrade to P2 only if a PoC proves that in the worst state "leak per call × repeatable times" is still below gas cost, and state this in severityRationale.
- **False positives**: rounding error absorbed by the protocol and a minimum order size exists.
- **Fix**: `assert!(fee > 0 || size == 0, EFeeZero)` or set `MIN_ORDER`; use `mul_div_up` for the side charged to the user; `assert!(amount > 0, EZero)`; for invariants with truncation, compute `after` rounded down and `before` rounded up (or charge at least one unit of fee per swap) and keep `>=`; a bare strict `after > before` rejects legitimate swaps that preserve the invariant exactly.
- **Source**: aptos-docs@07181b6c move-security-guidelines.mdx §Division Precision; sui-move-security-review/arithmetic-and-coins.md SM-F2; corresponds to W3-17~19; bench aptos-1 OS-PLS-ADV-01 (rated one level too low when graded on a typical pool)

### MOV-28 [General] Non-aborting bit operations and narrow-type intermediates · default P1
- **What to look for**: `<<` overflow **does not abort**; the result is truncated (especially when shifts implement multiplication by 2^n or fixed-point math); `(a * b) / c` overflowing a `u64` intermediate makes normal large transactions abort (DoS); manual truncation with `& 0xFFFF` masks; `u128` price `as u64` (aborts when out of range → the whole market halts at extreme prices).
- **How to confirm**: boundary-value unit tests; `aptos move lint` hints such as `aborting_overflow_checks`.
- **False positives**: `u128`/`u256` intermediates already used with a proven upper bound.
- **Fix**: widen intermediates to `u128`: `((a as u128) * (b as u128) / (c as u128) as u64)`; before shifting, `assert!(x <= (MAX >> n))`.
- **Source**: aptos-docs@07181b6c move-security-guidelines.mdx §Integer Considerations; **correction**: sui-move-security-review SM-F1 says `as` silently truncates; per Move semantics an out-of-range `as` aborts (see Known limitations in the README)

### MOV-29 [General] Flash-loan hot potato weakened or unbound · default P0
- **What to look for**: a `Receipt`/`FlashLoan`/`Borrow` receipt with any ability (`drop` allows not repaying; `store` lets it be stashed in an object and carried out of the transaction; `copy` allows reuse); the receipt does not record `pool_id` and coin type, so a receipt from pool A can be repaid at pool B; repayment checks only `>=` principal, excluding the fee; abilities added when wrapping `sui::borrow::Borrow`.
- **How to confirm**: drop the receipt after borrowing, or repay with another pool/another coin type.
- **False positives**: none.
- **Fix**:
  ```move
  public struct Receipt<phantom T> { pool_id: ID, owed: u64 } // zero abilities
  public fun repay<T>(pool: &mut Pool<T>, r: Receipt<T>, c: Coin<T>) {
      let Receipt { pool_id, owed } = r;
      assert!(pool_id == object::id(pool) && c.value() >= owed, ERepay);
      pool.reserve.join(c.into_balance());
  }
  ```
- **Source**: sui-move-security-review/composability-and-ptb.md SM-J1; aptos-docs@07181b6c move-security-guidelines.mdx §Generics type check, §Move Abilities

### MOV-30 [Aptos] Non-dispatch interfaces used with dispatchable FA · default P1
- **What to look for**: the protocol uses a secondary `FungibleStore` and calls `fungible_asset::withdraw` / `deposit` — this fails for assets with registered hooks (DoS); hook implementations call non-`_with_ref` interfaces or `primary_fungible_store` / `dispatchable_fungible_asset` functions; balance read with `fungible_asset::balance` while the asset registered a `derived_balance` hook.
- **How to confirm**: run the full deposit/withdraw flow with a test asset that has deposit/withdraw hooks.
- **False positives**: protocol allowlists assets and confirms they have no hooks.
- **Fix**: secondary stores always use `dispatchable_fungible_asset::withdraw/deposit`; inside hooks use only `fungible_asset::withdraw_with_ref/deposit_with_ref`.
- **Source**: aptos-docs@07181b6c fungible-asset.mdx §Dispatchable Fungible Asset

### MOV-31 [Aptos] Treating an arbitrary FA's dispatch hook as trusted code · default P1
- **What to look for**: when accepting arbitrary FAs (DEX, lending, vault), ignoring that the hook is arbitrary issuer code: it can abort at any time (freeze users / block liquidations), change the amount actually received (like fee-on-transfer), or return arbitrary values in `derived_balance`. Accounting by requested amount instead of balance delta.
- **How to confirm**: test deposit, liquidation and withdrawal with a hook asset that charges fees or aborts.
- **False positives**: native hook dispatch does not allow reentering modules already on the call stack, so do not report "hook reentrancy".
- **Fix**: allowlist assets, or account by `before/after` balance delta; critical paths (repayment, liquidation) have a fallback for hook failure.
- **Source**: aptos-docs@07181b6c fungible-asset.mdx, move-security-guidelines.mdx §Reentrancy; corresponds to W3-56, W3-41

### MOV-32 [Aptos] Function-value callbacks: reentrancy, TOCTOU, and `&mut` wholesale replacement · default P0
- **What to look for**: Move 2.2+ function values (`|x| ..`) supplied by the caller and invoked inside the module — **not** protected by the reentrancy lock; the callback can reenter other functions of this module (a reentered module cannot access its own resources, but values already moved out and local state not yet written back can still be exploited); a function value stored after validation and executed later (TOCTOU); passing `&mut FungibleAsset` to a callback, which `mem::swap`s it for a junk asset.
- **How to confirm**: find every place that invokes a caller-supplied function value or hands `&mut` to outside code; is there re-validation after the callback?
- **False positives**: function value comes from a constant in this module or a fixed trusted module.
- **Fix**: complete all state updates before the callback; re-validate metadata and amount after it (`assert!(fungible_asset::metadata_from_asset(&fa) == expected)`); do not hand `&mut` to untrusted code.
- **Source**: aptos-docs@07181b6c move-security-guidelines.mdx §Mutable References, §Function Values, §TOCTOU, §Arbitrary Function Value

### MOV-33 [Sui] Storing `Coin<T>` instead of `Balance<T>` in object fields · default P3
- **What to look for**: pool/vault fields of type `Coin<T>`: an extra object layer of overhead, and easy to misuse `public_transfer` to move it out wholesale.
- **How to confirm**: Sui lint `coin_field`.
- **False positives**: none.
- **Fix**: use `Balance<T>` fields, converting with `coin::into_balance` / `coin::take` on the way in and out.
- **Source**: MystenLabs/sui@4f46db79 move-compiler/src/sui_mode/linters/coin_field.rs

### MOV-50 [Sui] Inconsistent enforcement of compliance restrictions (DenyList v2 / custom blocklist) · default P2
- **What to look for**: in modules maintaining restricted / blacklist sets, whether every funds entry point (deposit / mint / withdraw / redeem / cooldown / unstake / claim / transfer wrappers) checks **sender, receiver, owner** consistently; whether two-step exits that claim after a queue / cooldown check again **at claim time**; `coin::deny_list_v2_add` restricts the address from using this coin as transaction **input** **immediately** (current epoch), but the **receive** restriction only takes effect from the **next epoch** — within the current epoch the blocked address can still receive transfers or be minted to (e.g. the protocol minting shares for it, sending redemption proceeds to it), so do not assume "blocked means it cannot receive"; whether "soft-restricted" addresses that are only barred from staking can transfer shares / receipts to a clean address to bypass it.
- **How to confirm**: build an "entry point × {sender, receiver, owner}" check matrix and look for gaps; construct two paths: "start cooldown → get blocked → claim to a new address" and "after `deny_list_v2_add`, **transfer to / mint for** it within the same epoch"; the matrix columns must also include "transfer or wrapping of shares / receipts", alongside sender / receiver / owner.
- **False positives**: protocol documentation explicitly restricts only deposits, not withdrawals; the claimed asset is itself subject to an independent deny list that has already taken effect.
- **Fix**:
  ```move
  fun assert_not_restricted(cfg: &Config, sender: address, receiver: address) {
      assert!(!cfg.restricted.contains(&sender) && !cfg.restricted.contains(&receiver), ERestricted);
  }
  ```
  Call it uniformly from all entry points; re-check at claim time for two-step exits; when the receive side must also take effect immediately, check against the protocol's own set or use `deny_list_v2_contains_next_epoch`, rather than relying only on the DenyList receive restriction; provide an admin confiscation / reallocation path.
- **Source**: bench sui-1 M-01, L-08; MystenLabs/sui@46f18562 crates/sui-framework/packages/sui-framework/sources/coin.move `deny_list_v2_add` / `deny_list_v2_contains_next_epoch` doc comments (input restricted immediately, receive restricted from the next epoch)

### MOV-51 [General] Batched redemption / pro-rata allocation loops: gross vs net mixed up, remainder dumped on the last item · default P2 (P1 when all user exits are frozen)
- **What to look for**: loops that iterate a validator / vault / `StakedSui` / sub-pool list to accumulate `requested_amount`, or split a total pro rata across several pools. Focus on:
  - **Abort chain from mixing gross / net**: the callee decrements the remaining request by **gross** (principal + rewards) and stops, while the caller checks completion by **net** (after reward fee); the outer loop breaks at the last validator and the caller's equality assertion (e.g. `assert!(value == amount - fee)`) fails → the whole redemption aborts.
  - **Excess flowing back from whole-unit withdrawals**: when a unit cannot be split it is withdrawn whole and the excess flows back to pending / is restaked; active stake for the period drops, and tickets already marked unlocked fail at settlement.
  - **Remainder dumped on the last item**: `if (i == last) remain else ratio * item.amount`, without checking that the last item can absorb the remainder → subtraction underflow abort, or taking more than the item holds.
  - Whether the remaining amount is decremented every iteration, including the whole-unit withdrawal branch.
  - **[Sui]** both the amount split off by `staking_pool::split` and the amount left behind must be ≥ 1 SUI (`MIN_STAKING_THRESHOLD`, otherwise abort).
- **How to confirm**: construct lists that hit the boundaries — smallest last item, an item with rewards (gross ≠ net), remainder < minimum split amount (Sui: 3 `StakedSui`: large, exactly 1 SUI, with rewards); request amounts of "slightly less than one item", "spanning two", "reaching the last item"; step through the callee's stop condition, the actual withdrawn amount and the caller's assertion iteration by iteration, then run these cases with `test_scenario` / `#[test]`.
- **Severity**: default P2 (temporary freeze, one period's yield loss, or griefing, recoverable by changing the request amount / waiting for the next epoch); all users' exits frozen with no workaround → P1; can take more of other users' funds → P0.
- **False positives**: the loop counts principal and balance separately and caller and callee use the same basis; each item is capped at its own capacity and the shortfall carried forward; the minimum split boundary has an explicit branch and tests.
- **Fix**: use the same basis for the remaining amount and the caller's assertion (both principal or both net); take `min(remain, item.amount)` for the last item too, carrying the shortfall forward or back to earlier items; withdraw whole when the remainder or the amount left after splitting is below the minimum, and count the excess in the caller's unlock / settlement decision; add boundary unit tests.
- **Source**: bench sui-2 @d088758 validator_set.move:220-239 + native_pool.move:590-639 (SEC-002 gross/net mix-up, SEC-003 whole-unit withdrawal flowback, both with PoCs); MoveBit VSE-1 / VSE-3 are pre-fix variants; bench aptos-2 M-04 (pool_router.move `unlock_lp` remainder to the last pool underflows); Sui system package `staking_pool::split` minimum amount semantics
- **Note**: this item and the truncated-invariant sentence of MOV-27 were reverse-engineered from bench targets; hits on those targets are not evidence that the items generalize.

### 5. DoS, gas and resources

### MOV-34 [General] Unbounded collections and object size limits · default P1
- **What to look for**: user-growable `vector`/`VecMap`/`VecSet` stored inside an object (Sui objects have a size limit, linear lookup costs gas); `while` iteration over a global order book/user list; **[Aptos]** all user data piled into a single resource under `@admin`.
- **How to confirm**: after stuffing in many entries, do key entry points permanently fail by exceeding gas or the object size limit?
- **False positives**: a hard cap exists and gas is acceptable under it.
- **Fix**: use `Table`/`Bag`/`SmartTable`; store per user (on Aptos, under the user's own account or object); paginate.
- **Source**: sui-move-security-review/dynamic-fields.md SM-E3; aptos-docs@07181b6c move-security-guidelines.mdx §Resource management and Unbounded Execution; corresponds to W3-38

### MOV-35 [Sui] Hot shared object contention · default P2
- **What to look for**: every user operation writes the same shared object (global config + balances + counters); under high concurrency transactions queue/congest, and an attacker can spam transactions for a liveness DoS.
- **How to confirm**: which shared objects each entry point writes; is read-only config taken as `&` rather than `&mut`?
- **False positives**: low-frequency protocols.
- **Fix**: shard (split objects by user/market); use immutable references or frozen objects for read-only config.
- **Source**: sui-move-security-review/object-lifecycle.md SM-D2

### MOV-36 [General] Attacker-triggerable aborts blocking others · default P2
- **What to look for**: **[Aptos]** `move_to<T>(user)` aborts when the target already has `T` — can the attacker pre-create that resource/object at the victim's address? A frozen `primary_fungible_store` makes payment to a user fail and stalls the whole batch; **[Sui]** reliance on dynamic field existence (MOV-21); dust positions making liquidation/close assertions fail.
- **How to confirm**: find every "abort that depends on third-party state" and see whether an attacker can trigger it cheaply.
- **False positives**: affects only the attacker.
- **Fix**: handle with an `exists` branch; pull-based withdrawals instead of batch pushes; skip and log failed items.
- **Source**: aptos-docs@07181b6c fungible-asset.mdx §Check Frozen Status; corresponds to W3-39, W3-40

### 6. Randomness, time, oracles and front-running

### MOV-37 [Sui] Misuse of `Random` · default P1 (P0 for high-value lotteries)
- **What to look for**: the function consuming `Random` is not a **private `entry`** (the compiler / `public_random` lint rejects or warns on `public` functions taking `Random`/`RandomGenerator`); accepts `RandomGenerator` as a parameter (caller can pre-seed the generator); returns or exposes the random result before an abort, or runs a costly branch only after checking the result. In a PTB only `TransferObjects`/`MergeCoins` are allowed after using `Random`, but do not rely on that to protect business logic.
- **How to confirm**: can the result be observed and aborted on in the same transaction (test-and-abort), or filtered through the gas budget (MOV-39)?
- **False positives**: randomness used only for valueless cosmetic attributes.
- **Fix**:
  ```move
  entry fun draw(r: &Random, game: &mut Game, ctx: &mut TxContext) { // private entry, no return value
      let mut g = random::new_generator(r, ctx);
      let win = g.generate_u64_in_range(1, 100) <= game.odds;
      settle(game, win, ctx); // win/lose paths cost similar gas
  }
  ```
- **Source**: sui-docs@1c8d524f security/best-practices.mdx §onchain-randomness, randomness-onchain.mdx; sui-move-security-review/time-and-randomness.md SM-L2

### MOV-38 [Aptos] `#[randomness]` function is composable (test-and-abort) · default P1 (P0 for high-value lotteries)
- **What to look for**: a function calling `aptos_framework::randomness` is `public` / `public entry` and suppresses the compiler check with `#[lint::allow_unsafe_randomness]`; or a private helper was changed to `public`. The attacker calls it from their own module, checks the result (e.g. `exists<WIN>(addr)`), and aborts and retries if unsatisfied.
- **How to confirm**: the VM requires the outermost frame of the call stack to be a private entry function with `#[randomness]`; search for `allow_unsafe_randomness`.
- **False positives**: random functions callable only by admin.
- **Fix**: `#[randomness] entry fun play(user: &signer) { .. }` (no `public`); keep randomness-related helpers private.
- **Source**: aptos-docs@07181b6c move-security-guidelines.mdx §Randomness - test-and-abort; randomness.mdx

### MOV-39 [General] Asymmetric gas across random-outcome branches (undergasing) · default P1
- **What to look for**: the winning path uses less gas than the losing path (or vice versa); the attacker sets a gas limit just enough for the favorable branch so the unfavorable branch fails out-of-gas, then retries. Aptos docs state the randomness API does not prevent this attack.
- **How to confirm**: measure the gas of both branches; is the unfavorable branch significantly more expensive?
- **False positives**: the result is committed in this transaction and executed in the next (commit-reveal).
- **Fix**: favorable branch consumes ≥ the unfavorable one; or this transaction only records the random result and the next transaction settles; or only admin/keeper may trigger the draw.
- **Source**: aptos-docs@07181b6c move-security-guidelines.mdx §Randomness - undergasing; sui-docs@1c8d524f security/best-practices.mdx "Balance gas across outcome paths"

### MOV-40 [General] Wrong time source and units · default P2
- **What to look for**: **[Sui]** deadlines/auctions/vesting use `ctx.epoch_timestamp_ms()` (epoch start time, unchanged for about 24 hours) instead of `clock.timestamp_ms()` from `Clock` (`0x6`); **[Aptos]** mixing `timestamp::now_seconds()` and `now_microseconds()`; mixing milliseconds/seconds with oracle timestamp units.
- **How to confirm**: can operations still be performed within the same epoch after the deadline? Are unit conversions consistent?
- **False positives**: only epoch precision is needed (e.g. per-epoch reward distribution).
- **Fix**: `assert!(clock.timestamp_ms() <= order.deadline_ms, EExpired);`
- **Source**: sui-move-security-review/time-and-randomness.md SM-L1

### MOV-41 [General] Oracle price not validated for freshness, confidence interval, exponent and feed ID · default P1
- **What to look for**: Pyth: using a read interface that does not check age, not using `get_price_no_older_than` (or equivalent) to bound `max_age`, ignoring `conf` (should reject when the confidence interval is too wide), mishandling a negative `I64` `expo`, `PriceInfoObject`/price identifier supplied by the caller without comparing to the expected feed ID (on Sui the caller can pass any `PriceInfoObject`); Switchboard: result timestamp and variance not checked; single price source with no fallback.
- **How to confirm**: pass another asset's feed object, a stale price, a wide-confidence price, and see whether they are accepted.
- **False positives**: read-only display use.
- **Fix**: store the expected feed ID and compare along the lines of `assert!(price_info_object::get_price_info_from_price_info_object(p).get_price_identifier() == cfg.feed_id)`; `assert!(conf * 10000 / price <= MAX_CONF_BPS)`; normalize uniformly to protocol precision. (Exact APIs depend on the Pyth/Switchboard SDK version in use)
- **Source**: sui-docs@1c8d524f security/best-practices.mdx "Validate offchain data"; aptos-docs@07181b6c move-security-guidelines.mdx §Price Oracle Manipulation; corresponds to W3-12, W3-14, W3-16

### MOV-42 [General] Front-running and caller constraints not enforced on-chain · default P1
- **What to look for**: result disclosure and settlement in two transactions (`set_winning_number` first, then `evaluate`), allowing bets to be inserted in between; swap/withdraw `min_out`, `deadline`, `max_price` set only in the SDK and not asserted in Move; **[Sui]** everything in a PTB is attacker-controlled.
- **How to confirm**: can a transaction inserted in between profit? Is a call with `min_out = 0` accepted?
- **False positives**: none.
- **Fix**: reveal and settle in the same function; `assert!(out >= min_out, ESlippage); assert!(clock.timestamp_ms() <= deadline, EExpired);`
- **Source**: aptos-docs@07181b6c move-security-guidelines.mdx §Front-running; sui-move-security-review/object-lifecycle.md SM-D1; corresponds to W3-33~36

### 7. Composability (PTB)

### MOV-43 [Sui] Reliance on call order: PTB orchestration attacks · default P1
- **What to look for**: multi-step flows (open position → top up margin → check health) relying on "the frontend will call them in order"; `public` functions returning powerful values (Cap, `Balance`, unsettled positions) without a hot potato enforcing the follow-up steps; intermediate state (price updated but reserves not) exploitable by other calls in the same PTB.
- **How to confirm**: enumerate all `public` functions and build a PTB "step 1 → other protocol functions → skip step 3".
- **False positives**: intermediate state forced to completion by a zero-ability receipt (MOV-29).
- **Fix**: chain multi-step flows with a hot potato; every `public` function leaves its own invariants intact on return.
- **Source**: sui-move-security-review/composability-and-ptb.md SM-K1

### MOV-44 [Sui] Sponsored transaction / gas coin misuse (off-chain) · default P2
- **What to look for**: the backend sponsors transactions without inspecting PTB contents, so the user passes `tx.gas` by value into arbitrary calls or splits it off; the sponsor signs only part of the data.
- **How to confirm**: the user submits to the sponsorship service a PTB that `SplitCoins`+`TransferObjects` the gas coin to themselves.
- **False positives**: the sponsor allowlists MoveCall targets and dry-runs to check balance changes.
- **Fix**: the sponsorship service parses the PTB, allows only expected packages/functions, and forbids consuming the gas coin.
- **Source**: sui-move-security-review/composability-and-ptb.md SM-K2

### 8. Upgrades and external dependencies

### MOV-45 [Sui] `UpgradeCap` custody and policy · default P1
- **What to look for**: `UpgradeCap` left in a single deployer EOA with the default compatible policy (any function body can change); `only_additive_upgrades`/`only_dep_upgrades`/a custom policy/timelock not used; `make_immutable` not called when no more upgrades are planned; a custom upgrade governance module does not `package::commit_upgrade` in the same flow.
- **How to confirm**: query the owner and policy of the `UpgradeCap` on-chain.
- **False positives**: Cap in a multisig + timelock, disclosed to the client.
- **Fix**: immediately after publishing, transfer the `UpgradeCap` to a multisig or wrap it in a time-delayed policy object; once stable, `package::make_immutable(cap)`.
- **Source**: sui-move-security-review/init-otw-upgrades.md SM-I1; sui-docs@1c8d524f security/best-practices.mdx "Govern package upgrades"; corresponds to W3-09

### MOV-46 [Sui] No version gating of shared objects after upgrade / new state not initialized · default P0
- **What to look for**: after a Sui upgrade **the old package version remains callable**; if shared objects have no `version` field or entry points do not assert the version, the attacker can keep operating on new state through the old vulnerable functions; `init` does **not** run again on upgrade, so newly added singletons/config have no protected initializer (can be created first by someone else); `migrate` lacks Cap gating or can run repeatedly.
- **How to confirm**: does every entry point taking a shared object `assert!(obj.version == VERSION)`? How is state added in the upgrade diff created?
- **False positives**: package not upgradeable (already `make_immutable`).
- **Fix**:
  ```move
  const VERSION: u64 = 2;
  public fun deposit(p: &mut Pool, /*..*/) { assert!(p.version == VERSION, EWrongVersion); /*..*/ }
  entry fun migrate(p: &mut Pool, _: &AdminCap) { assert!(p.version < VERSION, ENotUpgrade); p.version = VERSION; }
  ```
- **Source**: sui-move-security-review/init-otw-upgrades.md SM-I2; sui-docs@1c8d524f publish-upgrade-packages/upgrade.mdx, versioning.mdx; corresponds to W3-10

### MOV-47 [Aptos] Concentrated upgrade authority: `upgrade_policy`, publisher account and code object owner · default P1
- **What to look for**: `Move.toml` `upgrade_policy = "compatible"` (the default; any function body can change) while the publisher account is a single-sig hot wallet; the same publishing key for testnet and mainnet; after object code deployment (`aptos move deploy-object`) the code object owner is the upgrader, and it was transferred to a wrong address or not moved to a multisig; a resource account's `SignerCapability` is retained, allowing republishing at any time.
- **How to confirm**: check the policy in `PackageRegistry`, the publisher address's authentication scheme, and the code object owner.
- **False positives**: `upgrade_policy = "immutable"`, or multisig + on-chain governance.
- **Fix**: use a multisig publisher account on mainnet; set to `immutable` once stable; separate testnet/mainnet keys.
- **Source**: aptos-docs@07181b6c deployment.mdx (Object Code Deployment), move-security-guidelines.mdx §Smart contract publishing key management; corresponds to W3-09, W3-48

### MOV-48 [General] Dependencies unpinned or upgradeable by others · default P2
- **What to look for**: `Move.toml` git dependencies use a branch name (`rev = "main"`) instead of a commit; a third-party dependency package is still upgradeable (its owner can change logic you depend on); package IDs hard-coded in the frontend/scripts not verified. **[Sui]** type queries must use the original package ID; function calls use the latest ID.
- **How to confirm**: is `Move.lock` committed? What are the dependency packages' `UpgradeCap`/upgrade_policy?
- **False positives**: dependencies are framework packages (`0x1`/`0x2`/`0x3`).
- **Fix**: pin git dependencies to a commit or use MVR fixed versions; the audit report lists external dependencies and their upgradeability.
- **Source**: sui-docs@1c8d524f security/best-practices.mdx "Verify packages and dependencies"; sui-move-security-review/test-and-offchain.md (off-chain appendix)

### MOV-49 [General] Sensitive data written to events, Display or storage · default P2
- **What to look for**: answers, password hashes or private data put in object fields, events or `Display` templates — everything on-chain is public, and "no getter" does not mean private; hashes of low-entropy secrets can be brute-forced offline.
- **How to confirm**: search the fields of `event::emit` and `display::add`.
- **False positives**: encrypted with the key not on-chain (e.g. Seal encryption).
- **Fix**: commit-reveal (submit `hash(secret, salt)`); store private data off-chain.
- **Source**: sui-move-security-review/abilities-and-types.md SM-B3

## PoC guide

See [refs/poc-guide.md](refs/poc-guide.md) for full templates. Key points:

1. **[Sui]** `sui::test_scenario`: `ts::begin(@admin)` → `init_for_testing` → `ts::next_tx(&mut s, @attacker)` to switch identity; `take_shared` / `take_from_sender` to get objects; use `#[expected_failure(abort_code = ..)]` to assert paths that should fail after the fix. For randomness use `random::create_for_testing` + `update_randomness_state_for_testing`.
2. **[Aptos]** `#[test(admin = @pkg, attacker = @0xBAD)]` injects arbitrary `signer`s (tests can forge signers freely, which is exactly what a PoC needs: proving the **contract** does not check); `timestamp::set_time_has_started_for_testing`; `account::create_account_for_test`.
3. Attacker module: write `#[test_only] module attacker::exploit` in `tests/` to simulate "an attacker-published module composing calls to your public functions" (MOV-08, MOV-32, MOV-38).
4. Assert the **impact**: balance changes, Cap held by someone else, object owner changed, function permanently aborting — not just "the call succeeded".
5. P0/P1 reports attach the test function name and the output of `sui move test <filter>` / `aptos move test --filter <name>`.

## Audit perspectives

Run the tools first (`sui move build --lint` + `sui move test`, or `aptos move lint` + `aptos move test`), classify lint warnings by MOV item, then review manually.

**Permissions and abilities** (MOV-01~15, 45, 47)
- Build an ability table of all structs, marking which carry permission/value (MOV-02, 03, 29).
- List all `public`/`entry`/`public(package)`/`friend` functions × the shared objects/global resources they modify × authorization method (Cap / sender / signer comparison / none).
- Trace the full path of every Cap, `SignerCapability`, `ExtendRef`, `ConstructorRef`, `MintRef`, `UpgradeCap` from creation to holder.
- Is each Cap bound to its target object? Is there revocation and two-step transfer?

**Funds and assets** (MOV-17, 26~33, 41~42, 50~51)
- Every funds entry/exit: is the coin type constrained by types, zero amounts/dust, rounding direction, actual amount received (FA hooks).
- Abilities, binding fields and repayment checks of flash-loan/lending receipts.
- mint/burn paths and gating of `TreasuryCap`/`MintRef`; oracle feed ID, freshness, confidence interval.
- With a blocklist / restriction list, draw the "entry point × {sender, receiver, owner}" matrix (MOV-50); for batched redemption / amount-accumulation / pro-rata allocation loops, step through the remaining amount iteration by iteration, the gross / net basis of caller and callee, and whether the last item can absorb the remainder and the minimum split amount (MOV-51); for invariants with truncation, check whether the comparison is strict (MOV-27).

**Objects and storage** (MOV-13, 14, 16, 18~25, 34~36, 52)
- **[Sui]** for each object: owned / shared / frozen / wrapped / dynamic-field child; who can take `&mut`; does the delete path clean up children?
- **[Aptos]** at which address each resource lives (user / object / resource account / `@pkg`); where the address comes from when accessed by address; is the owner of `Object<T>` verified?
- User-growable collections; aborts that others can trigger.

**Upgrades and external dependencies** (MOV-15, 37~40, 45~48)
- Upgrade authority holder and policy; **[Sui]** version gating and migrate; **[Aptos]** explicit initialize and init_module not re-running.
- Are dependency packages pinned, can third parties upgrade them; randomness and time sources; trust assumptions about external protocols (DEX, oracle, FA hooks).

## Further reading

- Sui security best practices: https://docs.sui.io/develop/security/best-practices
- Sui package upgrades and versioning: https://docs.sui.io/develop/publish-upgrade-packages/upgrade
- Sui on-chain randomness: https://docs.sui.io/sui-stack/on-chain-primitives/randomness-onchain
- Aptos Move Security Guidelines: https://aptos.dev/build/smart-contracts/move-security-guidelines
- Aptos Randomness: https://aptos.dev/build/smart-contracts/randomness
- Aptos Fungible Asset (Dispatchable): https://aptos.dev/build/smart-contracts/fungible-asset
- The Move Book: https://move-book.com/ ; Aptos Move Book: https://aptos-labs.github.io/move-book/
- SlowMist Sui Move auditing primer (link only): https://github.com/slowmist/Sui-MOVE-Smart-Contract-Auditing-Primer
- SlowMist Aptos Move auditing primer (link only): https://github.com/slowmist/APTOS-MOVE-Smart-Contract-Auditing-Primer
- Sui Move Intro Course (CC-BY-SA, link only): https://github.com/sui-foundation/sui-move-intro-course
- aptos-core framework source (link only): https://github.com/aptos-labs/aptos-core/tree/main/aptos-move/framework
- OtterSec blog: https://osec.io/blog ; Zellic blog: https://www.zellic.io/blog ; MoveBit blog: https://www.movebit.xyz/blog
- Sui Prover: https://github.com/asymptotic-code/sui-prover ; Aptos Move Prover: https://aptos.dev/build/smart-contracts/prover
