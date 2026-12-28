# sec-web3-evm items: EIP-7702 delegated EOAs, account abstraction and Permit2

Part of [sec-web3-evm](../SKILL.md). Its "Read first" section and hard defaults apply to every item here.

### P. EIP-7702 delegated EOAs

### EVM-60 Delegate contract initialization front-run / not bound to the authorizer · default P0
- **What to look for**: a 7702 delegate (smart-account implementation for EOAs) that needs a separate `initialize(owner, ...)` call after the authorization lands; anyone can call it first on the EOA's address and set themselves as owner/validator; init parameters not signed by the EOA key; delegation persists even when the bundling tx reverts, so a failed "delegate + init" leaves the account delegated and uninitialized.
- **How to confirm**: `vm.signDelegation` + `vm.attachDelegation` for victim, then as attacker call `victim.initialize(attacker)`; check the delegate's `initialize` requires `msg.sender == address(this)` or a signature from the EOA.
- **False positives**: delegate has no initializer (owner = `address(this)` implicitly) or init requires an ECDSA signature by the EOA over (chainId, delegate, params, nonce).
- **Fix**:
  ```solidity
  function initialize(bytes calldata params, bytes calldata sig) external {
      require(!_initialized());
      require(ECDSA.recover(_initDigest(params), sig) == address(this), "eoa");
      ...
  }
  ```
- **Source**: pashov/skills@749903d attack-vectors #68, #135 (MIT); EIP-7702 security considerations (https://eips.ethereum.org/EIPS/eip-7702)

### EVM-61 Delegate execution entry points callable by anyone · default P0
- **What to look for**: delegate `execute`/`executeBatch`/`fallback` that does not require `msg.sender == address(this)` (self-call by the EOA key), EntryPoint, or a valid signature; anyone can then act as the EOA — including passing allowlist/`msg.sender`-based checks on other protocols ("privilege borrowing" when an allowlisted address signs a permissive delegation).
- **How to confirm**: delegate a test EOA, then from an unrelated address call `eoa.execute(token, 0, transfer(attacker, bal))`.
- **False positives**: every state-changing path authenticates the caller or a signature that binds nonce, chainId and the EOA address.
- **Fix**: `require(msg.sender == address(this) || msg.sender == ENTRY_POINT || _validSig(...))` on every execution path; protocols must not treat an allowlisted address as "can never run arbitrary logic".
- **Source**: pashov/skills@749903d attack-vectors #10 (MIT); EIP-7702

### EVM-62 Storage collision on redelegation · default P1
- **What to look for**: delegates using plain storage slots (slot 0 owner, slot 1 nonce); an EOA moving from delegate A to delegate B reinterprets A's leftover storage (B's `initialized` reads true, B's owner slot holds A's data, stale nonces/guardians).
- **How to confirm**: delegate to A, use it, re-delegate to B, read B's critical getters; `forge inspect A storageLayout` vs B.
- **False positives**: delegate uses ERC-7201 namespaced storage with a delegate-specific namespace and validates version on first use.
- **Fix**: ERC-7201 namespaces unique per delegate; initialize state keyed by delegate address/version; follow ERC-7779-style redelegation cleanup.
- **Source**: pashov/skills@749903d attack-vectors #242 (MIT); EIP-7702; ERC-7201

### EVM-63 Authorization or delegate-level signatures replayable across chains · default P1
- **What to look for**: wallet/tooling producing authorization tuples with `chain_id = 0` (valid on every chain); delegate contracts verifying their own signatures (session keys, init, userOps) without `block.chainid` and `address(this)` in the digest, so a signature for the EOA on one chain works on all chains where the same EOA is delegated.
- **How to confirm**: inspect authorization construction in scripts/SDK; re-run the same signature under `vm.chainId(other)`.
- **False positives**: explicit chain id in authorization; delegate uses EIP-712 domain with chainId and verifyingContract.
- **Fix**: sign authorizations with the concrete chain id; EIP-712 domain in every delegate-level signature.
- **Source**: pashov/skills@749903d attack-vectors #240 (MIT); EIP-7702

### EVM-64 Code-bearing EOAs break "EOA" assumptions (code checks, callbacks, ETH pushes) · default P2 (P1 when it enables reentrancy into an unguarded function)
- **What to look for**: `extcodesize`/`code.length` > 0 for delegated EOAs (23-byte `0xef0100 || address` designator), so `code.length == 0` gates reject them and `isContract` branches misroute them; `extcodehash` comparisons and clone/proxy detection return unexpected values; `_safeMint`/`safeTransferFrom` to a delegated EOA calls `onERC721Received`, which reverts if the delegate lacks it (airdrop/distribution loops DoS); ETH sent to "EOA" users runs delegate `receive()` (reentrancy) or exceeds 2300 gas.
- **Also check**: Executors, relayers and solvers that pay gas up front and are reimbursed only after the user's transfer or call succeeds: the recipient can delegate its EOA (or redelegate the user's account away from the expected delegate) just before execution so the call burns gas and reverts, leaving the executor unpaid; cap the gas forwarded to recipients, charge the fee independently of the transfer outcome, and check the account's delegation designator before submitting (Otim TOB-OTIM-8, TOB-OTIM-9 https://github.com/trailofbits/publications/blob/master/reviews/2025-03-otim-smart-wallet-securityreview.pdf).
- **How to confirm**: rerun flows with recipients delegated via `vm.etch(user, abi.encodePacked(hex"ef0100", delegate))` / `vm.attachDelegation`.
- **False positives**: no security branching on code size/hash; distributions use pull pattern; CEI + `nonReentrant`.
- **Fix**: do not branch security on account type; pull payments; tolerate callback failures in batch distributions (skip and record).
- **Source**: pashov/skills@749903d attack-vectors #2, #55, #118, #164 (MIT); EIP-7702

### Q. Account abstraction (ERC-4337 / ERC-7579 / ERC-6492 / ERC-1271)

### EVM-65 `validateUserOp` / `execute` not restricted to the EntryPoint (or owner) · default P0
- **What to look for**: account `validateUserOp`, `execute`, `executeBatch`, `executeUserOp` callable by anyone; `validateUserOp` that pays `missingAccountFunds` to `msg.sender` (anyone can drain ETH by calling it); EntryPoint address mutable by a weak role.
- **Also check**: External self-calls (`this.isValidSignature(...)`, `this.f()`) inside `validateUserOp` or `execute` make `msg.sender` the account itself, so caller-bound checks in the callee (signature bound to the EntryPoint, `onlyEntryPoint`) compare against the wrong address; pass the intended caller explicitly or call internally (Sequence M-02 https://code4rena.com/reports/2025-10-sequence).
- **How to confirm**: call each from an arbitrary EOA; call `validateUserOp(op, hash, 1 ether)` directly and check ETH sent to caller.
- **False positives**: `onlyEntryPoint` (or `onlyEntryPointOrSelf`) on all of them; derived from eth-infinitism `BaseAccount`.
- **Fix**: `modifier onlyEntryPoint() { require(msg.sender == address(entryPoint())); _; }` on validation/execution; owner-only direct execution if supported.
- **Source**: pashov/skills@749903d attack-vectors #156 (MIT); ERC-4337 (https://eips.ethereum.org/EIPS/eip-4337)

### EVM-66 UserOp signature digest built manually, missing nonce/chainId/EntryPoint · default P0
- **What to look for**: account or paymaster reconstructs the signed hash from selected `PackedUserOperation` fields instead of using the `userOpHash` passed by EntryPoint; omitted fields (`nonce`, `callData`, gas fields, `paymasterAndData`, chain id, EntryPoint address) let a signed op be replayed or modified; paymaster signature not covering `sender`, `nonce`, validity window, chain.
- **How to confirm**: change one omitted field (or chain id) and resubmit via EntryPoint in a fork test; replay the paymaster signature for another sender.
- **False positives**: uses `userOpHash` from EntryPoint (includes chainId + EntryPoint) and paymaster hash includes sender, nonce, validUntil/validAfter, chainid, address(this).
- **Fix**: verify signatures over `userOpHash`; paymaster `getHash(userOp, validUntil, validAfter)` with `block.chainid` and `address(this)`.
- **Source**: pashov/skills@749903d attack-vectors #88 (MIT); ERC-4337; eth-infinitism VerifyingPaymaster

### EVM-67 Validation phase violates ERC-7562 rules (simulation/execution divergence) · default P2
- **What to look for**: `validateUserOp`/`validatePaymasterUserOp` using banned opcodes (`TIMESTAMP`, `NUMBER`, `BLOCKHASH`, `COINBASE`, `PREVRANDAO`, `BASEFEE`, `GASPRICE`, `BALANCE`, `CREATE`…), reading storage not associated with the sender, or calling external contracts (oracles) during validation; time checks done inline instead of via `validUntil/validAfter` in the return value.
- **How to confirm**: run the op through a bundler's `eth_estimateUserOperationGas`/`simulateValidation` with tracing (e.g. `debug_traceCall` with ERC-7562 tracer); check returned validation data packing.
- **False positives**: entity is staked and the accessed storage is permitted for staked entities; banned opcodes only in execution.
- **Fix**: return `_packValidationData(sigFailed, validUntil, validAfter)` instead of checking `block.timestamp`; move oracle reads to execution.
- **Source**: pashov/skills@749903d attack-vectors #91 (MIT); ERC-7562 (https://eips.ethereum.org/EIPS/eip-7562)

### EVM-68 Paymaster can be drained: underpriced prefund or payment deferred to `postOp` · default P1
- **What to look for**: ERC-20 paymaster that only checks allowance/balance in `validatePaymasterUserOp` and pulls tokens in `postOp` (user revokes allowance or spends balance during execution; v0.7 `postOp` revert no longer reruns, paymaster eats gas); cost formulas that ignore the EntryPoint v0.7 10% penalty on unused execution gas (`PENALTY_PERCENT`), `paymasterPostOpGasLimit`, or token price staleness; no per-sender rate limit for sponsored ops.
- **Also check**: relayer refund formulas that estimate intrinsic gas from `msg.data.length × 16` overpay for zero bytes (4 gas), so a front-runner pads calldata and is refunded more than it spent; bound refunds by signed limits. The EntryPoint runs every validation in a bundle before any execution, so a paymaster or account that checks a balance per op during validation must reserve the committed amount across the bundle (Biconomy C4 H-02, https://github.com/code-423n4/2023-01-biconomy-findings/issues/489; Coinbase Smart Wallet C4 M-01, https://github.com/code-423n4/2024-03-coinbase-findings/issues/110).
- **How to confirm**: user op whose `callData` calls `token.approve(paymaster, 0)`; compute max cost with `verificationGasLimit + callGasLimit + postOpGasLimit` and penalty and compare with prefund charged.
- **False positives**: tokens are transferred (or locked) in validation and `postOp` only refunds the excess; formula includes penalty and a price buffer.
- **Fix**: pull the max token cost in `validatePaymasterUserOp`, refund in `postOp`; include penalty and `postOpGasLimit` in `maxCost`; oracle price with staleness/margin.
- **Source**: pashov/skills@749903d attack-vectors #3, #213 (MIT); ERC-4337 v0.7 EntryPoint (unused gas penalty)

### EVM-69 Modular accounts (ERC-7579/6900): untrusted modules decide validation or execution · default P0
- **What to look for**: `isValidSignature`/`validateUserOp` forwarded to a validator module chosen by signature bytes or nonce key without checking it is installed; module install/uninstall callable by anything other than the account itself via EntryPoint; executor modules with unrestricted `executeFromExecutor`; fallback handlers that call modules with `msg.sender` = account but trust ERC-2771-appended sender without checking caller is the account; `onUninstall` revert making a module impossible to remove.
- **Also check**: authorizations carried outside `userOpHash` and the EntryPoint nonce (an ERC-7579 enable-mode or module-install signature inside `userOp.signature`, a session-key grant, an ERC-1271 contract signer whose address is read from the signature bytes, Safe-style `v == 0`) must bind the account, chainId, a nonce, the module type id and the init data, and be tied to the userOp they ride in; the contract signer must also be checked against the owner set. Every verification branch for smart-contract signers must reach the same nonce consumption as the EOA branch, not `return true` before it. Re-check an ERC-7484 registry on every module invocation (validator, hook, fallback, executor), not only at install, and configure it before the bootstrap installs the first modules. Treat the account's `fallback()` as an unrestricted entry point: handlers it routes to must authorize the ERC-2771-appended sender, and handler selectors must not collide with the account's own functions. To confirm, replay one enable-mode signature after uninstall, on a second account or with another module type, and call `fallback()` from an arbitrary EOA (Biconomy Nexus Spearbit 2024-10 5.1.2, 5.1.3, 5.1.4, 5.2.6, https://cdn.cantina.xyz/reports/Biconomy-Spearbit-Security-Review-October-2024.pdf; Nexus CodeHawks H-02, H-03, https://github.com/bcnmy/nexus/blob/main/audits/CodeHawks-Cyfrin-Competition-170924.pdf; Biconomy C4 2023-01 H-04, https://github.com/code-423n4/2023-01-biconomy-findings/issues/175; Ambire C4 2023-05 M-01, https://github.com/code-423n4/2023-05-ambire-findings/issues/21; FastLane Atlas Spearbit 5.1.5, https://cdn.cantina.xyz/reports/Fastlane-Spearbit-Security-Review-April-2024.pdf).
- **How to confirm**: submit a userOp/1271 check naming an uninstalled attacker validator; call `installModule` directly; uninstall a module whose `onUninstall` reverts.
- **False positives**: reference implementations (Safe7579, Kernel, Nexus) with module registry/attestation checks; validator selection restricted to installed set.
- **Fix**: `require(_isValidatorInstalled(validator))` before delegating; `onlyEntryPointOrSelf` on module management; use `try` for `onUninstall` (ERC-7579 allows force removal) and an attested registry (ERC-7484).
- **Source**: pashov/skills@749903d attack-vectors #154 (MIT); ERC-7579 (https://eips.ethereum.org/EIPS/eip-7579); ERC-7484

### EVM-70 ERC-6492 verification executes arbitrary factory calls from the verifier · default P1
- **What to look for**: protocols that verify counterfactual signatures by unwrapping the ERC-6492 suffix and calling `factory.call(factoryCalldata)` from their own contract (which holds approvals/funds) → arbitrary call as the protocol (confused deputy); 6492 wrapper accepted for already-deployed accounts in a way that redeploys/changes state; verification done in a non-view path with side effects.
- **How to confirm**: build a 6492 signature whose `factory = token` and `factoryCalldata = transferFrom(victim, attacker, x)`; verify through the protocol.
- **False positives**: uses the reference `UniversalSigValidator` deployed separately (calls happen from that contract, which holds nothing) or OZ `SignatureChecker` without 6492.
- **Fix**: verify 6492 only via an isolated validator contract (`ValidateSigOffchain`/`UniversalSigValidator`), never from a contract holding assets; reject 6492 suffix in on-chain state-changing paths if not needed.
- **Source**: ERC-6492 (https://eips.ethereum.org/EIPS/eip-6492); W3-06

### EVM-71 ERC-1271 / dual-path signature checks replayable across accounts or delegates · default P1
- **What to look for**: smart account `isValidSignature(hash, sig)` that only checks `ECDSA.recover(hash, sig) == owner` without binding the account address — one EOA owning several accounts (or an EOA plus its 7702 delegate) makes a signature for account A valid for account B (permits, Permit2, orders); verifiers checking only ECDSA (ignoring 1271) or only 1271 for 7702-delegated EOAs, or accepting either path when the semantics differ (delegate B interprets a message signed under delegate A).
- **How to confirm**: two accounts with the same owner; sign a Permit2 permit for A and submit it as B.
- **False positives**: account rehashes with its own EIP-712 domain (ERC-7739 nested typed data, or Solady/Coinbase `replaySafeHash`); verifier uses `SignatureChecker.isValidSignatureNow`.
- **Fix**: `isValidSignature` validates `_hashTypedDataV4(keccak256(abi.encode(PARENT_TYPEHASH, hash)))` (ERC-7739 style) so the account address and chain are bound; integrators use `SignatureChecker`.
- **Source**: pashov/skills@749903d attack-vectors #13 (MIT); ERC-1271; ERC-7739 (https://eips.ethereum.org/EIPS/eip-7739); Alchemy LightAccount/Coinbase Smart Wallet replay-safe hash advisories

### R. Permit2 and allowance systems

### EVM-72 Permit2 signature transfers not bound to the protocol's intent · default P0 (P2 for nonce/deadline DoS variants)
- **What to look for**: `permitTransferFrom`/`permitWitnessTransferFrom` where `owner` is a parameter not tied to `msg.sender` or to the signed order, and `transferDetails.to`/`requestedAmount` comes from the caller; no witness, so a signed permit for "deposit" can be spent by any function that calls Permit2 with the same token; witness type string not matching the struct (signature never validates or validates a different struct); integrator-chosen unordered nonces that collide; `AllowanceTransfer.permit` called non-try so front-running it reverts the user tx; `sigDeadline` vs allowance `expiration` confused.
- **How to confirm**: take a user's valid PermitTransferFrom and submit it through another entry point/recipient; front-run `permit2.permit(...)` and replay the user tx.
- **False positives**: `owner == msg.sender` or witness includes the full order (recipient, amounts, nonce) with a correct `witnessTypeString`; permit wrapped in try/catch with allowance check.
- **Fix**:
  ```solidity
  PERMIT2.permitWitnessTransferFrom(permit, ISignatureTransfer.SignatureTransferDetails(address(this), amt),
      owner, keccak256(abi.encode(ORDER_TYPEHASH, order)), WITNESS_TYPE_STRING, sig);
  ```
- **Source**: Uniswap Permit2 docs (https://docs.uniswap.org/contracts/permit2/overview); W3-30, W3-32

### EVM-73 `transferFrom` with a caller-supplied `from` (ERC-20 allowance or Permit2 AllowanceTransfer) · default P0
- **What to look for**: router/zap/vault functions calling `token.safeTransferFrom(from, ...)` or `PERMIT2.transferFrom(from, to, amt, token)` where `from` is a parameter, decoded from swap-callback `data` (payer field in `uniswapV3SwapCallback`), or from a user-supplied order, without `from == msg.sender` or a signature; users have standing approvals/Permit2 allowances to that contract, so anyone can pull their tokens.
- **How to confirm**: victim approves router; attacker calls `router.deposit(from=victim, to=attacker)` or a swap whose callback data names victim as payer.
- **False positives**: `from` is always `msg.sender`, or a signed order/permit authorizes that exact pull.
- **Fix**: use `msg.sender` as payer; if a payer is encoded in callback data, it must be set by this contract in the same tx (transient/stored) and verified.
- **Source**: related to pashov/skills@749903d attack-vectors #190 (MIT); public incidents: SushiSwap RouteProcessor2 (2023), Dexible (2023); W3-06

### EVM-74 Standing approvals left on replaceable spenders · default P1
- **What to look for**: `approve(router/strategy/adapter, type(uint256).max)` at init or on first use, while the router/strategy address is admin-changeable; after a migration the old spender keeps the allowance; approvals granted to external protocols that are upgradeable or have arbitrary-call features; Permit2 allowances from protocol contracts with long `expiration`.
- **How to confirm**: list every `approve`/`forceApprove`/`PERMIT2.approve` and check whether it is revoked when the spender changes and whether the spender can call arbitrary targets.
- **False positives**: exact-amount approvals consumed in the same tx (`forceApprove(spender, amt)` then `forceApprove(spender, 0)`), immutable spender.
- **Fix**: approve exact amounts per operation and reset to 0; on `setRouter(new)` call `forceApprove(old, 0)`.
- **Source**: sec-web3-common refs/proto-vault-yield.md (approvals left after strategy migration); EVM-19

### AB. Safe modules and guards

### EVM-118 Safe modules and guards: module paths skip the guard and the nonce · default P1 (P0 when an unprivileged party can enable a module or call one that executes arbitrary transactions)
- **What to look for**: a Safe guard (`checkTransaction`/`checkAfterExecution`) used as the security control while modules call `execTransactionFromModule`, which runs without the guard (before Safe 1.5 module guards) and without consuming the Safe nonce; modules that accept arbitrary `to`/`data`/`operation` from a role weaker than the owners, or allow `DelegateCall`; `enableModule`/`setGuard`/`setFallbackHandler` reachable through a module or a delegatecall target; a guard whose `checkAfterExecution` reverts and bricks the Safe.
- **Also check**: a policy co-signer or guard must bind every `execTransaction` field, including `safeTxGas`, `baseGas`, `gasPrice`, `gasToken` and `refundReceiver`, or the operator pays itself a refund from the Safe; `checkAfterExecution` must assert that the module list, guard, fallback handler, owners and threshold are unchanged, not only that its own module is still enabled (Brahma Spearbit 5.1.3, https://cdn.cantina.xyz/reports/Brahma-Spearbit-Security-Review.pdf; Brahma C4 2023-10 M-02, https://github.com/code-423n4/2023-10-brahma-findings/issues/298).
- **How to confirm**: enumerate modules (`getModulesPaginated`) and their callers; from each module, try a transaction the guard forbids; check whether a module call with `operation = 1` can rewrite the Safe's owner or module storage.
- **False positives**: no modules, or modules that only perform fixed calls with fixed targets; a module guard (Safe 1.5+) covers module transactions.
- **Fix**: restrict modules to fixed targets and selectors, forbid `DelegateCall`, apply the same policy in the module as in the guard (or use a module guard), and gate module and guard changes behind the owners plus a delay.
- **Source**: Cyfrin audit-checklist SOL-Integrations-GS-1, SOL-Integrations-GS-2 (link only); Safe docs, Modules and Guards (https://docs.safe.global/advanced/smart-account-modules)
