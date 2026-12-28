# sec-web3-move items: Aptos signer, Refs and global storage

Part of [sec-web3-move](../SKILL.md). Its "Read first" section, attacker model and platform guarantees apply to every item here.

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
- **Also check**: records kept inside a shared `Table`/`SmartTable`/`vector` and looked up by a caller-supplied id (orders, trades, requests, stakes): `cancel`, `revoke`, `claim` and `unstake` must assert `record.owner == signer::address_of(s)` (or the sender) and debit that record. Move's abort on underflow protects only a subtraction from the caller's own record; checking against a pool-level total, or against a zero-balance record left by stake and unstake, lets any amount through (Thala v1 farming hack 2024-11, Halborn post-mortem, https://www.halborn.com/blog/post/explained-the-thala-hack-november-2024; Franklin Templeton Aptos Trail of Bits TOB-FT-APTOS-3, https://github.com/trailofbits/publications/blob/master/reviews/2024-10-franklintempleton-aptos-securityreview.pdf).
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
