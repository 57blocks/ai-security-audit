# sec-web3-evm items: block properties, arithmetic, storage and data

Part of [sec-web3-evm](../SKILL.md). Its "Read first" section and hard defaults apply to every item here.

### F. Block properties

### EVM-26 Randomness from block properties · default P1
- **What to look for**: `keccak256(block.timestamp, block.prevrandao, msg.sender)` or `blockhash` determines lotteries/rarity; an attacker contract can compute the result in the same transaction and execute only when favorable, or revert and retry. On L2s `prevrandao` may be a constant.
- **How to confirm**: write an attacker contract that precomputes the result and reverts on failure.
- **False positives**: the result has no economic value.
- **Fix**: Chainlink VRF (request and fulfillment in two transactions; the fulfillment callback must not revert); or commit-reveal + a future block.
- **Source**: SWC-120

### EVM-27 L2 / time-related assumptions · default P2
- **What to look for**: on Arbitrum `block.number` returns an approximate L1 block number; estimating time from block counts; exact equality or very short windows on `block.timestamp`; block times differ across chains.
- **Also check**: Short time windows (auctions, liquidation grace periods, challenge windows of minutes) can be blocked by block stuffing; size windows so filling every block for the duration is uneconomic (pashov #90).
- **How to confirm**: check the semantics of `block.number` against the target chain's documentation.
- **False positives**: deployed only on a single L1 with long enough windows.
- **Fix**: time with `block.timestamp`, windows of minutes or more; configure parameters per chain for multi-chain deployments.
- **Source**: SWC-116; Arbitrum / OP Stack developer docs

### G. Arithmetic and types

### EVM-28 Unsafe type casts · default P1
- **What to look for**: `uint128(x)`, `uint64(x)` truncate silently (0.8 does not check explicit casts); `int256(u)` becomes negative when u > int max; `uint256(i)` turns negatives into huge values; `int24` tick round trips lose the sign.
- **Also check**: Arithmetic on narrow types happens in the narrow type before widening (`uint256 r = a * b` with `uint8 a, b`): it reverts under checked math (DoS) and wraps inside `unchecked`; cast operands first, `uint256(a) * b` (pashov #26).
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

### J. Storage and data

### EVM-36 Storage deletion and array operation pitfalls · default P2
- **What to look for**: `delete s` does not clear mappings inside a struct; swap-and-pop deletion changes other elements' indices while an external `indexOf` is not updated; assigning `array.length` (old versions).
- **Also check**: `delete arr[i]` zeroes the element but keeps the length, leaving a zero-address/zero-amount entry that later loops treat as valid; use swap-and-pop or skip zero entries (pashov #46).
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

### AC. Randomness services

### EVM-119 Chainlink VRF integration: re-request, confirmations, subscription and callback gas · default P1 (P2 when only liveness is affected)
- **What to look for**: the requester can cancel, re-request or skip after seeing the result (e.g. a game where the player reverts or re-rolls); `requestConfirmations` lower than the chain's realistic reorg depth; `fulfillRandomWords` that reverts or uses more than `callbackGasLimit` (the request is never fulfilled and the stake is stuck); an unfunded or admin-cancellable subscription leaving requests pending with funds locked; using the same random word for several outcomes without deriving independent values; anyone able to call the fulfil path (not via the coordinator).
- **How to confirm**: trace each request from creation to fulfilment and list who can act in between; make `fulfillRandomWords` revert in a test and check what state remains; check confirmations against the target chain.
- **False positives**: bets are locked at request time and cannot be changed or cancelled until fulfilment; fulfilment only stores the word and a separate call settles; a timeout refund path exists.
- **Fix**: lock all inputs at request time, keep `fulfillRandomWords` minimal and non-reverting, derive values with `keccak256(abi.encode(word, i))`, add a refund path for unfulfilled requests, and choose confirmations per chain.
- **Source**: Cyfrin audit-checklist SOL-Integrations-Chainlink-VRF-1..4 (link only); Chainlink VRF v2.5 security considerations (https://docs.chain.link/vrf/v2-5/security)
