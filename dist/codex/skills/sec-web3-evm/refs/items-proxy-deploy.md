# sec-web3-evm items: proxies, initialization, deployment and compilers

Part of [sec-web3-evm](../SKILL.md). Its "Read first" section and hard defaults apply to every item here.

### B. delegatecall and proxies

### EVM-06 delegatecall to a user-controllable address · default P0
- **What to look for**: in `target.delegatecall(data)`, target comes from a parameter, a modifiable address in storage, or an unvalidated facet.
- **How to confirm**: pass an attacker contract whose code writes slot 0 (owner) or calls `selfdestruct`.
- **False positives**: target is an immutable constant and that implementation has no selfdestruct/storage collision.
- **Fix**: delegatecall only to `immutable` or allowlisted addresses; `Multicall` only delegatecalls to `address(this)`.
- **Source**: SWC-112; pashov/skills@eacfc09b solidity-auditor/access-control-agent (abuse delegatecall/proxy)

### EVM-07 Unprotected initializer · default P0
- **What to look for**: an upgradeable contract's `initialize` lacks the `initializer` modifier, or the implementation constructor does not call `_disableInitializers()`.
- **How to confirm**: can any address call `initialize` and become owner (test the proxy and the implementation separately)? With OZ < 4.3.2, a UUPS implementation that has been initialized can still `upgradeToAndCall` into selfdestruct.
- **False positives**: initialized in the same transaction in the deploy script, and initialization is disabled on the implementation.
- **Fix**:
  ```solidity
  /// @custom:oz-upgrades-unsafe-allow constructor
  constructor() { _disableInitializers(); }
  function initialize(address owner) external initializer { __Ownable_init(owner); }
  ```
- **Principle**: the chain-agnostic rule is W3-07 (sec-web3-common); report one finding per root cause and cite both ids.
- **Source**: pashov/skills@eacfc09b solidity-auditor; OpenZeppelin Upgrades docs (UUPS security advisory 2021-09)

### EVM-08 Storage layout collision between proxy and implementation · default P1
- **What to look for**: a custom proxy stores admin/implementation in slot 0/1; an upgrade inserts/reorders/retypes state variables; inheritance order changes; v4-style contracts missing `__gap`; Diamond facets each using plain storage.
- **How to confirm**: compare `forge inspect Old storageLayout` with `New`; `npx @openzeppelin/upgrades-core validate`.
- **False positives**: variables are only appended at the end and EIP-1967 slots are used.
- **Fix**: proxy slots follow EIP-1967; business storage uses ERC-7201 namespaces:
  ```solidity
  /// @custom:storage-location erc7201:acme.vault
  struct VaultStorage { uint256 totalAssets; }
  bytes32 private constant SLOT = 0x...; // keccak256(abi.encode(uint256(keccak256("acme.vault")) - 1)) & ~bytes32(uint256(0xff))
  ```
- **Source**: pashov/skills@eacfc09b x-ray/references/threats.md (Upgrade storage collision); EIP-1967; ERC-7201

### EVM-09 UUPS `_authorizeUpgrade` empty or too permissive · default P0
- **What to look for**: `function _authorizeUpgrade(address) internal override {}` (AI often generates an empty implementation); permission given to an operational role instead of a multisig/timelock.
- **How to confirm**: call `upgradeToAndCall(evil, "")` from an arbitrary address.
- **False positives**: none.
- **Fix**: `function _authorizeUpgrade(address) internal override onlyRole(UPGRADER_ROLE) {}`, with `UPGRADER_ROLE` held by the timelock.
- **Source**: OpenZeppelin UUPSUpgradeable docs

### EVM-10 UUPS upgrade to an implementation without upgrade logic → permanently locked · default P2
- **What to look for**: the new implementation does not inherit `UUPSUpgradeable`; hand-written UUPS without a `proxiableUUID` check; upgrading to the wrong address.
- **How to confirm**: can it be upgraded again after the upgrade?
- **False positives**: uses `upgradeToAndCall` from OZ v4.5+ / v5 (built-in ERC1822 check).
- **Fix**: execute and validate with the OZ plugin `Upgrades.upgradeProxy` (foundry-upgrades / hardhat-upgrades); test "upgrade once more" for the upgrade script on a fork.
- **Source**: OpenZeppelin Upgrades docs; EIP-1822

### EVM-11 Selector clashes in Transparent/custom proxies and implementation constructor pitfalls · default P2
- **What to look for**: a custom proxy's admin functions clash with implementation function selectors; state set in the implementation constructor (invisible to the proxy); multiple Diamond facets registering the same selector.
- **How to confirm**: compare selectors with `cast sig`; check assignments in constructors.
- **False positives**: uses OZ `TransparentUpgradeableProxy` (v5 deploys its own ProxyAdmin, and admin calls do not fall through to the implementation).
- **Fix**: put state initialization in `initialize`; use `immutable` only for values identical across all proxies; Diamond rejects duplicate selectors in `diamondCut`.
- **Source**: OpenZeppelin Proxy docs; EIP-2535

### EVM-12 Missing calls in the initializer chain or parent contract using `initializer` · default P2
- **What to look for**: `__ERC20_init`, `__Ownable_init(owner)`, `__ReentrancyGuard_init`, `__Pausable_init` not called; a parent's init uses `initializer` instead of `onlyInitializing` (making the child's initialization revert or get skipped).
- **Also check**: For beacon proxies, a new implementation's `reinitializer(n)` must be executed on every proxy behind the beacon; upgrading the beacon alone leaves new state uninitialized on all of them.
- **How to confirm**: after deployment, read owner, name, paused, etc. and check they have the expected values.
- **False positives**: that parent has no state needing initialization (some v5 modules).
- **Fix**: explicitly call every parent `__X_init` in the child's `initializer`; parent internal inits use `onlyInitializing`.
- **Source**: OpenZeppelin Upgradeable docs (Initializers)

### M. Deployment, chains, and compilers

### EVM-48 CREATE2 / selfdestruct metamorphic contracts · default P1
- **What to look for**: governance/allowlists trust a contract by address, while that contract can `selfdestruct` and be redeployed at the same address with different code (restricted on Ethereum mainnet after Cancun EIP-6780, but not enabled on some EVM chains); a factory allows any salt + any initcode.
- **Also check**: a factory deploying with CREATE (nonce-based) can land at a different address after a reorg, so funds or approvals sent to the predicted address are lost; use CREATE2 with a salt that includes the sender (SCWE-051).
- **How to confirm**: check whether the trusted contract contains `selfdestruct` or `delegatecall`, and whether the target chain has enabled EIP-6780.
- **False positives**: the target chain has enabled EIP-6780 and the contract has no delegatecall.
- **Fix**: trust the code hash (`target.codehash == expected`) rather than only the address; forbid trusted contracts from containing selfdestruct/arbitrary delegatecall.
- **Source**: EIP-6780; Tornado Cash governance incident (2023)

### EVM-49 Multi-chain deployment differences · default P2
- **What to look for**: assuming the same address holds the same contract on every chain (Safe not deployed on the target chain, the Wintermute OP incident); solc ≥ 0.8.20 defaults to `shanghai` and emits `PUSH0`, which some chains do not support; zkSync Era differs in CREATE2 address derivation and `transfer` gas behavior; precompile/`block.*` semantic differences.
- **Also check**: Cancun opcodes (`TSTORE`/`TLOAD`/`MCOPY`) and `ReentrancyGuardTransient` require the target chain to support them; check per chain like `PUSH0`. The same external protocol can expose a different interface or feature set on another chain (Convex on Arbitrum has a different booster deposit function), and `block.chainid == 1` branches or hard-coded mainnet addresses (WETH) silently disable or break features on supported L2s; list each in-scope chain and check every hard-coded address and chain gate (Notional Exponent M-1, M-19, M-24 https://github.com/sherlock-audit/2025-06-notional-exponent-judging/blob/main/Audit_Report.pdf).
- **How to confirm**: check `evm_version` in `foundry.toml`, deploy scripts, and address assumptions chain by chain.
- **False positives**: deployed on a single chain only.
- **Fix**: set `evm_version` per chain; deploy scripts assert `address.code.length > 0`; configure cross-chain addresses with an explicit mapping.
- **Source**: zkSync Era / Arbitrum developer docs; EIP-3855

### EVM-50 Compiler versions and known compiler bugs · default P3 (P0 when hitting a known high-severity compiler bug)
- **What to look for**: floating pragma (`^0.8.0`); use of versions with known bugs (the broken reentrancy lock in Vyper 0.2.15/0.2.16/0.3.0 that caused the 2023 Curve incident; the known-bugs list for each Solidity version); new `via-ir` features.
- **Also check**: For Vyper also check the advisory list beyond the reentrancy lock bug (e.g. `concat`/`extract32` memory issues, argument evaluation order) at https://github.com/vyperlang/vyper/security/advisories.
- **Also check**: also check the OpenZeppelin security advisories for the version in use (ECDSA < 4.7.3, MerkleProof multiproof < 4.9.2, TransparentUpgradeableProxy < 4.8.3, Initializable < 4.4.1, ERC1155Supply < 4.3.3, UUPSUpgradeable < 4.3.2, TimelockController < 4.3.1, GovernorVotesQuorumFraction < 4.7.2, ERC721Consecutive < 4.8.2) at https://github.com/OpenZeppelin/openzeppelin-contracts/security/advisories.
- **How to confirm**: check against Solidity `bugs_by_version.json` and Vyper security advisories.
- **False positives**: floating pragma in library code (the application contracts are pinned).
- **Fix**: pin the version with `pragma solidity 0.8.28;`; set `solc_version` in `foundry.toml`; read the release notes before upgrading.
- **Source**: SWC-103; Solidity docs (List of Known Bugs)

### EVM-51 Flash loan / swap callbacks do not validate the caller and initiator · default P0
- **What to look for**: Aave `executeOperation` does not check `msg.sender == POOL` and `initiator == address(this)`; `uniswapV3SwapCallback` / `uniswapV2Call` do not verify that `msg.sender` is a genuine factory-derived pool; ERC-3156 `onFlashLoan` does not validate the lender and initiator.
- **How to confirm**: the attacker calls the callback directly, or sets the victim contract as the receiver of a self-initiated flash loan.
- **False positives**: the callback only operates on funds borrowed in this flash loan, and the contract balance is 0 at the end.
- **Fix**:
  ```solidity
  function executeOperation(address[] calldata, uint256[] calldata, uint256[] calldata, address initiator, bytes calldata)
      external returns (bool) {
      require(msg.sender == address(POOL) && initiator == address(this), "auth");
      ...
  }
  ```
  Uniswap V3: `CallbackValidation.verifyCallback(factory, poolKey)`.
- **Principle**: the chain-agnostic rule is W3-45 (sec-web3-common); report one finding per root cause and cite both ids.
- **Source**: pashov/skills@eacfc09b solidity-auditor/trust-gap-agent; Aave V3 / Uniswap V3 / ERC-3156 docs

### V. Deployment and addresses

### EVM-92 CREATE2 / counterfactual address squatting (salt not bound to deployer and init params) · default P1 (P0 for smart-account factories where users pre-fund the address)
- **What to look for**: factory `deploy(salt, ...)` whose address does not depend on `msg.sender` and on all init parameters (owner, signers, token, config); attacker front-runs with the same salt and different owner, taking the address users already funded/approved/whitelisted; AA `createAccount(owner, salt)` with `salt` not including owner, or initializer data not hashed into salt; pools/markets at predictable addresses deployable with attacker parameters first.
- **Also check**: ERC-4337 factories must return the existing account when it is already deployed; a factory that reverts lets anyone front-run the deployment and break the user's first UserOp that carries `initCode` (Sequence M-04 https://code4rena.com/reports/2025-10-sequence). A user-chosen salt also opens a ~2^80 address-collision search against future accounts (EVM-95).
- **How to confirm**: call the factory from a second account with the same salt and different owner and compare `predictAddress` results; check whether the original deploy then reverts.
- **False positives**: the salt (or the initcode) commits to the owner and every init parameter, e.g. `salt = keccak256(abi.encode(owner, initHash, userSalt))`; factory returns the existing account if deployed (eth-infinitism `SimpleAccountFactory` style).
- **Fix**: bind the owner and the hash of all init data in the salt and initialize in the same transaction: `bytes32 salt = keccak256(abi.encode(owner, keccak256(initData), userSalt));`. Add `msg.sender` only when the deployer itself must be the owner; for account factories the caller is the EntryPoint's sender creator or any relayer, so binding `msg.sender` would break counterfactual deployment.
- **Source**: pashov/skills@749903d attack-vectors #205, #225 (MIT); ERC-4337 (factory/initCode); EIP-1014

### EVM-93 Deployment scripts: chain, nonce and partial-bootstrap errors; unverifiable builds · default P2 (P1 when a live system is left misconfigured or ownerless)
- **What to look for**: `forge script` / hardhat deploy without asserting `block.chainid`; addresses precomputed from deployer nonce (CREATE) that shift after a failed/extra tx; interdependent contracts deployed and wired in separate broadcasts without idempotency (half-wired system live; roles not granted; references to zero addresses); no read-back assertions after deploy; compiler/optimizer/`via_ir` not pinned so verified source ≠ deployed bytecode.
- **How to confirm**: read `script/*.s.sol`/`deploy/*`; dry-run against a fork twice and with an injected failure mid-way; `forge verify-bytecode` on deployed addresses.
- **False positives**: single atomic factory deployment; scripts assert chain id and all wiring; pinned `foundry.toml` and Sourcify full match.
- **Fix**: `require(block.chainid == EXPECTED)`; capture addresses from receipts or use CREATE2; post-deploy assertions of every reference/role; pin `solc_version`, `optimizer_runs`, `via_ir`, `evm_version`.
- **Source**: pashov/skills@749903d attack-vectors #165, #182, #223, #265 (MIT); Foundry Book, Scripting / Verify (https://book.getfoundry.sh/)

### EVM-94 Constructor and immutable argument misconfiguration · default P2 (P1 when an immutable points funds or authority to a wrong address)
- **What to look for**: several same-typed constructor params (`address token0, address token1, address oracle`) that can be swapped silently; immutables for fee recipients/oracles/admins with no setter and no validation (zero address, wrong decimals, wrong chain address); constructor args differ between chains and are copied from another chain's config.
- **How to confirm**: compare deploy script arguments against constructor signatures and per-chain config; read immutables from deployed bytecode (`cast call`) and assert.
- **False positives**: constructor validates (non-zero, `decimals()` match, `code.length > 0`) and the script asserts read-back values.
- **Fix**: validate in the constructor; use structs for config; script asserts every immutable post-deploy.
- **Source**: pashov/skills@749903d attack-vectors #134 (MIT)

### EVM-95 Existence inferred from balance or address instead of code/factory · default P2
- **What to look for**: "pool/pair/vault exists" checks via `token.balanceOf(predictedAddress) > 0`, a non-zero predicted address, or a registry the attacker can pre-populate; pre-sending dust to the CREATE2 address flips the branch (skips creation, then calls a codeless address → silent success or revert).
- **Also check**: `extcodehash` is 0 for an address that never existed but `keccak256("")` once it holds ETH, so "not deployed" checks must accept both or 1 wei blocks the deployment; registries that let any caller self-register as a Safe or account must verify factory provenance, proxy codehash and singleton version; account factories whose CREATE2 salt the user controls are exposed to a ~2^80 collision search between an attacker contract and a future account address (the attacker sets approvals there first), so undeployed account addresses must not receive pool approvals or credit (Wildcat C4 2023-10 H-02, https://github.com/code-423n4/2023-10-wildcat-findings/issues/491; Arcadia Sherlock M-2, https://github.com/sherlock-audit/2023-12-arcadia-judging/issues/59; Brahma Spearbit 5.1.6, https://cdn.cantina.xyz/reports/Brahma-Spearbit-Security-Review.pdf).
- **How to confirm**: transfer dust to the predicted address before first use and run the flow.
- **False positives**: `factory.getPool(...) != address(0)` and `code.length > 0`.
- **Fix**: check existence through the factory and code length; create-if-missing atomically.
- **Source**: pashov/skills@749903d attack-vectors #36 (MIT); EVM-17

### W. Proxies: CPIMP, clones, Diamond, admin ownership

### EVM-96 CPIMP: malicious middleman implementation inserted before initialization · default P0
- **What to look for**: proxy deployed with empty init data and initialized in a later tx; attacker front-runs `initialize` and/or `upgradeToAndCall` to set an implementation that delegates to the real one (looks normal on explorers) while keeping a backdoor and rewriting the ERC-1967 slot back to itself on every upgrade; deploy scripts that never verify the implementation slot after deployment.
- **How to confirm**: check deploy scripts for `new ERC1967Proxy(impl, "")` / `TransparentUpgradeableProxy(impl, admin, "")` followed by a separate init; on deployed proxies read `vm.load(proxy, ERC1967Utils.IMPLEMENTATION_SLOT)` and compare with the expected implementation, and check for an unexpected `Upgraded` event before init.
- **False positives**: init calldata passed to the proxy constructor; implementation slot asserted post-deploy.
- **Fix**: `new ERC1967Proxy(impl, abi.encodeCall(Impl.initialize, (owner)))`; script asserts the implementation slot and owner; `_disableInitializers()` in the implementation.
- **Source**: pashov/skills@749903d attack-vectors #241 (MIT); Dedaub/Venn CPIMP disclosure (2025) (https://dedaub.com/blog/the-cpimp-attack-an-insanely-far-reaching-vulnerability-successfully-mitigated/)

### EVM-97 ERC-1167 clones: uninitialized clones, destructible implementation, immutable-args offsets · default P1 (P0 when an uninitialized clone holds or will receive funds)
- **What to look for**: `Clones.clone(impl)` followed by a separate `initialize` (front-runnable) or an `initialize` without `initializer`; implementation itself left initializable and containing `selfdestruct`/delegatecall (on chains without EIP-6780 destroying it bricks every clone); clones-with-immutable-args reading args at wrong offsets or trusting args the deployer did not control; `cloneDeterministic` salt not bound to init params (see EVM-92).
- **How to confirm**: call `initialize` on a freshly created clone from another account; call `initialize` on the implementation; check arg offsets with a round-trip test.
- **False positives**: factory clones and initializes in the same call; implementation constructor calls `_disableInitializers()`; no selfdestruct.
- **Fix**: `address c = Clones.cloneDeterministic(impl, salt); IImpl(c).initialize(args);` in one function; `_disableInitializers()` in the implementation constructor.
- **Source**: pashov/skills@749903d attack-vectors #171 (MIT); EIP-1167; OpenZeppelin Clones docs

### EVM-98 Diamond (ERC-2535) `diamondCut` initialization and facet lifecycle · default P1 (P0 when `diamondCut` or its `_init` target is reachable by non-owners)
- **What to look for**: `diamondCut(cuts, _init, _calldata)` delegatecalls `_init` — any address with cut rights (or a facet exposing an internal cut) can run arbitrary code in diamond storage; `_init` not checked to have code; cut that removes/replaces `diamondCut`/`DiamondLoupe`/ownership facets (bricking upgrades) or replaces "immutable" functions defined on the diamond; facets with `selfdestruct` or initializers callable directly on the facet address.
- **How to confirm**: enumerate selectors via loupe after each cut in tests; attempt cuts that remove the cut selector; call facet contracts directly.
- **False positives**: reference implementation (mudgen) with owner = multisig+timelock, cut facet protected from removal.
- **Fix**: restrict `diamondCut` to timelocked owner; `require(_init.code.length > 0)`; forbid removing cut/loupe selectors; facets disable initializers.
- **Source**: ERC-2535 (https://eips.ethereum.org/EIPS/eip-2535)

### EVM-99 OZ v5 Transparent proxy admin ownership mistakes · default P2 (P1 when it makes a live proxy permanently non-upgradeable during an incident)
- **What to look for**: OZ v5 `TransparentUpgradeableProxy` deploys its own `ProxyAdmin` and takes `initialOwner`; scripts migrating from v4 pass an existing `ProxyAdmin` address as `initialOwner` (new ProxyAdmin owned by a contract that cannot call it → upgrades impossible); scripts calling `upgradeAndCall` on the wrong admin; admin address read from storage slot not tracked; beacon proxies whose `UpgradeableBeacon` owner is not the governance.
- **How to confirm**: for each proxy read the ERC-1967 admin slot, then `ProxyAdmin(admin).owner()` and check it is the intended multisig/timelock EOA-or-contract that can actually call it.
- **False positives**: OZ Upgrades plugin (`Upgrades.deployTransparentProxy`) with correct owner; post-deploy assertion.
- **Fix**: pass the multisig/timelock as `initialOwner`; assert `ProxyAdmin(adminSlot).owner() == TIMELOCK` in the script.
- **Source**: OpenZeppelin Contracts 5.x TransparentUpgradeableProxy docs (https://docs.openzeppelin.com/contracts/5.x/api/proxy#TransparentUpgradeableProxy)

### EVM-123 Immutable and storage copies of one setting diverge (delegatecall libraries, clones, migrations) · default P2 (P1 when the divergence blocks migrating or withdrawing funds)
- **What to look for**: one setting (reward pool, gauge, oracle, router, vault, fee recipient) kept both as an `immutable` (in the contract, in a library/helper deployed by its constructor and called via delegatecall, or in clone immutable args) and in a storage slot that a setter, `migrate*` or upgrade writes; code paths that read the immutable copy keep using the old value after the setter "succeeds" (deposits keep going to a deprecated pool, migration moves the balance once while new deposits go back to the old place); after an upgrade, a new implementation's immutables override what storage says; delegatecalled code reading its own immutables, which belong to the library's bytecode, not to the caller's storage.
- **How to confirm**: for every setter and migration function, list each place the value is read (`grep` the name and its getter across the implementation, libraries and clones) and check that all reads use the slot the setter writes; fork test: call the migration, then run deposit/stake/claim and check where funds go.
- **False positives**: the setting is truly immutable (no setter or migration exists) and the documentation says redeploy; the setter also redeploys the helper holding the immutable and repoints to it atomically.
- **Fix**: give every mutable setting exactly one source (storage, read by every path); if gas requires an immutable, remove the setter and migrate by redeploying the contract or helper.
- **Source**: Notional Exponent (Sherlock 2025-06) H-5 https://github.com/sherlock-audit/2025-06-notional-exponent-judging/issues/485
