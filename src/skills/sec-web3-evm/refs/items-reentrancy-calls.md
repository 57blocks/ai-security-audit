# sec-web3-evm items: reentrancy, external calls, native coin and gas

Part of [sec-web3-evm](../SKILL.md). Its "Read first" section and hard defaults apply to every item here.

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
- **Also check**: A `nonReentrant` `receive()` blocks ETH that comes back during a flow holding the same lock (an unwrap or withdrawal from an external protocol), so that flow always reverts (Renzo C4 2024-04 H-03, https://github.com/code-423n4/2024-04-renzo-findings/issues/368).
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
- **Also check**: ERC677 `transferAndCall` and ERC1363 `transferAndCall`/`approveAndCall` call the receiver too; treat them like ERC777 hooks (learn-evm-attacks HundredFinance).
- **How to confirm**: the receiving contract mints/claims again in `onERC721Received`/`onERC1155Received` and exceeds the cap.
- **False positives**: the hook call comes after all state updates and the function is `nonReentrant`.
- **Fix**: update counters before `_safeMint`; or `nonReentrant`; exclude ERC777 from the allowlist when it is not supported.
  ```solidity
  uint256 id = ++totalMinted; require(id <= MAX_SUPPLY); _safeMint(msg.sender, id);
  ```
- **Source**: pashov/skills@eacfc09b solidity-auditor/boundary-agent (ERC721 hook re-entry); x-ray/references/threats.md (DEX: ERC-777/1155 hooks)

### EVM-05 Relying on the 2300 gas of `transfer()`/`send()` against reentrancy · default P2
- **What to look for**: sending ETH with `payable(x).transfer()` and treating it as reentrancy protection; it fails when the recipient is a multisig/contract wallet; on chains like zkSync with different gas pricing it always fails.
- **Also check**: After EIP-7702 an address believed to be an EOA can have code; `transfer`/`send` to a delegated EOA can run out of gas or reenter through the delegate's `receive()` (pashov #55).
- **How to confirm**: with a Safe or a `receive()` containing logic as the recipient, the transfer reverts and funds get stuck.
- **False positives**: the recipient is a fixed EOA (still not recommended).
- **Fix**: `(bool ok,) = to.call{value: amt}(""); require(ok);` and prevent reentrancy with `nonReentrant`/CEI.
- **Source**: SWC-134; EIP-1884 notes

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
- **Principle**: the chain-agnostic rule is W3-58 (sec-web3-common); report one finding per root cause and cite both ids.
- **Source**: SWC-104; pashov/skills@eacfc09b solidity-auditor/boundary-agent (void return / false-returning)

### EVM-19 approve issues: non-zero to non-zero revert and allowance race · default P3 (P2 when it causes DoS of a core flow)
- **What to look for**: for USDT-like tokens `approve(spender, newAmt)` reverts when a non-zero allowance exists; use of the deprecated `safeApprove`; changing an allowance can be front-run by the spender spending the old allowance first.
- **Also check**: Some tokens (UNI, COMP and other `uint96`-allowance tokens) revert on `approve(type(uint256).max)`; approve exact amounts or `type(uint96).max` for them (pashov #110).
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
- **Principle**: the chain-agnostic rule is W3-32 (sec-web3-common); report one finding per root cause and cite both ids.
- **Source**: OpenZeppelin ERC20Permit docs; Multichain anySwap "phantom permit" incident (2022); bench evm-2 M-08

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
- **Also check**: payable forwarders (factory deploy, `executeUserOp`, a fallback router) must forward `msg.value`, not 0 (Nexus CodeHawks H-01, https://github.com/bcnmy/nexus/blob/main/audits/CodeHawks-Cyfrin-Competition-170924.pdf).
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

### O. Transient storage (EIP-1153)

### EVM-57 2300-gas stipend no longer prevents state changes · default P1
- **What to look for**: code relying on `transfer()`/`send()` as a reentrancy barrier while the receiver (or the contract itself) uses `TSTORE`; post-Cancun `TSTORE` costs 100 gas and works inside a 2300-gas stipend, so the receiver can flip transient flags (locks, "in callback", cached amounts) during the stipend call.
- **How to confirm**: receiver `receive()` does `tstore(slot, 1)`; check whether the sender later reads that slot (or a shared transient lock) and behaves differently.
- **False positives**: no transient storage anywhere in the call graph; reentrancy guarded by `nonReentrant` + CEI independent of gas stipend.
- **Fix**: do not treat the gas stipend as a security boundary; `call{value:}` + `nonReentrant` + CEI.
- **Source**: pashov/skills@749903d attack-vectors #188 (MIT); EIP-1153 security considerations (https://eips.ethereum.org/EIPS/eip-1153)

### EVM-58 Transient values survive across calls in the same transaction · default P1 (P2 when the only impact is a stuck lock)
- **What to look for**: transient slots set but not cleared at the end of the call frame: a transient reentrancy lock left set (later calls in the same tx revert: multicall, batched userOps, flash-loan callbacks); transient "authorized caller", "expected amount", "current pool" or approval values set in call 1 and still valid in call 2 of the same tx, so a later unrelated call (or an attacker contract in the same bundle/userOp batch) consumes them. Early `return` paths that skip the `tstore(slot, 0)`.
- **How to confirm**: in one Foundry test perform op A then op B in the same tx (via a helper contract) and check B sees A's transient state; force A to revert in a try/catch and check the lock state.
- **False positives**: OZ `ReentrancyGuardTransient` / `TransientSlot` patterns with clearing in all paths; slot intentionally tx-scoped and documented (e.g. v4 deltas that must net to zero).
- **Fix**: clear every transient slot before returning on all paths (modifier pattern), or key it by call context; never store authorization in transient storage without consuming it.
- **Source**: pashov/skills@749903d attack-vectors #188 (MIT); EIP-1153 (https://eips.ethereum.org/EIPS/eip-1153)

### EVM-59 Transient slot collisions and delegatecall context · default P2
- **What to look for**: hard-coded transient slots (`tstore(0, ...)`, small integers) reused by different libraries/modules; transient storage written in an implementation is in the proxy's (caller's) context, so a delegatecalled module and the host share the namespace; Diamond facets/7579 modules each using slot 0; target chain lacks Cancun opcodes (`TSTORE`/`TLOAD`/`MCOPY` invalid).
- **How to confirm**: grep `tstore`/`tload`/`transient` and list slot values; check uniqueness across all code executing in the same address context; check `evm_version` vs target chains.
- **False positives**: slots derived with ERC-7201-style hashing and documented; single-chain Cancun deployment.
- **Fix**: `bytes32 constant LOCK = keccak256(abi.encode(uint256(keccak256("acme.lock")) - 1)) & ~bytes32(uint256(0xff));` per module.
- **Source**: pashov/skills@749903d attack-vectors #188 (MIT); EIP-1153; ERC-7201
