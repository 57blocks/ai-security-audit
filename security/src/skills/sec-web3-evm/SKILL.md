---
name: sec-web3-evm
description: >-
  Solidity/EVM contract security checklist: reentrancy (cross-function, read-only, ERC777/721/1155 hooks), proxy storage collisions and UUPS/Transparent, tx.origin, low-level calls, approve/permit, ecrecover, randomness, encodePacked collisions, type casts, msg.value in loops, forced ETH, gas griefing, L2, ERC4626, Chainlink, slot0, with PoC templates. Load when writing or auditing .sol / Foundry / Hardhat projects.
globs: ["**/*.sol", "**/foundry.toml", "**/hardhat.config.*"]
user-invocable: false
---

# sec-web3-evm · Solidity / EVM specifics

## Scope
Coding and auditing of contracts written in Solidity (and Vyper) and deployed on Ethereum mainnet and EVM-compatible chains/L2s.

## Read first
- `sec-web3-common` (chain-agnostic issues W3-xx and protocol type pages; not repeated in this pack).
- Severity definitions: [severity.md](../sec-core/severity.md).

## Hard defaults when writing Solidity
1. Pin `pragma solidity 0.8.x`; use OpenZeppelin Contracts (v5 preferred) instead of hand-written ERC20/AccessControl/ReentrancyGuard/ECDSA.
2. Always use `SafeERC20` for token interactions (`safeTransfer`/`forceApprove`); send native coin with `call{value:}` and check the return value.
3. Funds functions: `nonReentrant` + CEI (checks, then state changes, then external calls).
4. Upgradeable contracts: `_disableInitializers()` in the implementation constructor; initialize in the same transaction as proxy construction; ERC-7201 namespaced storage.
5. Verify signatures with OZ `ECDSA` / `SignatureChecker` + `EIP712` + `Nonces`, never raw `ecrecover`.
6. Prices: full Chainlink validation (including the L2 sequencer) or a long-window TWAP; never read `slot0`/`getReserves` for valuation.

---

## Checklist

### A. Reentrancy

### EVM-01 Classic reentrancy: external call before state update · default P0
- **What to look for**: `call{value:}`, `safeTransfer` (the target may have hooks), or external protocol calls placed before balance/flag updates.
- **How to confirm**: an attacker contract calls the same function again from `receive()`/a hook and withdraws before the balance is deducted.
- **False positives**: already `nonReentrant` and all shared state is updated before the call.
- **Fix**:
  ```solidity
  function withdraw(uint256 amt) external nonReentrant {
      balances[msg.sender] -= amt;                       // effects
      (bool ok,) = msg.sender.call{value: amt}("");      // interaction
      require(ok, "send");
  }
  ```
  With 0.8.24+ and a target chain that supports Cancun, `ReentrancyGuardTransient` can be used.
- **Source**: SWC-107; ECC@b38be6a7 skills/defi-amm-security (CEI)

### EVM-02 Cross-function reentrancy: lock applied only to some functions · default P0
- **What to look for**: `withdraw` has `nonReentrant`, but `transfer`/`borrow`/`claim`, which share the same state, do not; the callback calls another function and exploits the not-yet-updated state. Cross-contract form: contract A makes an external call (including pushing ETH to the user or subject) between updating its own balance and notifying contract B's (dividends/rewards/accounting) checkpoint; the callback calls B's `claim`/`withdraw`, and B reads an intermediate state that A has changed but B has not synced; neither side's lock stops it.
- **How to confirm**: in the callback call the "unlocked sibling function" and check whether it reads stale state; for the cross-contract form, call B's claim function in the callback of A's ETH push and compare the claimed amount with the correct value.
- **False positives**: sibling functions do not read or write state the callee has not yet updated. To rule out reentrancy, list every in-scope external function (in this contract and collaborating contracts) callable within the callback window and explain why each is safe; analyzing reentrancy of the same function alone is not enough to conclude "no reentrancy".
- **Fix**: add `nonReentrant` to every state-changing external function (one lock shared within the contract); use a global lock contract when state is shared across contracts; finish all accounting in A and B (including B's checkpoint) before pushing ETH, or switch to a pull model.
- **Source**: pashov/skills@eacfc09b solidity-auditor/execution-trace-agent (stale reads); SWC-107; bench evm-1 M-06

### EVM-03 Read-only reentrancy: view function read by a third party in an intermediate state · default P1
- **What to look for**: this protocol reads view prices such as `get_virtual_price`/`getRate`/`totalAssets` from an external pool whose state is inconsistent while it sends ETH during liquidity removal; or this protocol's own view functions are used by others as a price.
- **How to confirm**: within the external pool's callback window, call this protocol's function that depends on that view; the price deviates.
- **False positives**: the external pool's view reverts inside its reentrancy lock.
- **Fix**: trigger the external pool's reentrancy lock check before reading (e.g. call one of its locked no-op functions); for your own views:
  ```solidity
  function getRate() external view returns (uint256) {
      require(!_reentrancyGuardEntered(), "reentrant");
      ...
  }
  ```
- **Source**: pashov/skills@eacfc09b solidity-auditor/execution-trace-agent; OpenZeppelin ReentrancyGuard docs

### EVM-04 Token hook reentrancy (ERC777 / ERC721 / ERC1155) · default P0
- **What to look for**: `_safeMint`, `safeTransferFrom` (721/1155), and ERC777 `tokensReceived`/`tokensToSend` call receiver/sender code; called before counters, claimed flags, or reserves are updated.
- **How to confirm**: the receiving contract mints/claims again in `onERC721Received`/`onERC1155Received` and exceeds the cap.
- **False positives**: the hook call comes after all state updates and the function is `nonReentrant`.
- **Fix**: update counters before `_safeMint`; or `nonReentrant`; exclude ERC777 from the allowlist when it is not supported.
  ```solidity
  uint256 id = ++totalMinted; require(id <= MAX_SUPPLY); _safeMint(msg.sender, id);
  ```
- **Source**: pashov/skills@eacfc09b solidity-auditor/boundary-agent (ERC721 hook re-entry); x-ray/references/threats.md (DEX: ERC-777/1155 hooks)

### EVM-05 Relying on the 2300 gas of `transfer()`/`send()` against reentrancy · default P2
- **What to look for**: sending ETH with `payable(x).transfer()` and treating it as reentrancy protection; it fails when the recipient is a multisig/contract wallet; on chains like zkSync with different gas pricing it always fails.
- **How to confirm**: with a Safe or a `receive()` containing logic as the recipient, the transfer reverts and funds get stuck.
- **False positives**: the recipient is a fixed EOA (still not recommended).
- **Fix**: `(bool ok,) = to.call{value: amt}(""); require(ok);` and prevent reentrancy with `nonReentrant`/CEI.
- **Source**: SWC-134; EIP-1884 notes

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
- **How to confirm**: after deployment, read owner, name, paused, etc. and check they have the expected values.
- **False positives**: that parent has no state needing initialization (some v5 modules).
- **Fix**: explicitly call every parent `__X_init` in the child's `initializer`; parent internal inits use `onlyInitializing`.
- **Source**: OpenZeppelin Upgradeable docs (Initializers)

### C. Identity and permissions (EVM-specific)

### EVM-13 Authorization with `tx.origin` · default P1
- **What to look for**: `require(tx.origin == owner)`; after a user is tricked into calling a malicious contract, the malicious contract acts as the user.
- **How to confirm**: an intermediate contract forwarding the call to the target function still passes the check.
- **False positives**: `tx.origin` used only for logging or gas accounting.
- **Fix**: `require(msg.sender == owner)`.
- **Source**: SWC-115

### EVM-14 ERC-2771 meta-transactions + Multicall address spoofing · default P0
- **What to look for**: the contract inherits both `ERC2771Context` and `Multicall` (delegatecall to itself); `_msgSender()` takes the address from the end of calldata, so an attacker can append an arbitrary address to multicall subcalls; some code uses `msg.sender` and some uses `_msgSender()`.
- **How to confirm**: issue a multicall through the trusted forwarder with the victim's address appended to the end of subcall calldata.
- **False positives**: Multicall in OZ ≥ 4.9.4 / 5.0.1 already handles the context suffix.
- **Fix**: upgrade OZ; use `_msgSender()` consistently across the contract; do not inherit `ERC2771Context` if meta-transactions are not needed.
- **Source**: OpenZeppelin security advisory (ERC2771Context + Multicall, 2023-12)

### EVM-15 Override loses the parent function's access control · default P1
- **What to look for**: a child contract `override`s a parent function that has `onlyOwner` without adding the modifier; an overridden `virtual` hook skips checks; overrides of `_beforeTokenTransfer`/`_update` miss pause/blacklist checks.
- **How to confirm**: compare every `override` function against the parent's modifiers and requires.
- **False positives**: the parent function itself is a public function with no permission check.
- **Fix**: copy the modifiers or call `super.f()` when overriding; cross-check with `slither --print modifiers`.
- **Source**: pashov/skills@eacfc09b solidity-auditor/access-control-agent (inherited functions, overrides)

### D. External calls

### EVM-16 Low-level call return value not checked · default P1
- **What to look for**: return values of `addr.call(...)`, `send()`, `delegatecall` discarded; state already updated as if successful.
- **How to confirm**: make the callee revert and check whether this contract still records the accounting.
- **False positives**: an intentional best-effort call that does not affect accounting.
- **Fix**: `(bool ok, bytes memory ret) = target.call(data); require(ok, _revertMsg(ret));` or `Address.functionCall`.
- **Source**: SWC-104

### EVM-17 Calls to codeless addresses "succeed" · default P1
- **What to look for**: a low-level `call` to an EOA/undeployed address returns `(true, "")`; Solmate/Solady `SafeTransferLib` does not check code existence, so `safeTransferFrom` silently succeeds when the token address is an EOA; a CREATE2 precomputed address not yet deployed.
- **How to confirm**: call deposit with an EOA as the token parameter.
- **False positives**: uses OZ v5 `SafeERC20` (checks `code.length` when there is no return data).
- **Fix**: `require(token.code.length > 0, "no code");`, or put tokens on an allowlist.
- **Source**: pashov/skills@eacfc09b solidity-auditor/boundary-agent (no code at receiver)

### EVM-18 Non-standard ERC20 return values · default P1
- **What to look for**: `IERC20(usdt).transfer(...)` expects a bool, but USDT returns nothing → ABI decoding reverts; tokens returning false are ignored.
- **How to confirm**: fork mainnet and test with USDT; mock a token that returns false. Also check for "underlying delivers less + return value unchecked": calls like vault `redeem(previewWithdraw(x))` actually deliver < x when the underlying is lossy or charges fees, and the subsequent failed `transfer` of x is ignored → shares burned but nothing paid; do not dismiss with "the underlying always returns ≥ x" unless the underlying contract is fixed and you have read its source to confirm. When triggering depends on the underlying vault being lossy/charging fees (rather than return-value behavior of common tokens), rate it P2.
- **False positives**: `using SafeERC20 for IERC20` is applied throughout.
- **Fix**: `IERC20(token).safeTransfer(to, amt); IERC20(token).safeTransferFrom(from, to, amt);`
- **Source**: SWC-104; pashov/skills@eacfc09b solidity-auditor/boundary-agent (void return / false-returning)

### EVM-19 approve issues: non-zero to non-zero revert and allowance race · default P3 (P2 when it causes DoS of a core flow)
- **What to look for**: for USDT-like tokens `approve(spender, newAmt)` reverts when a non-zero allowance exists; use of the deprecated `safeApprove`; changing an allowance can be front-run by the spender spending the old allowance first.
- **How to confirm**: approve USDT twice in a row.
- **False positives**: the allowance is fully consumed after every approval.
- **Fix**: `token.forceApprove(spender, amt);` (OZ v5); `forceApprove(spender, 0)` after use; on the user side use increase/decrease or Permit2.
- **Source**: EIP-20 notes (approve race); OpenZeppelin SafeERC20 docs

### EVM-20 permit: phantom permit, front-running DoS, non-standard permit · default P0 (phantom permit) / P2 (front-running; DAI-style non-standard permit)
- **What to look for**: calling `permit()` on tokens like WETH that do not support permit but have a `fallback` does not revert (silent success) → the subsequent `transferFrom` uses the victim's existing unlimited approval to this contract; permit is called before the business logic, and front-running it reverts the whole transaction. The DAI-style permit signature is `permit(holder, spender, nonce, expiry, allowed, v, r, s)`, incompatible with EIP-2612's `permit(owner, spender, value, deadline, v, r, s)`: a `*WithPermit` that calls the EIP-2612 interface always reverts for tokens like DAI/sDAI (feature unusable); check which assets in the protocol's supported list use DAI-style permit. This variant defaults to P2: the entry point is permanently unusable for such assets, and even though users can fall back to approve + deposit, do not downgrade to P3.
- **How to confirm**: call `xxxWithPermit(victim, ...)` with WETH + a forged signature; for each asset in the supported list check whether its permit selector is EIP-2612.
- **False positives** (check per variant; one variant's false-positive condition cannot dismiss the whole item):
  - Phantom permit / front-running: after permit, the code verifies that owner must be `msg.sender` or the signer, or permit is wrapped in try/catch and the allowance is checked.
  - DAI-style permit: the protocol only accepts fixed EIP-2612 assets. For assets listed in the README or deploy scripts (DAI, sDAI, etc.), write one line per asset: "asset → permit selector".
- **Fix**:
  ```solidity
  try IERC20Permit(token).permit(owner, address(this), value, deadline, v, r, s) {} catch {}
  require(IERC20(token).allowance(owner, address(this)) >= value, "permit");
  require(owner == msg.sender, "owner"); // or use Permit2
  ```
  Route DAI-style permit assets through a separate `permit(holder, spender, nonce, expiry, true, v, r, s)` branch, or switch everything to Permit2.
- **Source**: OpenZeppelin ERC20Permit docs; Multichain anySwap "phantom permit" incident (2022); bench evm-2 M-08

### E. Signatures and hashing

### EVM-21 `ecrecover` returning the zero address not checked · default P0
- **What to look for**: `ecrecover` returns `address(0)` for invalid signatures; if `signer` is uninitialized (default 0) or can be set to 0, any signature passes.
- **How to confirm**: call with all-zero v/r/s.
- **False positives**: also checks `recovered != address(0)` and signer cannot be 0.
- **Fix**: `address s = ECDSA.recover(digest, sig); require(s == signer);` (OZ reverts on the zero address and invalid signatures).
- **Source**: SWC-117/122; OpenZeppelin ECDSA docs

### EVM-22 Signature malleability: signature bytes used as the dedup key · default P1
- **What to look for**: `usedSig[signature] = true`; the same message has two valid signatures (r, s) and (r, n−s), or two encodings of 64/65 bytes.
- **How to confirm**: flip s to `n - s`, flip v, and submit again.
- **False positives**: dedup by message digest or nonce, and OZ ECDSA is used (rejects high s).
- **Fix**: use `digest` or `nonce` as the dedup key; use OZ `ECDSA.recover`.
- **Source**: SWC-117

### EVM-23 EIP-712 encoding errors · default P2 (P0 when signature fields can be substituted)
- **What to look for**: typehash string inconsistent with the struct fields (including spaces/wrong type names); `string`/`bytes` not `keccak256`-ed; arrays not `keccak256(abi.encodePacked(arr))`-ed; nested structs not hashed and sub-type definitions not appended to the typehash; hand-built domain without chainId.
- **How to confirm**: generate a signature with ethers `signTypedData` and verify it in Foundry, comparing against `vm.signTypedData`/`cast` results.
- **False positives**: uses OZ `EIP712._hashTypedDataV4` and has round-trip tests.
- **Fix**:
  ```solidity
  bytes32 constant T = keccak256("Claim(address to,uint256 amount,uint256 nonce,uint256 deadline)");
  bytes32 digest = _hashTypedDataV4(keccak256(abi.encode(T, to, amount, _useNonce(to), deadline)));
  ```
- **Source**: EIP-712; OpenZeppelin EIP712 docs

### EVM-24 `abi.encodePacked` with multiple dynamic types causing hash collisions · default P1
- **What to look for**: `keccak256(abi.encodePacked(str1, str2))`, `encodePacked(addrArray, uintArray)` used for signatures, Merkle leaves, IDs; `("ab","c")` equals `("a","bc")`.
- **How to confirm**: construct inputs with shifted boundaries that produce the same hash.
- **False positives**: at most one dynamic type, and it is last.
- **Fix**: `keccak256(abi.encode(a, b))`; Merkle leaf `keccak256(bytes.concat(keccak256(abi.encode(account, amount))))`.
- **Source**: SWC-133; pashov/skills@eacfc09b solidity-auditor/boundary-agent (decode after encodePacked)

### EVM-25 Contract wallet signatures not supported (ERC-1271) · default P3
- **What to look for**: only ECDSA verification, so Safe/AA wallet users cannot use the feature; or a custom 1271 implementation that does not check the magic value.
- **How to confirm**: test with a Safe as the signer.
- **False positives**: the business explicitly targets EOAs only.
- **Fix**: `require(SignatureChecker.isValidSignatureNow(signer, digest, sig));`
- **Source**: ERC-1271; OpenZeppelin SignatureChecker docs

### F. Block properties

### EVM-26 Randomness from block properties · default P1
- **What to look for**: `keccak256(block.timestamp, block.prevrandao, msg.sender)` or `blockhash` determines lotteries/rarity; an attacker contract can compute the result in the same transaction and execute only when favorable, or revert and retry. On L2s `prevrandao` may be a constant.
- **How to confirm**: write an attacker contract that precomputes the result and reverts on failure.
- **False positives**: the result has no economic value.
- **Fix**: Chainlink VRF (request and fulfillment in two transactions; the fulfillment callback must not revert); or commit-reveal + a future block.
- **Source**: SWC-120

### EVM-27 L2 / time-related assumptions · default P2
- **What to look for**: on Arbitrum `block.number` returns an approximate L1 block number; estimating time from block counts; exact equality or very short windows on `block.timestamp`; block times differ across chains.
- **How to confirm**: check the semantics of `block.number` against the target chain's documentation.
- **False positives**: deployed only on a single L1 with long enough windows.
- **Fix**: time with `block.timestamp`, windows of minutes or more; configure parameters per chain for multi-chain deployments.
- **Source**: SWC-116; Arbitrum / OP Stack developer docs

### G. Arithmetic and types

### EVM-28 Unsafe type casts · default P1
- **What to look for**: `uint128(x)`, `uint64(x)` truncate silently (0.8 does not check explicit casts); `int256(u)` becomes negative when u > int max; `uint256(i)` turns negatives into huge values; `int24` tick round trips lose the sign.
- **How to confirm**: plug in `2**128` or negative values.
- **False positives**: strictly bounded upstream.
- **Fix**: `SafeCast.toUint128(x)`, `SafeCast.toInt256(u)`.
- **Source**: pashov/skills@eacfc09b solidity-auditor/math-precision-agent (break downcasts / lose sign)

### EVM-29 Overflow in `unchecked` blocks · default P1
- **What to look for**: user-controllable addition/subtraction/multiplication placed in `unchecked {}` to save gas; `a - b` without an `a >= b` precondition.
- **How to confirm**: use inputs where `b > a`.
- **False positives**: only provably non-overflowing operations such as loop counters `++i`.
- **Fix**: wrap only proven-safe expressions in `unchecked`, and state the invariant on the line above.
- **Source**: pashov/skills@eacfc09b solidity-auditor/math-precision-agent (underflow in unsigned computations)

### EVM-30 Solidity < 0.8 without overflow checks · default P1
- **What to look for**: `pragma ^0.6`/`^0.7` without SafeMath; math modified after forking old projects (Uniswap V2, Compound forks).
- **How to confirm**: check the pragma and every arithmetic operation.
- **False positives**: all arithmetic goes through SafeMath.
- **Fix**: upgrade to 0.8.x; if that is not possible, use SafeMath everywhere.
- **Source**: SWC-101

### H. Native coin handling

### EVM-31 `msg.value` reused in loops / multicall · default P0
- **What to look for**: a `for` loop checks `msg.value >= price` on every iteration; `Multicall`/`batch` calls multiple payable functions via delegatecall, and every subcall sees the same `msg.value`.
- **How to confirm**: ETH paid once is counted N times in a batch.
- **False positives**: the payable function deducts from `msg.value` using an accumulator variable.
- **Fix**:
  ```solidity
  uint256 remaining = msg.value;
  for (...) { remaining -= price; } // reverts on underflow
  ```
  Do not offer a delegatecall-based multicall in contracts with payable subfunctions.
- **Source**: pashov/skills@eacfc09b solidity-auditor/boundary-agent (payable branches); SushiSwap MISO batch vulnerability (2021)

### EVM-32 Force-sent ETH breaks balance invariants · default P2
- **What to look for**: `require(address(this).balance == x)`; shares/state computed from `address(this).balance`. ETH can be forced in via `selfdestruct` (still transfers after Cancun), pre-funding a CREATE2 address, or coinbase rewards.
- **How to confirm**: call after `vm.deal(address(target), 1)` or a selfdestructing contract.
- **False positives**: only internal accounting variables are used.
- **Fix**: internal variable `totalDeposited`; compare with `>=`.
- **Source**: SWC-132

### EVM-33 payable parameter inconsistent with `msg.value` / ETH locked · default P1
- **What to look for**: both an `amount` parameter and `msg.value` exist without an equality check; payable functions on non-ETH paths accept ETH that cannot be retrieved; the contract has no way to withdraw native coin.
- **How to confirm**: is `msg.value < amount` still recorded as amount? Where does any overpayment go?
- **False positives**: the excess is explicitly refunded.
- **Fix**: `require(msg.value == amount)`; on the ERC20 path `require(msg.value == 0)` (see W3-60).
- **Source**: pashov/skills@eacfc09b solidity-auditor/boundary-agent (msg.value != amount)

### I. Gas and call details

### EVM-34 Return bomb and 63/64 gas griefing · default P2
- **What to look for**: a `call` to an untrusted address copies all return data into memory (`(bool ok, bytes memory ret)`), and huge return data exhausts gas; when a relayer/keeper executes on someone's behalf, it deliberately supplies too little gas so the inner call runs out of gas while the outer call continues and marks it "executed".
- **How to confirm**: the callee `revert`s with 1MB of data; the relayer calls with exact gas.
- **False positives**: the call target is trusted.
- **Fix**: limit the copy length with assembly (or the ExcessivelySafeCall pattern); before executing on someone's behalf, `require(gasleft() >= gasLimit * 64 / 63 + 5000);`
- **Source**: pashov/skills@eacfc09b solidity-auditor/periphery-agent (brick via gas complexity); EIP-150

### EVM-35 try/catch blind spots · default P2
- **What to look for**: assuming `try` catches everything: a codeless target (the caller reverts directly), return data decoding failures, reverts while computing arguments, and OOG do not enter `catch`; `catch Error(string)` does not catch custom errors or panics.
- **How to confirm**: test separately with an EOA and with a contract that returns data of the wrong length.
- **False positives**: the call target is a known contract with a fixed ABI.
- **Fix**: `require(target.code.length > 0)` first; add a fallback `catch (bytes memory)`; when full fault tolerance is needed, use a low-level call + length check and decode manually.
- **Source**: Solidity docs (try/catch)

### J. Storage and data

### EVM-36 Storage deletion and array operation pitfalls · default P2
- **What to look for**: `delete s` does not clear mappings inside a struct; swap-and-pop deletion changes other elements' indices while an external `indexOf` is not updated; assigning `array.length` (old versions).
- **How to confirm**: after deletion, recreate a struct with the same key; the old mapping data is still there.
- **False positives**: the struct contains no mapping; no external index references.
- **Fix**: use `EnumerableSet/EnumerableMap`; add a version to mappings (`data[id][version]`) for logical clearing.
- **Source**: Solidity docs (delete); OpenZeppelin EnumerableSet docs

### EVM-37 `private` variables treated as secrets · default P1
- **What to look for**: answers, passwords, seeds, private keys, or undisclosed winning numbers stored in `private` state variables or constructor arguments.
- **How to confirm**: read directly with `cast storage <addr> <slot>`; constructor arguments are visible in the deployment transaction.
- **False positives**: none.
- **Fix**: store only `keccak256(secret, salt)` on-chain and use commit-reveal.
- **Source**: SWC-136

### EVM-38 `isContract`/`extcodesize`/`tx.origin == msg.sender` to detect EOAs · default P2
- **What to look for**: blocking contracts with `code.length == 0` (it is 0 during construction, so it can be bypassed); using `tx.origin == msg.sender` against flash loans/bots — after EIP-7702 EOAs can delegate to code, and atomic batched operations still satisfy the condition.
- **How to confirm**: call from an attacker contract's constructor; batch calls from a 7702-delegated account.
- **False positives**: used only for UX hints.
- **Fix**: do not use "is it an EOA" as a security boundary; use economic mechanisms (lock periods, snapshots, caps) against bots/flash loans.
- **Source**: SWC-115; EIP-7702

### EVM-39 storage / memory copy errors · default P1
- **What to look for**: `Position memory p = positions[id]; p.debt -= x;` modifies a memory copy that is never written back; or conversely a `storage` reference is misused and modifies data that should not change.
- **How to confirm**: after the call, the stored value has not changed.
- **False positives**: an explicit `positions[id] = p;` follows.
- **Fix**: `Position storage p = positions[id]; p.debt -= x;`
- **Source**: Solidity docs (Data location)

### K. Oracles (EVM implementation)

### EVM-40 Chainlink price not fully validated · default P1
- **What to look for**: only `latestAnswer()` (deprecated) is used; `latestRoundData` without checking `answer > 0`, `updatedAt` freshness (per-feed heartbeat), `updatedAt != 0`; a global 1-hour heartbeat. `answeredInRound >= roundId` has no practical meaning after OCR and cannot replace the `updatedAt` check.
- **How to confirm**: mock an expired timestamp/0/negative value.
- **False positives**: a unified OracleLib already covers all checks.
- **Fix**:
  ```solidity
  (, int256 a,, uint256 updatedAt,) = feed.latestRoundData();
  require(a > 0 && updatedAt != 0 && block.timestamp - updatedAt <= heartbeat[feed], "stale");
  uint256 px = uint256(a) * 1e18 / 10 ** feed.decimals();
  ```
- **Source**: Chainlink Data Feeds docs; pashov/skills@eacfc09b x-ray/references/threats.md (Oracle latency)

### EVM-41 Chainlink min/max circuit-breaker prices not handled · default P1
- **What to look for**: the aggregator has `minAnswer/maxAnswer`, and when the price crashes the feed sticks at the floor (e.g. in the 2022 LUNA incident, collateral valued at the floor price was used to borrow heavily, harming protocols such as Venus).
- **How to confirm**: query the feed aggregator's min/max; simulate a price below the floor.
- **False positives**: the feed no longer uses min/max (some newer feeds); confirm per feed.
- **Fix**: configure a reasonable range per asset `require(a > minPx[feed] && a < maxPx[feed])`, and pause borrowing/minting for that asset when out of range.
- **Source**: Chainlink Data Feeds docs (Monitoring / risk)

### EVM-42 L2 Sequencer Uptime Feed not checked · default P1
- **What to look for**: Chainlink prices used on L2s such as Arbitrum/Optimism/Base without checking whether the sequencer is down and the grace period after recovery; prices freeze during downtime, and at the moment of recovery liquidations/borrows can happen at stale prices.
- **How to confirm**: check the price adapter deployed on the L2.
- **False positives**: deployed only on L1.
- **Fix**:
  ```solidity
  (, int256 status, uint256 startedAt,,) = sequencerFeed.latestRoundData();
  require(status == 0 && startedAt != 0, "seq down");
  require(block.timestamp - startedAt > GRACE_PERIOD, "grace"); // e.g. 3600
  ```
- **Source**: Chainlink L2 Sequencer Uptime Feeds docs

### EVM-43 Chainlink call reverting causes global DoS · default P2
- **What to look for**: when a feed is deprecated/access-restricted/the aggregator is switched, `latestRoundData` reverts, making all withdrawals and liquidations unavailable.
- **How to confirm**: mock the feed to revert.
- **False positives**: a fallback oracle and try/catch already exist.
- **Fix**: `try feed.latestRoundData() returns (...) { ... } catch { return _fallbackPrice(asset); }`; when the fallback fails, pause only risk-increasing operations (W3-16).
- **Source**: Chainlink Data Feeds docs; pashov/skills@eacfc09b solidity-auditor/economic-security-agent (break dependencies)

### EVM-44 Uniswap V3 `slot0` / V2 `getReserves` used as a price · default P1
- **What to look for**: `(uint160 sqrtPriceX96,,,,,,) = pool.slot0();` used for valuation, minting, liquidation, or computing minOut.
- **How to confirm**: within one transaction, move `slot0` with a large swap, then call the target function.
- **False positives**: used only for frontend display or as a deviation check against a TWAP.
- **Fix**: `(int24 tick,) = OracleLibrary.consult(pool, 1800); uint256 q = OracleLibrary.getQuoteAtTick(tick, baseAmt, base, quote);`
- **Source**: ECC@b38be6a7 skills/defi-amm-security (Oracle manipulation); pashov/skills@eacfc09b solidity-auditor/periphery-agent (single-block oracles)

### EVM-45 Uniswap V3 TWAP implementation pitfalls · default P2
- **What to look for**: negative tick averages not rounded toward negative infinity; pool observation cardinality of 1 (effectively no history); conversion errors such as `int56(uint56(secondsAgo))`; `observe` reverting due to insufficient history not handled.
- **How to confirm**: test with negative price ranges and new pools.
- **False positives**: uses the official `OracleLibrary.consult` (rounding already handled).
- **Fix**:
  ```solidity
  int24 t = int24(delta / int56(uint56(secs)));
  if (delta < 0 && (delta % int56(uint56(secs)) != 0)) t--;
  ```
  Call `pool.increaseObservationCardinalityNext(n)` before launch.
- **Source**: Uniswap V3 OracleLibrary; ECC@b38be6a7 skills/defi-amm-security (TWAP example)

### L. ERC4626

### EVM-46 ERC4626 share inflation (first deposit/donation) · default P1
- **What to look for**: hand-written `convertToShares` without a virtual offset; OZ implementation without overriding `_decimalsOffset()`; `totalAssets()` returns `asset.balanceOf(this)`.
- **How to confirm**: PoC: attacker `deposit(1)` → `asset.transfer(vault, 1e22)` → victim `deposit(1e22)` gets 0 shares → attacker `redeem`.
- **False positives**: the protocol made a dead-share initial deposit at deployment, and `_decimalsOffset() >= 3`.
- **Fix**:
  ```solidity
  function _decimalsOffset() internal pure override returns (uint8) { return 6; }
  ```
  Also `require(shares > 0)`, and the router layer provides `minShares`.
- **Source**: OpenZeppelin ERC4626 docs (inflation attack); pashov/skills@eacfc09b solidity-auditor/math-precision-agent (inflate share prices)

### EVM-47 ERC4626 spec deviations · default P2
- **What to look for**: `previewDeposit/previewMint/previewWithdraw/previewRedeem` rounding directions that do not match the EIP (mint/withdraw round up); `maxDeposit/maxWithdraw` not reflecting pauses/caps (the spec requires returning the truly executable value); `preview*` not including fees.
  - The underlying limit function called inside `max*` is not the same one the execution path actually calls (reads the underlying vault's `maxDeposit`, but execution calls `mint`); `max*` does not include pending state (accrued unminted fee shares, pending rewards, queued withdrawals, see W3-61) or the local supply cap.
  - Estimating `maxWithdraw` with `convertToAssets(maxRedeem(user))`: the spec allows `convertTo*` to ignore fees and slippage; use `previewRedeem` instead.
  - When withdrawals from the underlying yield source are lossy (losses, fees, delivering less due to insufficient liquidity), `maxWithdraw`/`previewWithdraw` still return book values, and actual execution reverts or delivers less.
- **How to confirm**: call `deposit(maxDeposit(user))`, `mint(maxMint(user))`, `withdraw(maxWithdraw(user))`, `redeem(maxRedeem(user))` and check for reverts when the cap is nearly full, when fees are pending, and when the underlying vault charges fees or loses; compare preview with the share/asset amounts of actual execution.
- **False positives**: the documentation explicitly states the deviation and there are no integrators. A README saying only "fee-charging/lossy vaults are not supported" does not count: it does not say that `convertTo*` will be treated as an executable limit, and the spec itself allows `convertTo*` to deviate from actual execution values.
- **Fix**: inherit OZ ERC4626 and override only the `_deposit/_withdraw` hooks; `max*` returns 0 when paused.
- **Source**: EIP-4626; pashov/skills@eacfc09b solidity-auditor/economic-security-agent (break ERC compliance); bench evm-2 M-02, M-03

### M. Deployment, chains, and compilers

### EVM-48 CREATE2 / selfdestruct metamorphic contracts · default P1
- **What to look for**: governance/allowlists trust a contract by address, while that contract can `selfdestruct` and be redeployed at the same address with different code (restricted on Ethereum mainnet after Cancun EIP-6780, but not enabled on some EVM chains); a factory allows any salt + any initcode.
- **How to confirm**: check whether the trusted contract contains `selfdestruct` or `delegatecall`, and whether the target chain has enabled EIP-6780.
- **False positives**: the target chain has enabled EIP-6780 and the contract has no delegatecall.
- **Fix**: trust the code hash (`target.codehash == expected`) rather than only the address; forbid trusted contracts from containing selfdestruct/arbitrary delegatecall.
- **Source**: EIP-6780; Tornado Cash governance incident (2023)

### EVM-49 Multi-chain deployment differences · default P2
- **What to look for**: assuming the same address holds the same contract on every chain (Safe not deployed on the target chain, the Wintermute OP incident); solc ≥ 0.8.20 defaults to `shanghai` and emits `PUSH0`, which some chains do not support; zkSync Era differs in CREATE2 address derivation and `transfer` gas behavior; precompile/`block.*` semantic differences.
- **How to confirm**: check `evm_version` in `foundry.toml`, deploy scripts, and address assumptions chain by chain.
- **False positives**: deployed on a single chain only.
- **Fix**: set `evm_version` per chain; deploy scripts assert `address.code.length > 0`; configure cross-chain addresses with an explicit mapping.
- **Source**: zkSync Era / Arbitrum developer docs; EIP-3855

### EVM-50 Compiler versions and known compiler bugs · default P3 (P0 when hitting a known high-severity compiler bug)
- **What to look for**: floating pragma (`^0.8.0`); use of versions with known bugs (the broken reentrancy lock in Vyper 0.2.15/0.2.16/0.3.0 that caused the 2023 Curve incident; the known-bugs list for each Solidity version); new `via-ir` features.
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
- **Source**: pashov/skills@eacfc09b solidity-auditor/trust-gap-agent; Aave V3 / Uniswap V3 / ERC-3156 docs

---

## PoC guide
P0/P1 findings must include a runnable Foundry PoC (severity.md requires an "exploit path"); without one, follow the severity.md evidence rule: a fully traced exploit path keeps its level as `needs-verification`, and only a finding whose exploit path cannot be written drops to P2. For full templates see [refs/poc-foundry.md](refs/poc-foundry.md).

Minimal skeleton:
```solidity
// test/poc/PoC_EVM07_Init.t.sol
import {Test, console2} from "forge-std/Test.sol";
contract PoC_EVM07 is Test {
    IERC20 token; // asset under test
    function setUp() public { /* deploy the contract under test, or vm.createSelectFork(vm.envString("RPC_URL"), BLOCK) */ }
    function test_exploit() public {
        address attacker = makeAddr("attacker");
        uint256 before = token.balanceOf(attacker);
        vm.startPrank(attacker);
        // 1. attack steps (one-to-one with the report's "exploit path")
        vm.stopPrank();
        assertGt(token.balanceOf(attacker), before, "attacker profit");   // 2. assert the impact
        console2.log("profit", token.balanceOf(attacker) - before);        // 3. concrete numbers
    }
}
```
Run: `forge test --match-path test/poc/PoC_EVM07_Init.t.sol -vvvv`. Put PoCs under `test/poc/` without modifying the source under test; after the fix the same test should revert (add a `test_fixed` using `vm.expectRevert`).

## Self-check process
1. `forge build` → `slither . --json slither.json` (optionally `aderyn .`) → confirm each result manually; static results cannot be used directly as findings.
2. Walk through the Audit perspectives in `sec-web3-common`, then cross-check against items A~M in this checklist.
3. For every external call site, ask the four boundary questions: no code, non-standard token, zero/maximum values, return value handling (pashov boundary-agent).
4. Upgradeable projects: compare old and new `forge inspect <C> storageLayout` + OZ upgrades validation.
5. Write PoCs for P0/P1; add fuzz/invariant tests for value-moving contracts (`forge test --fuzz-runs 10000`).

## Further reading
- SWC Registry: https://swcregistry.io/
- OpenZeppelin Contracts / Upgrades docs: https://docs.openzeppelin.com/
- Chainlink Data Feeds & L2 Sequencer Uptime: https://docs.chain.link/data-feeds
- Solidity Known Bugs: https://docs.soliditylang.org/en/latest/bugs.html
- Trail of Bits building-secure-contracts / not-so-smart-contracts (CC-BY-SA, link only): https://github.com/crytic/building-secure-contracts ; https://github.com/trailofbits/skills
- SlowMist Knowledge Base (link only): https://github.com/slowmist/Knowledge-Base
- softstack Smart Contract Security Audits (link only): https://github.com/softstack/Smart-Contract-Security-Audits
- Slither: https://github.com/crytic/slither ; Aderyn: https://github.com/Cyfrin/aderyn
