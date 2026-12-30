# sec-web3-common items: access control, upgrades, centralization and pause

Part of [sec-web3-common](../SKILL.md). Its "Read first" section and hard defaults apply to every item here.

### A. Access control and privileged roles

### W3-01 Sensitive function missing access control · default P0
- **What to look for**: functions that change critical state or move assets, such as `mint`/`burn`/`withdraw`/`set*`/`upgrade`/`sweep`/`rescue`/`initialize`, with no permission check at all; `public` internal helpers exposed by mistake.
- **Self-registration into a trusted list**: a function that only writes `msg.sender` into a list other users pick from (workers, operators, relayers, keepers, curators, oracles) is not "acting on the caller's own state": anyone can join the list users pay or trust. Check who may join and whether users are told which entries are vetted.
- **How to confirm**: list every external/public entry point and call each from "an arbitrary address"; check whether it can change the owner, fee rate, oracle address, or move assets out.
- **False positives**: the function acts only on `msg.sender`'s own assets and has a balance check.
- **Fix**: `function setOracle(address o) external onlyRole(ADMIN_ROLE) { ... }`; deny by default and list allowed roles explicitly.
- **Source**: pashov/skills@eacfc09b solidity-auditor/access-control-agent; SWC-105/106; Sherlock 2025-03 Crestal Network M-4

### W3-02 Multiple write paths to the same state with inconsistent permissions · default P0
- **What to look for**: variable X is written by function A (`onlyOwner`) and by function B (unprotected or weaker protection); an inherited/overridden function drops the parent's guard; an internal function is reused by entry points with different guards.
- **Also check**: Allow-list and deny-list (whitelist/blacklist) flags that are not mutually exclusive let a denied address pass through allow-list-gated paths that skip the deny check (pashov #163).
- **How to confirm**: for each storage variable list all write paths, take the weakest one, and check whether a normal user can reach it.
- **False positives**: the weak entry point's write is tightly constrained (can only decrease, can only write the caller's own entry).
- **Fix**: funnel critical writes into one guarded internal function; when auditing, check per "variable", not per "function".
- **Source**: pashov/skills@eacfc09b solidity-auditor/access-control-agent (inconsistent guards)

### W3-03 Roles can escalate themselves / role admin chain too broad · default P1
- **What to look for**: an operational role is its own admin role (can grant itself or others higher roles); a `grantRole` chain leads from a low-privilege role to `DEFAULT_ADMIN_ROLE`; keepers can modify the keeper list.
- **Also check**: Separate roles that end up held by one address in the deployed configuration (upgrade, daily operations, emergency pause, price relaying) give one key every power; read the deployment scripts and the live role assignments, not only the code (Reflector DAO Certora L-01; Aquarius Certora M-03; Band Standard Reference RV A3, where every relayer could force-overwrite prices).
- **How to confirm**: draw the directed "who can grant whom" graph and check for any path from a non-admin to admin.
- **False positives**: every edge to admin in the role graph goes through multisig + timelock.
- **Fix**: `_setRoleAdmin(KEEPER_ROLE, DEFAULT_ADMIN_ROLE);` operational roles must not administer themselves; admin is held by a multisig.
- **Source**: pashov/skills@eacfc09b solidity-auditor/access-control-agent (escalate privileges); OpenZeppelin AccessControl docs

### W3-04 Critical address parameters not validated / single-step ownership transfer · default P2
- **What to look for**: `setOwner(addr)`, `setTreasury(addr)` do not check for the zero address; ownership transfers in one step, so a typo means permanent loss of control.
- **How to confirm**: after passing `address(0)` or an uncontrolled address, does the protocol lose admin capability or send funds into a black hole?
- **False positives**: the zero address is an intentional, documented "disable" semantic.
- **Fix**: two-step transfer (`Ownable2Step`: `transferOwnership` + `acceptOwnership`); `require(addr != address(0))`.
- **Source**: OpenZeppelin Ownable2Step docs; ECC@b38be6a7 skills/defi-amm-security (Admin controls)

### W3-05 Renouncing/revoking the last admin makes the protocol unrecoverable · default P2 (multisig/threshold variant P1)
- **What to look for**: `renounceOwnership`/`renounceRole` not disabled; revoking a role does not check whether other holders remain; renouncing ownership while paused = permanent freeze.
  - **Multisig/threshold variant · default P1**: the multisig/governance threshold (threshold/quorum) is checked only against the upper bound (`≤ number of signers`) and not the lower bound, or is checked in only one place: when it is set to 0, set above the number of signers, or signers are removed until the count drops below the threshold, the executor (multisig wallet, governance executor) can never reach the threshold for later orders, and all funds and permissions it holds are frozen permanently; the exact consequence depends on the vote-counting implementation, and in some implementations 0 actually means no signatures are needed (see [refs/proto-multisig.md](proto-multisig.md)). The parameter change itself requires quorum, but signers can hardly foresee the consequence and there is no recovery path, so do not downgrade it as "privileged misconfiguration"; only downgrade to P2 when the missing validation is in deployment parameters and the problem would be noticed immediately after deployment and redeployed.
  - **Uninitialized threshold**: the state right after `initialize` and before the signer or validator set is installed is a threshold-0 state too. If `initialize` leaves the threshold or required weight at 0 and a permissionless verification path (mint from a signed payload, message approval) compares `weight >= threshold`, an empty signature set passes until an admin finishes setup.
- **How to confirm**: after renounce, can you still unpause, upgrade, or rescue funds? At initialization, parameter change, and signer removal, construct `threshold = 0` / `threshold > signers` / `signers < threshold` after removal respectively, and check whether it is accepted and whether any order can still execute afterwards.
- **False positives**: the project explicitly requires "immutable after decentralization", and the pause/funds paths do not depend on the owner.
- **Fix**: `function renounceOwnership() public pure override { revert(); }`; or use `AccessControlDefaultAdminRules`; threshold `require(1 <= threshold && threshold <= signers.length)`.
- **Source**: pashov/skills@eacfc09b solidity-auditor/access-control-agent (renounceRole); bench ton-2 TOB-1; bench solana-15 (release round 2026-12)

### W3-117 Role and membership lifecycle: no revoke path, presence checked instead of value, counters moved by no-op updates · default P1 (P0 when a revoked or unremovable role can move funds)
- **What to look for**: for each role or membership set (admins, minters, signers, operators, voter lists, allowlists), the grant path and the revoke path. Bugs: a role that can be granted but never removed, so a compromised key keeps its power for the life of the contract; revocation that writes `false` while the access check only tests that the key exists (`get(k).is_some()`, `contains`, `has`), so revoked members still pass; setters that move a counter (admin count, signer count, quorum denominator) on the requested value without looking at the old one, so setting a flag to its current value or disabling an absent entry drifts the counter, and a minimum-count guard then blocks every later revoke.
- **Also check**: A permissionless role-sync function must not map unknown accounts to a reduced but non-null role, such as withdraw-only for a never-authorized account (Wildcat C4 2023-10 H-05, https://github.com/code-423n4/2023-10-wildcat-findings/issues/266).
- **Chain specifics**: Soroban: `Map<Address, bool>` checked with `get().is_some()` (SOR-23). EVM: `mapping(address => bool)` with a separate `adminCount` updated without checking the old value; custom role systems with no `revokeRole`. Solana: a role list in a config account with an add instruction and no remove. Move: a capability object with no destroy or reclaim path, or a `Table<address, bool>` checked with `contains`. TON: an admin list in contract data with no remove op.
- **How to confirm**: grant then revoke each role and call a role-gated function as the revoked member; call the setter with the current value and with an absent member, then read the counter; try to revoke an admin after the counter has drifted.
- **False positives**: revocation deletes the entry and every check reads the value; counters are derived from the collection's contents; a role is immutable by design and documented (a burned upgrade key).
- **Fix**: one membership helper that reads the value (`unwrap_or(false)`) used by every check; revoke removes the key; change counters only on a real false-to-true or true-to-false transition; give every grant a revoke path held by a higher role.
- **Source**: TokenOps Runtime Verification A2 (no-op disable moves the admin counter), A3 (presence check passes revoked admins), https://d3qv7503rlaw88.cloudfront.net/uploads/Token_Ops_47d2e960c9.pdf; Verseprop Veridise V-VSPR-VUL-001 (admins can be added but never removed), https://veridise.com/wp-content/uploads/2026/02/VAR-TheBrookesProject-20251013-Verseprop-V2.pdf

### W3-06 Confused deputy: a contract holding approvals executes arbitrary external calls · default P0
- **What to look for**: a Router/Zap/aggregator/multi-purpose executor takes a user-supplied `target` + `calldata` and executes it, while the contract holds user `approve`s or its own assets.
- **How to confirm**: construct `target = token, data = transferFrom(victim, attacker, amt)` and check whether someone else's approval can be spent.
- **False positives**: target is allowlisted, and the contract holds no approvals or balances (balance is 0 and approvals are cleared at the end of every transaction).
- **Fix**:
  ```solidity
  require(allowedTarget[target], "target");
  require(bytes4(data) != IERC20.transferFrom.selector, "selector");
  ```
  Better: grant approvals only to a one-time spender, or use Permit2 per-transaction signatures.
- **Source**: pashov/skills@eacfc09b solidity-auditor/boundary-agent (unrestricted external call from custody); stellar/stellar-dev-skill@313832e9 security.md (Arbitrary contract calls)

### B. Upgrades and initialization

### W3-07 Initializer callable by anyone or callable repeatedly · default P0
- **What to look for**: `initialize`/`init` has no one-time protection; the implementation contract itself does not disable initialization; re-initialization can overwrite the owner.
- **How to confirm**: call the initializer on both the proxy and the implementation and check whether you can become owner or change key parameters.
- **False positives**: initialization completes in the same transaction as deployment and the implementation is locked (see EVM-07).
- **Fix**: one-time flag (OZ `initializer`) + `_disableInitializers()` in the implementation constructor; on non-EVM chains use a storage flag and check the caller.
- **On EVM**: the Solidity/EVM specifics are in EVM-07 (sec-web3-evm); report one finding per root cause and cite both ids.
- **Source**: pashov/skills@eacfc09b solidity-auditor/access-control-agent (hijack initialization); stellar/stellar-dev-skill@313832e9 security.md (Reinitialization)

### W3-08 Deployment and initialization in two transactions (front-runnable) · default P1
- **What to look for**: the deploy script first deploys the proxy/pool/market, then separately calls `initialize`/`createPool`/sets the initial price; a factory allows anyone to create a market and set initial parameters.
- **How to confirm**: check the transaction order in deploy scripts (`script/*.s.sol`, `deploy/*.ts`); check permissions on factory create functions.
- **False positives**: deployed via private mempool/bundled transactions, and the initializer checks the deployer.
- **Fix**: pass init calldata to the proxy constructor (`new ERC1967Proxy(impl, abi.encodeCall(Impl.initialize, (owner)))`); the initializer verifies `msg.sender == deployer`.
- **Source**: pashov/skills@eacfc09b x-ray/references/threats.md (Phase 1 Initialization front-running)

### W3-09 Upgrade authority with no delay, controlled by a single EOA · default P1
- **What to look for**: proxy admin / upgrade authority / program upgrade authority is a single hot wallet; upgrades take effect immediately.
- **How to confirm**: check on-chain the admin address type and threshold; check in code whether the upgrade entry goes through a timelock.
- **False positives**: documented time-limited operation during early launch with a public decentralization timeline (still list it as a centralization risk in the report).
- **Fix**: upgrade authority → multisig (≥3/5, signer devices isolated) → `TimelockController` (≥24–48h); the emergency path may only pause, not upgrade.
- **Source**: pashov/skills@eacfc09b x-ray/references/threats.md (Governance & Upgrade Windows); OpenZeppelin TimelockController docs

### W3-10 Incompatible state after upgrade or new initialization logic not executed · default P1
- **What to look for**: the new version changes field order/types or deletes fields; adds variables that need initialization but provides no reinitializer; migration functions can be executed repeatedly.
- **Also check**: When the upgrade and the post-upgrade configuration are separate transactions, the window between them can be front-run; bundle with `upgradeToAndCall` (pashov #42).
- **How to confirm**: compare old and new storage layouts (`forge inspect X storageLayout`, Anchor account schema diff); run the full test suite after performing the upgrade on a fork.
- **False positives**: fields only appended, with gaps/version numbers.
- **Fix**: only append, never reorder; `function initializeV2() external reinitializer(2) onlyOwner { ... }`; put fork tests of the upgrade script into CI.
- **Source**: pashov/skills@eacfc09b x-ray/references/threats.md (Upgrade storage collision); OpenZeppelin Upgrades docs

### J. Centralization and key management

### W3-46 Privileged party can move user funds directly or mint without limit · default P1
- **What to look for**: `emergencyWithdraw(to)`, `sweep(token)` can move user deposits; owner can mint without limit; owner can point the oracle address to a self-controlled contract; arbitrary transfer blacklists can be set.
- **Also check**: Admin functions that wipe accounting state (`reset_storage`, `remove_all_*`, re-initialising global state) are fund-moving powers even when no transfer happens (Alula Finance Halborn HAL-11, https://www.halborn.com/audits/alula-finance/smart-contracts-cd8f6d).
- **How to confirm**: list every path where "a single signature is enough to make users lose funds", and include them in the report as centralization risks.
- **Severity note**: give P1 only when user funds can be moved/minted away "in one step"; if the owner can only change parameters (fee rate, configuration, switches) and fund loss requires extra steps or depends on later user actions, downgrade to P2 (bench ton-1 BCJ-6).
- **Trust model first**: by default an owner-only path is P3 and goes to the centralization appendix ([severity.md](../../sec-core/severity.md) funds rules). It keeps the level above when the project's stated trust model limits the role (README, audit scope or NatSpec says it must not take user funds, or the role is a curator, strategist, keeper or anyone-can-create market owner), or when an unprivileged party can amplify the action. Quote the statement you rely on.
- **False positives**: sweep excludes protocol-custodied assets (`require(token != asset)`).
- **Fix**: rescue functions exclude user assets; cap minting; sensitive setters go through a timelock; state the trust assumptions in the report.
- **Source**: pashov/skills@eacfc09b solidity-auditor/trust-gap-agent (access × asymmetry); Immunefi Vulnerability Severity Classification v2.3

### W3-47 Critical parameter changes with no delay, no events, affecting in-flight funds · default P2
- **What to look for**: `setFeeRecipient` does not first settle the old recipient's accrued fees; `setInterestModel` does not accrue first; parameter changes take effect immediately.
- **Also check**: Swapping a dependency (VRF coordinator, oracle, bridge adapter) while requests are pending can strand them forever; block the swap or resolve/cancel pending requests first (pashov #216). Setters that require the new value to clear user-growable state (`require(newCap >= current + pending)`) can be kept failing by users growing that state, which also blocks any other parameter set in the same call; allow lowering a cap below usage (stop new entries) instead (Megapot C4 M-03, https://code4rena.com/reports/2025-11-megapot).
- **How to confirm**: call the setter while there is unsettled value and check whether the value moves to the new address or is lost.
- **False positives**: the setter settles internally first.
- **Fix**: call `_accrue()`/`_distributeFees()` first inside the setter; parameter changes go through a timelock and emit events.
- **Source**: pashov/skills@eacfc09b solidity-auditor/trust-gap-agent (admin setter alters in-flight value)

### W3-48 Poor management of deployment/operations private keys · default P0
- **What to look for**: private keys/mnemonics in plaintext in `.env`, scripts, or CI variables; the deployer EOA keeps owner/minter roles after deployment; multisig signers sign on the same device or online machines.
- **How to confirm**: `gitleaks detect`; check on-chain whether the deployer still holds roles; check `transferOwnership`/`renounceRole` in deploy scripts.
- **False positives**: a one-time testnet-only key (it must still not be committed).
- **Fix**: encrypted keystore (`cast wallet import deployer --interactive`, `forge script --account deployer`) or a hardware wallet; at the end of the deploy script hand all roles to the multisig and revoke the deployer; verify the transaction hash independently before multisig signing.
- **Source**: mukul975/Anthropic-Cybersecurity-Skills@54a79883 skills/auditing-foundry-smart-contract-security (Key hygiene); pashov/skills@eacfc09b x-ray/references/threats.md (Ownership not transferred)

### K. Pause and emergency

### W3-49 Wrong pause scope: blocks withdrawal/repayment/top-up · default P1
- **What to look for**: `whenNotPaused` on `repay`, `addCollateral`, `withdraw`, while liquidation and interest accrual are not paused → users are trapped and liquidated.
- **Also check**: Any state lock (pending withdrawal, cooldown, active request) that blocks topping up collateral while liquidation stays enabled has the same effect as a wrong pause scope (Notional Exponent Sherlock M-16, https://github.com/sherlock-audit/2025-06-notional-exponent-judging/issues/673). Pause state kept as one enum (`ExchangeStatus::WithdrawPaused`) where operations need independent flags: setting one pause clears another, and handlers check a neighbouring variant (a deposit checking `WithdrawPaused`); use one bit per operation and map each handler to its own bit (Drift v2 Trail of Bits TOB-DRIFT-12, https://raw.githubusercontent.com/trailofbits/publications/master/reviews/2022-12-driftlabs-driftprotocol-securityreview.pdf).
- **How to confirm**: after pausing, call each user-protective operation.
- **False positives**: liquidation and interest accrual are paused too, and there is a clear recovery process.
- **Fix**: pause only "risk-increasing" operations (deposit/borrow/mint); keep repayment, collateral top-up, and withdrawal available; pause interest whenever liquidations are paused.
- **Source**: pashov/skills@eacfc09b x-ray/references/threats.md (Compromised admin: pause liquidations)

### W3-50 No emergency pause, or pause power too concentrated · default P2
- **What to look for**: a contract holding funds has no pause capability at all; or pause/unpause are controlled by the same single signer with no monitoring.
- **How to confirm**: check whether there is a pause role, monitoring triggers, and drills.
- **False positives**: the protocol is intentionally designed to be immutable and says so publicly.
- **Fix**: `Pausable` + a separate `PAUSER_ROLE` (can pause quickly with a single signature) and `UNPAUSER` (multisig).
- **Source**: ECC@b38be6a7 skills/defi-amm-security (Admin controls / pause)

### B2. Migration and deprecation

### W3-93 Migration and deprecation leave old versions live · default P1 (P0 when the old version can still mint, release or be drained)
- **What to look for**: after migrating to a new contract or version, the old one keeps minting, accepting deposits, holding approvals or listing markets; migration functions that do not verify the source contract or position (any contract claiming to be the old staking contract is accepted); migrated balances not zeroed in the old system (claim twice: once in each); old approvals to the deprecated router or vault left in place.
- **How to confirm**: after running the migration in a test, call every state-changing function of the old version; call the migration with a fake source contract; claim in both old and new systems.
- **False positives**: old contracts are paused or self-disabled atomically in the migration, migration reads balances from the verified old address, and balances are zeroed on migration.
- **Fix**: migrate by pulling from the verified old address and zeroing it in the same call; disable the old version (pause, revoke roles, remove listings) as part of the migration; revoke old approvals.
- **Source**: OWASP SCSVS S1.2 (link only); learn-evm-attacks TempleDao (MIT, https://github.com/coinspect/learn-evm-attacks)
