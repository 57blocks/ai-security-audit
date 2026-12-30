# sec-web3-evm items: inline assembly, low-level encoding and Vyper

Part of [sec-web3-evm](../SKILL.md). Its "Read first" section and hard defaults apply to every item here.

### T. Inline assembly / Yul and low-level encoding

### EVM-82 Unclean high bits and signedness errors in assembly · default P1
- **What to look for**: `calldataload`/`sload`/`mload` values used as `address`/`uintN`/`bool`/`intN` without masking (`and(x, 0xff..ff)`) or sign extension; `shr`/`lt`/`gt`/`div` on signed values (should be `sar`/`slt`/`sgt`/`sdiv`); packed-slot reads (`shr(offset, sload(s))`) without masking the width; values returned from assembly into typed Solidity variables while dirty (comparisons and mapping keys differ).
- **How to confirm**: craft calldata with garbage in the upper 12 bytes of an address argument or negative ticks/ints, and compare results with a pure-Solidity reference implementation (differential fuzz).
- **False positives**: `shr(96, calldataload(x))` for addresses; explicit masks/`signextend(byteIndex, x)` everywhere; operands produced by Solidity expressions (already clean).
- **Fix**: `let a := and(calldataload(4), 0xffffffffffffffffffffffffffffffffffffffff)`; `let t := signextend(2, raw)` for int24; signed opcodes for signed math.
- **Source**: pashov/skills@749903d attack-vectors #24, #29 (MIT); Solidity docs, Inline Assembly / Conventions (https://docs.soliditylang.org/en/latest/assembly.html)

### EVM-83 Memory safety: free memory pointer, scratch space, partial writes · default P1
- **What to look for**: assembly writing at fixed offsets (`mstore(0x80, ...)`) without honouring `mload(0x40)`, or setting `0x40` to a wrong value; blocks marked `memory-safe` that are not; data left in scratch space (`0x00`–`0x3f`) and read in a later block after Solidity code (`keccak256`, `abi.encode`) has overwritten it; zero slot `0x60` overwritten and not restored; `mstore8` loops building byte strings without zeroing the word, then hashing/returning the full word.
- **How to confirm**: compare outputs with a Solidity reference under fuzzing; build with and without `--via-ir`/optimizer and diff; inspect each assembly block's memory touch range.
- **False positives**: block reads `0x40`, writes above it and bumps it; scratch used only within one contiguous block; Solady-style audited helpers.
- **Fix**: allocate via `let p := mload(0x40) ... mstore(0x40, add(p, size))`; restore `0x60` to 0 if used; zero words before `mstore8`.
- **Source**: pashov/skills@749903d attack-vectors #69, #197, #211 (MIT); Solidity docs, Memory safety (https://docs.soliditylang.org/en/latest/assembly.html#memory-safety)

### EVM-84 Unchecked arithmetic and division by zero inside Yul · default P1
- **What to look for**: `add`/`sub`/`mul` in assembly wrap silently even in 0.8; `div`/`mod`/`sdiv` by zero return 0 instead of reverting; hand-written `mulDiv`/fixed-point/sqrt/exp code; `sub(a, b)` used as a length or amount.
- **How to confirm**: fuzz the function against a checked Solidity version with edge inputs (0, max, divisor 0).
- **False positives**: explicit overflow checks (`if gt(...) { revert }`), denominators validated; audited libraries (Solady FixedPointMathLib, PRBMath).
- **Fix**: `if iszero(d) { revert(0,0) }`; `if lt(a, b) { revert(0,0) }` before `sub`; prefer library `mulDiv`.
- **Source**: pashov/skills@749903d attack-vectors #161 (MIT); Solidity docs (Yul arithmetic semantics)

### EVM-85 Hand-rolled calldata parsing: hard-coded offsets, out-of-bounds reads, non-canonical encodings · default P1 (P0 when it bypasses an authorization or dedup check)
- **What to look for**: `calldataload(<constant>)` assuming standard ABI layout for dynamic types (attacker supplies different offset pointers so the checked value and the decoded value differ); index-based `calldataload(add(4, mul(i, 32)))` without bounds — past `calldatasize()` reads zeros silently; dedup/replay keys built from `keccak256(msg.data)` or raw `bytes` (many encodings decode to the same values); selector/permission checks on `data[:4]` while execution decodes elsewhere.
- **Also check**: Signature or proof encodings whose flag bits choose which checks run (checkpointer or config snapshot, nested signer, chained mode): every flag combination must still run the mandatory checks; a cleared flag that skips a lookup and leaves its result zero must not turn a later `!= 0` check into a pass (Sequence H-01 https://code4rena.com/reports/2025-10-sequence).
- **How to confirm**: craft calldata with shifted offset pointers or trailing garbage and check that the validated value differs from the executed one; call with truncated calldata.
- **False positives**: parameters decoded via `abi.decode`/typed calldata (compiler checks); explicit `calldatasize()` validation; keys hash decoded params.
- **Fix**: decode with Solidity; if assembly is necessary, read the offset pointer and validate `offset + len <= calldatasize()`; dedup on `keccak256(abi.encode(decoded...))` or nonces.
- **Source**: pashov/skills@749903d attack-vectors #67, #179, #186 (MIT); Solidity ABI spec (https://docs.soliditylang.org/en/latest/abi-spec.html)

### EVM-86 Assembly call/create results and return data not handled · default P1
- **What to look for**: `call`/`staticcall`/`delegatecall` result not checked or reverts not bubbled (custom proxy fallback missing `calldatacopy`/`returndatacopy`/`switch result`); return buffer read with `mload(ptr)` without `returndatasize() >= 32` (codeless targets leave stale memory that looks like `true`); `returndatasize()` used as a cheap zero after an external call has happened; `create`/`create2` returning `address(0)` on failure not checked and the zero address stored/used.
- **How to confirm**: point the call at an EOA, at a contract returning 0 bytes, and at one reverting with data; force `create2` collision/insufficient balance; check outcomes.
- **False positives**: complete OZ `Proxy._delegate` pattern; Solady `SafeTransferLib`-style checks of `returndatasize`/`extcodesize`; `if iszero(addr) { revert }` after create.
- **Fix**:
  ```solidity
  let ok := call(gas(), t, 0, p, n, 0, 0x20)
  if iszero(and(ok, or(iszero(returndatasize()), and(gt(returndatasize(), 31), eq(mload(0), 1))))) { revert(0, 0) }
  if iszero(extcodesize(t)) { revert(0, 0) }
  ```
- **Source**: pashov/skills@749903d attack-vectors #44, #123, #129, #231 (MIT); OpenZeppelin Proxy.sol

### EVM-87 `sstore` to a computed slot from user input · default P0
- **What to look for**: `sstore(slot, v)` where slot comes from parameters (key/offset/index) without namespace hashing or bounds; generic "setStorage(bytes32 slot, bytes32 val)" utilities reachable by non-admins; manual mapping/array slot math (`add(base, index)`) where index is user-controlled and can reach EIP-1967 or owner slots; pre-0.6 `arr.length` manipulation.
- **How to confirm**: compute the slot of `owner`/implementation and attempt to reach it through the parameter.
- **False positives**: slot is a constant or derived as `keccak256(abi.encode(key, base))` with a fixed base.
- **Fix**: derive slots with keccak over a constant namespace; never expose raw slot writes.
- **Source**: pashov/skills@749903d attack-vectors #226 (MIT); SWC-124

### EVM-88 Low-level call encoding mismatches (`encodeWithSignature`/`encodeWithSelector`) · default P2 (P1 when the mismatch silently hits a fallback that succeeds)
- **What to look for**: `abi.encodeWithSignature("transfer(address,uint)")` (must be canonical `uint256`, no spaces), wrong argument types/order vs the target ABI, hard-coded `bytes4` constants that do not match; target with a `fallback` (proxies, WETH) returns success for the wrong selector; `abi.decode` of untrusted return data reverting instead of being handled.
- **Also check**: Interfaces declared for public getters of arrays or `mapping(k => T[])` must take the index argument(s); an interface declaring the whole array as the return value encodes a different selector and always reverts (Hybra Finance M-07 https://code4rena.com/reports/2025-10-hybra-finance).
- **How to confirm**: `cast sig "<sig>"` for every string; compare selectors against the target ABI; test the call against the real target on a fork.
- **False positives**: `abi.encodeCall(IFace.fn, (args))` (type-checked) used.
- **Fix**: replace with `abi.encodeCall`; decode untrusted returns behind length checks.
- **Source**: Solidity docs (`abi.encodeCall`, ABI encoding functions)

### EVM-124 Early exit or early delete skips the code that was meant to run next · default P1 (P0 when the skipped code is an authorization, a hook post-check or a burn)
- **What to look for**: assembly `return(p, s)` or `stop()` inside a function wrapped by a modifier with tail code (a hook `postCheck`, a reentrancy unlock, an invariant check): the call frame ends and the modifier tail never runs. `return` used where `revert` was meant after a failed inner call, so the outer call succeeds and keeps earlier state changes. `delete record` (or a write through a storage pointer to it) before its fields are read, so a later burn or transfer uses 0. A loop counter advanced in only one branch, so a `continue` path spins or skips the intended index.
- **How to confirm**: call the wrapped function and assert the modifier's post-condition ran; force the inner call to fail and check that state rolled back; assert the burn amount is non-zero after a redemption.
- **False positives**: assembly `return` in a function with no modifier tail and no later logic (a proxy `fallback`).
- **Fix**: end assembly blocks with a value left on the stack and return from Solidity; revert, not return, on inner failure; copy record fields to memory before `delete`; advance loop counters in one place.
- **Source**: Biconomy Nexus Spearbit 5.1.1, https://cdn.cantina.xyz/reports/Biconomy-Spearbit-Security-Review-October-2024.pdf; Sorella Angstrom Spearbit 2024-10 5.1.3, https://cdn.cantina.xyz/reports/Sorella-Spearbit-Security-Review-October-2024.pdf; RestakeFi OpenZeppelin C-02, https://www.openzeppelin.com/news/restakefi-audit; EigenLayer C4 2023-04 H-02, https://github.com/code-423n4/2023-04-eigenlayer-findings/issues/205

### U. Vyper

### EVM-89 Vyper `@nonreentrant` key and version semantics · default P1
- **What to look for**: Vyper < 0.4 `@nonreentrant("key")` locks are per key: functions with different keys (or no decorator) do not protect each other, giving cross-function reentrancy; view functions without the lock (read-only reentrancy, cf. Curve `get_virtual_price`); Vyper 0.4 uses a single global lock (`#pragma nonreentrancy on` changes defaults) — mixed assumptions after upgrade; affected compiler versions 0.2.15/0.2.16/0.3.0 (see EVM-50).
- **How to confirm**: list all external functions with their lock key; reenter from a callback into a function with a different key.
- **False positives**: one shared key on all state-changing and price-view functions; compiler ≥ 0.3.1 (or 0.4 with global lock) verified.
- **Fix**: use one lock key for all mutating functions (pre-0.4) or the global lock (0.4); expose lock-checking views.
- **Source**: Vyper docs, Re-entrancy locks (https://docs.vyperlang.org/en/stable/control-structures.html#nonreentrant); Vyper security advisory GHSA-5824-cm3x-3c38 (2023)

### EVM-90 Vyper `raw_call`/`send` failure semantics and default return handling · default P1
- **What to look for**: `raw_call(..., revert_on_failure=False)` whose returned bool is ignored; `raw_call` with `max_outsize` smaller than actual return (silently truncated) or decoding a non-bool return as success; `send()` (2300 gas) to contracts/multisigs; `extcall`/interface calls on tokens with missing return values (Vyper's `default_return_value=True` needed for USDT-style tokens); `create_minimal_proxy_to`/`create_copy_of` targets uninitialized (see EVM-97).
- **How to confirm**: test with a reverting target, a USDT-style token, and a Safe recipient.
- **False positives**: `success: bool = raw_call(...)` checked; `default_return_value=True` on token calls; `raw_call(to, b"", value=x)` with revert_on_failure default True.
- **Fix**: `assert extcall token.transfer(to, amt, default_return_value=True)`; check `raw_call` success and returned length.
- **Source**: Vyper docs, Built-in functions (`raw_call`, `send`, `default_return_value`) (https://docs.vyperlang.org/en/stable/built-in-functions.html)

### EVM-91 Vyper arithmetic and builtin semantics differ from Solidity · default P2
- **What to look for**: `//` on signed ints rounds toward zero (not floor), `%` sign follows dividend; `unsafe_add/sub/mul/div` wrap; `convert()` behaviour on narrowing and `bytes32 → address`; `empty()` defaults; `isqrt`/`sqrt` rounding; argument evaluation order with side effects; `DynArray` bounds at compile time; ported Solidity math (ticks, fixed point) not adjusted.
- **How to confirm**: differential-fuzz Vyper math against a Solidity/Python reference including negative inputs.
- **False positives**: only unsigned math; library from audited source (snekmate).
- **Fix**: explicit floor handling for signed division; avoid `unsafe_*` unless proven; cross-check with reference implementation.
- **Source**: Vyper docs, Types/Integer semantics (https://docs.vyperlang.org/en/stable/types.html)
