# sec-web3-move items: objects, types and storage

Part of [sec-web3-move](../SKILL.md). Its "Read first" section, attacker model and platform guarantees apply to every item here.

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
- **Also check**: transfers to a **party object's** address cannot be received (transfer-to-object is not supported for party objects), so the asset is stuck; **[Sui]** `coin::send_funds` / `balance::send_funds` to an object or derived address puts coins in that address's balance, which only code holding the object's `&mut UID` can withdraw with `balance::withdraw_funds_from_object` (MOV-56, MOV-63); **[Aptos]** FA sent to an object address whose `ExtendRef` was not kept is the same pattern.
- **How to confirm**: the source of the destination address of each `transfer::*`; when an object is the recipient, is there `Receiving<T>` handling?
- **False positives**: an `entry` finalizer transferring the result to the sender is common (Sui lint `self_transfer` flags it).
- **Fix**: `public fun` returns the asset so the caller decides where it goes; before transferring to an object address, confirm the target module has a checked `receive`.
- **Source**: sui-move-security-review/composability-and-ptb.md SM-J2; sui-docs@1c8d524f security/best-practices.mdx "Verify recipient addresses carefully"; Sui lint `self_transfer`; MystenLabs/skills@495528ab object-model/transfers.md (party objects); https://move-book.com/programmability/address-balances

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
- **Also check**: the inbox object must not be a party object (`Receiving<T>` does not work for party objects), and funds arriving as address balances are not visible through `receive` at all; they need `balance::withdraw_funds_from_object` (MOV-63).
- **How to confirm**: send arbitrary objects to the parent object's address and see whether they are treated as valid input.
- **False positives**: only a specific type is received and each one is checked.
- **Fix**: fix the type parameter of `receive` to the business type and check fields inside the object (source pool ID, etc.).
- **Source**: sui-move-security-review/object-lifecycle.md SM-C4; MystenLabs/skills@495528ab object-model/ownership.md, transfers.md (party objects and transfer-to-object)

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

### MOV-71 [General] Entry point can never succeed or its required object is unreachable · default P2 (P0 when deposited funds can only leave through it)
- **What to look for**: public or entry functions with no reachable success path: a parameter object that no function shares, transfers or returns (a `Vault` created in `init` and kept wrapped, so `claim_refund(&mut Vault)` cannot be called); a function that calls itself instead of the intended sibling; contradictory branches (`if (paused) paused = false; ...; assert!(paused)`); an owner field in a shared object that is not updated when the owner changes, so every later owner check aborts; a flag an owner can toggle that makes an accessor others need (`uid_mut`, extension storage) abort. MOV-52 covers uncallable getters and MOV-56 value with no exit; this covers value-moving entry points that cannot complete.
- **How to confirm**: for each value-moving entry point, a test that reaches its success path from a fresh deployment; for each object parameter, find the line that shares, transfers or returns that type to a caller.
- **False positives**: a function disabled on purpose behind a documented feature flag, with another exit for the funds.
- **Fix**: share or return the required object, or take its ID and look it up; remove contradictory conditions; update stored owner fields on every ownership change.
- **Source**: MoveBit Cetus Sui 6.10, SuiPad ISR-02, Mini Miners 6.3, PatronusFi 6.2, https://github.com/movebit/Sampled-Audit-Reports/tree/main/reports; Sui framework OtterSec OS-SUI-ADV-09 (OtterSec public report index)
