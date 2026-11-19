# sec-web3-move items: upgrades and external dependencies

Part of [sec-web3-move](../SKILL.md). Its "Read first" section, attacker model and platform guarantees apply to every item here.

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

### MOV-48 [General] Dependencies unpinned or upgradeable by others · default P2 (P1 when an immutable package's funds depend on an upgradeable, version-gated dependency)
- **What to look for**: `Move.toml` git dependencies use a branch name (`rev = "main"`) instead of a commit; a third-party dependency package is still upgradeable (its owner can change logic you depend on); package IDs hard-coded in the frontend/scripts not verified. **[Sui]** type queries must use the original package ID; function calls use the latest ID.
- **Also check**: **version-gating contagion** **[Sui]**: an immutable or rarely upgraded protocol calls an upgradeable dependency (DEX, oracle, lending market) that gates its shared objects by version (MOV-46). When the dependency upgrades and bumps the shared object's version, calls compiled against the old dependency abort, and the integrating protocol is bricked until it upgrades too, which an immutable package never can. Check for an upgrade path or an adapter layer, and what is stuck if the dependency moves (pantheraudits/move-auditor SUI-22, link only: https://github.com/pantheraudits/move-auditor). **Callee asserts**: inputs the protocol builds for a dependency or framework function (IDs, names, URIs) must satisfy that function's own asserts on charset, separators and length; read them at the pinned version (Initia Move, Code4rena 2025-01, H-02, see MOV-36).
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
