# sec-web3-move items: abilities and capabilities

Part of [sec-web3-move](../SKILL.md). Its "Read first" section, attacker model and platform guarantees apply to every item here.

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

### MOV-04 [General] Capability or related object not bound to the object it governs · default P0
- **What to look for**: `PoolCap`/`VaultOwnerCap` does not store the `ID` of the governed object, or stores it but functions do not compare it, so whoever holds a Cap for their own pool can operate on someone else's pool.
- **Also check**: not only Caps: any two objects passed together where one belongs to the other need their stored parent ID compared: `Position` and `Pool` (same `<A, B>` generics, a different pool of the same pair), `Obligation`/`Profile` and `Market`, `Whitelist` and `Campaign`, `Receipt` and `Vault`. Matching generics do not prove identity: two pools of one pair differ only by ID. Parallel vector arguments need the same binding: when a check runs on `ids[i]` and the action uses `code[i]`, element i of one must be bound to element i of the other. To confirm, list every function with two or more object parameters (or an object plus an id), write the binding assert each needs, and in a test pass a position of one pool with a second pool of the same types (MoveBit Aries LQD-01, SuiPad CPG-09, https://github.com/movebit/Sampled-Audit-Reports/tree/main/reports; Cetus Sui CLMM OtterSec OS-CTS-ADV-00, https://github.com/CetusProtocol/Audit/blob/main/01-clmm/reports/May%202023-CLMM%20Audit%20by%20OtterSec.pdf; Initia Zellic 3.6, https://github.com/Zellic/publications/blob/master/Initia%20-%20Zellic%20Audit%20Report.pdf; MoveJay AquaSwap VUL-001, https://github.com/Jayfromthe13th/AuquaSwap-Audit-/blob/Wallet/Audit%20report.md).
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

### MOV-08 [General] Overly broad visibility, `entry` on package-only functions, leaking `&mut` · default P0
- **What to look for**: internal functions meant to be called only by this package (accounting, mint core, `set_balance`) written as `public`, callable by any external package; they should be private, `public(package)` (Sui / Aptos Move 2), or `public(friend)` (Aptos). `public fun xxx_mut(..): &mut Field` hands invariant-carrying fields (balances, supply, config) to outsiders. **`entry` overrides the visibility restriction**: Sui `public(package) entry fun` or a private `entry fun` that mutates value, and Aptos `public(friend) entry` / `package entry`, can be called directly from a PTB or transaction, so the checks in the intended wrapper are skipped. **[Aptos]** `#[view]` functions can be called indirectly by other modules; do not assume they are read-only (a view that mutates is MOV-59).
- **Also check**: `public fun emit_swap_event(..)`-style helpers let any package emit this package's event types, and indexers that trust the type record fake swaps or deposits; make emitters `public(package)` or private (MoveBit OmniBTC Sui-AMM-swap 6.4, https://github.com/movebit/Sampled-Audit-Reports/tree/main/reports).
- **How to confirm**: list all `public` and all `entry` functions and ask for each "what invariant breaks if an external package or a transaction calls it directly"; `aptos move lint` reports `unsafe_friend_package_entry` and `mutable_view_function`. Note that **[Sui]** `public` function signatures cannot be changed or removed in upgrades (only the body), so a wrong visibility choice is hard to take back.
- **False positives**: pure getters returning immutable references or copied values; an `entry` function whose body re-checks every authorization the wrapper did.
- **Fix**: `public(package) fun credit(..)` without `entry`; expose a separate checked `entry` wrapper; remove `_mut` getters and replace them with dedicated checked mutators.
- **Source**: aptos-docs@07181b6c move-security-guidelines.mdx §Function visibility; sui-move-security-review/composability-and-ptb.md SM-J2; aptos-core@1d701f7ed4 move-linter `unsafe_friend_package_entry.rs`, `mutable_view_function.rs`; Nemo incident 2025-09 (public flash-loan and state-changing query shipped in an unaudited single-signature upgrade): https://olivine-hydrofoil-637.notion.site/Nemo-Security-Incident-Cause-Process-and-Fund-Tracing-Report-V1-1-26a6b8723d8a80e29cb8cb48fe1390f2 ; pantheraudits/move-auditor SUI-11 (link only): https://github.com/pantheraudits/move-auditor

### MOV-09 [General] Test helpers shipped in published bytecode · default P0
- **What to look for**: `init_for_testing`, `mint_for_testing`, `set_price_for_testing`, debug setters that are `public`/`entry` without `#[test_only]` (or with the annotation only on the `use`).
- **How to confirm**: after `sui move build` / `aptos move compile`, search the bytecode for the function name; or simply call it as an ordinary account.
- **False positives**: the function body has full authorization and it really is a production feature.
- **Fix**: `#[test_only] public fun init_for_testing(ctx: &mut TxContext) { init(ctx) }`
- **Source**: sui-move-security-review/test-and-offchain.md SM-M1
