# sec-web3-evm items: identity, permissions and signatures

Part of [sec-web3-evm](../SKILL.md). Its "Read first" section and hard defaults apply to every item here.

### C. Identity and permissions (EVM-specific)

### EVM-13 Authorization with `tx.origin` · default P1
- **What to look for**: `require(tx.origin == owner)`; after a user is tricked into calling a malicious contract, the malicious contract acts as the user.
- **How to confirm**: an intermediate contract forwarding the call to the target function still passes the check.
- **False positives**: `tx.origin` used only for logging or gas accounting.
- **Fix**: `require(msg.sender == owner)`.
- **Source**: SWC-115

### EVM-14 ERC-2771 meta-transactions + Multicall address spoofing · default P0
- **What to look for**: the contract inherits both `ERC2771Context` and `Multicall` (delegatecall to itself); `_msgSender()` takes the address from the end of calldata, so an attacker can append an arbitrary address to multicall subcalls; some code uses `msg.sender` and some uses `_msgSender()`.
- **Also check**: any self-`delegatecall` batching (custom `multicall`, `batch`, `aggregate`), not only OZ `Multicall`: through the batch a relayed request wraps subcalls that carry any appended address, and the OZ ≥ 4.9.4 / 5.0.1 fix covers only OZ's own `Multicall`, so custom batching must re-append `_msgSender()` to each subcall or reject forwarder calls (OpenZeppelin disclosure, https://www.openzeppelin.com/news/arbitrary-address-spoofing-vulnerability-erc2771context-multicall-public-disclosure). The same forgery works for any check of the form `msg.sender == trustedContract` plus identity read from appended calldata whenever untrusted code runs by delegatecall in the trusted contract's context (FastLane Atlas Spearbit 5.1.2, https://cdn.cantina.xyz/reports/Fastlane-Spearbit-Security-Review-April-2024.pdf).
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

### E. Signatures and hashing

### EVM-21 `ecrecover` returning the zero address not checked · default P0
- **What to look for**: `ecrecover` returns `address(0)` for invalid signatures; if `signer` is uninitialized (default 0) or can be set to 0, any signature passes.
- **Also check**: precompile calls (`ecrecover`, `sha256`, `modexp`, BLS/pairing precompiles) made through low-level `staticcall` return success with empty data on bad input; check `returndatasize()` and the output length.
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
- **Also check**: a cached domain separator must be rebuilt when the name or version used in it can change, not only when `block.chainid` changes (Connext Spearbit 5.2.1, https://cdn.cantina.xyz/reports/ConnextNxtp-Spearbit-Security-Review.pdf).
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

### AA. Modifiers and inheritance

### EVM-117 Modifier order and inheritance linearization change what runs first · default P2 (P1 when an external call in an earlier modifier reenters before the lock, or a shadowed guard is skipped)
- **What to look for**: `nonReentrant` placed after a modifier that makes an external call (oracle update, `updateReward` hitting a token hook, `whenNotPaused` reading another contract), so that call runs before the lock; multiple inheritance where C3 linearization picks a different override than the author expects and the `super` chain skips a base hook; state variables or functions shadowed in a child (pre-0.6 shadowing, or a child declaring its own `owner`/`paused`); functions or state left at default visibility in old compilers.
- **How to confirm**: list each function's modifiers in order and mark the ones that call out; print the linearized order with `slither . --print inheritance-graph` and check that every override calls `super` where the base has side effects; `slither --detect shadowing-state,shadowing-local`.
- **False positives**: `nonReentrant` is the first modifier, or no earlier modifier calls out; overrides are `final` in effect and documented.
- **Fix**: put `nonReentrant` first; call `super` in every override of a base hook; rename instead of shadowing; explicit visibility everywhere.
- **Source**: Cyfrin audit-checklist SOL-Heuristics-4, SOL-Basics-Inheritance-4 (link only); OWASP SCWE-045, SCWE-064 (link only); Solidity docs, Inheritance and modifiers
