# sec-web3-evm items: Uniswap v4 hooks, flash accounting and AMM details

Part of [sec-web3-evm](../SKILL.md). Its "Read first" section and hard defaults apply to every item here.

### N. Uniswap v4 hooks and flash accounting

### EVM-52 Hook entry points not restricted to PoolManager or not bound to the intended pools · default P0 (P2 when the hook holds no funds and keeps no per-pool state)
- **What to look for**: `beforeSwap`/`afterSwap`/`beforeAddLiquidity`/`afterRemoveLiquidity`/`beforeInitialize` etc. are `external` without `onlyPoolManager` (or without inheriting v4-periphery `BaseHook`, which adds it); state keyed only by `msg.sender` or kept in globals instead of `mapping(PoolId => ...)`; no `beforeInitialize` check, so anyone can create a pool (attacker tokens, attacker fee/tickSpacing) that uses the hook and corrupts shared state or pulls hook-held rewards.
- **How to confirm**: call each hook function directly from an EOA with a forged `PoolKey`; `poolManager.initialize(PoolKey({currency0: fakeA, currency1: fakeB, hooks: hook, ...}), price)` from an attacker and check whether that pool can claim rewards, change shared accounting, or drain the hook's balances.
- **False positives**: inherits `BaseHook` (`onlyPoolManager`) and `beforeInitialize` reverts unless `key` is on an allowlist or the hook is explicitly designed as stateless and multi-pool.
- **Fix**:
  ```solidity
  modifier onlyPoolManager() { require(msg.sender == address(poolManager)); _; }
  function beforeInitialize(address, PoolKey calldata key, uint160) external onlyPoolManager returns (bytes4) {
      require(allowedPool[key.toId()], "pool"); return this.beforeInitialize.selector;
  }
  ```
- **Source**: pashov/skills@749903d attack-vectors #218 (MIT); Uniswap v4 docs, Hooks (https://docs.uniswap.org/contracts/v4/concepts/hooks); v4-periphery BaseHook

### EVM-53 Hook return deltas and dynamic fees: unbounded or wrongly signed values · default P1 (P0 when a return delta can be set from caller-controlled input)
- **What to look for**: hooks with `beforeSwapReturnDelta`/`afterSwapReturnDelta`/`afterAddLiquidityReturnDelta` permissions that compute `BeforeSwapDelta`/`int128` deltas with the wrong sign (specified vs unspecified currency, exactInput vs exactOutput), from `hookData` supplied by the swapper, or without capping; custom-curve (NoOp) hooks that take the full input but under-deliver output; dynamic-fee hooks that return a fee override without `| LPFeeLibrary.OVERRIDE_FEE_FLAG` handling or above `MAX_LP_FEE`, or compute it from same-tx manipulable state (current tick, own balance).
- **How to confirm**: fuzz `zeroForOne × exactIn/exactOut × amount` through `PoolSwapTest` and assert the swapper's net deltas match the hook's documented curve; pass extreme `hookData`; check fee returned after a large same-block swap.
- **False positives**: hook takes no delta permissions; fee is a constant or read from a TWAP/admin storage with bounds.
- **Fix**: derive deltas only from `params` and hook-owned state, with explicit sign tests for all four swap modes; `require(fee <= MAX_FEE)`; never let `hookData` decide amounts without a signature from a trusted party.
- **Source**: Uniswap v4 docs (Hook deltas, Dynamic fees) https://docs.uniswap.org/contracts/v4/concepts/hooks

### EVM-54 Flash accounting: unsettled deltas, sync/settle ordering, and `balanceOf` in hooks or lockers · default P1
- **What to look for**: inside `unlockCallback`, code that `take`s before checking the amount owed, calls `settle()` without a preceding `sync(currency)` (or transfers before `sync`), settles native ETH with the wrong `msg.value`, relies on `poolManager.balanceOf`/ERC-6909 claims of a shared address, or measures its own `balanceOf(address(this))` to compute fees/rewards (donatable via direct transfer or `poolManager.donate`). Lockers that let a user-supplied callback run while the protocol's deltas are open.
- **How to confirm**: trace each currency's delta to zero at callback end; write a test that donates to the hook/pool between steps and compare computed fees; for ETH, pay extra/less `msg.value` and see who keeps the difference.
- **False positives**: uses v4-periphery `PositionManager`/`V4Router` actions for settlement; accounting uses internal counters, not balances.
- **Fix**: `poolManager.sync(c); c.transfer(address(poolManager), amt); poolManager.settle();` in that order; internal accounting instead of `balanceOf`; never expose a user callback while deltas are non-zero.
- **Source**: pashov/skills@749903d attack-vectors #218 (MIT); Uniswap v4 docs, Flash Accounting (https://docs.uniswap.org/contracts/v4/concepts/flash-accounting)

### EVM-55 Hook can trap LP funds or brick the pool · default P1
- **What to look for**: `beforeRemoveLiquidity`/`afterRemoveLiquidity`/`beforeSwap` can revert on conditions an LP cannot fix (paused flag, oracle failure, external call, unbounded loop, owner-gated allowlist); hook is upgradeable or has mutable logic so behaviour can change after LPs deposit; hook address permission bits (lowest 14 bits) do not match `getHookPermissions()` (mined with wrong flags, so some callbacks never fire and invariants the hook relies on silently break).
- **How to confirm**: make every external dependency of the hook revert and try `modifyLiquidity` with negative delta; `Hooks.validateHookPermissions(hook, perms)` in a test against the deployed address; check proxy/admin on the hook.
- **False positives**: remove-liquidity callbacks are absent or cannot revert; hook immutable and audited as such.
- **Fix**: never revert in remove-liquidity paths except on true invariant violations; wrap external calls in try/catch; assert permissions in the constructor (`Hooks.validateHookPermissions(IHooks(address(this)), getHookPermissions())`).
- **Source**: Uniswap v4 docs (Hook permissions / address flags); Uniswap v4 security considerations (https://docs.uniswap.org/contracts/v4/security)

### EVM-56 Hook identifies the user via `sender`/`msg.sender`/`tx.origin` · default P1
- **What to look for**: hook callbacks receive `sender` = the router/locker that called `PoolManager`, not the end user; hooks that grant rewards, points, allowlists, fee discounts, or per-user limits by `sender`, `tx.origin` or an address decoded from `hookData` without authenticating it.
- **How to confirm**: swap through the public `V4Router`/Universal Router as the attacker and check whose account is credited; pass a victim address in `hookData`.
- **False positives**: hook trusts `sender` only when it is an allowlisted router that itself attests the user (e.g. `msgSender()` on a trusted router), or the hook is user-agnostic.
- **Fix**: allowlist routers and read the user from a trusted router interface, or require a signature in `hookData` bound to user, pool and deadline.
- **Source**: Uniswap v4 docs (Hooks: `sender` semantics); EVM-13 / EVM-38 for tx.origin

### Y. AMM / DEX on EVM

### EVM-110 JIT liquidity and fee-growth capture in concentrated-liquidity pools and hooks · default P2 (P1 for custom fee/reward accounting that credits pre-existing fees)
- **What to look for**: custom CL/fee accounting where a position added at a tick boundary (or atomically within flash accounting / an unlock callback) receives fees accrued before it existed (wrong `feeGrowthInsideLast` init, outside-value flip on crossing not mirrored); fee/reward increments `fee << 128 / liquidity` rounding to 0 for existing LPs when a huge JIT position inflates liquidity; LP reward programs paid by instantaneous liquidity share; deterministic flows (TWAMM virtual orders, keeper rebalances, oracle-triggered swaps) that JIT providers can front-run without mempool visibility.
- **Also check**: lump value events captured by capital moved in just before: a protocol-triggered `PoolManager.donate` (or any lump distribution to in-range LPs) can be sandwiched with JIT liquidity, so stream it or cap it per block; in aggregator vaults with public deposit and withdraw queue order, an attacker moves capital so other depositors carry a known pending loss in an underlying pool, so realise losses before reallocation or charge an exit fee (W3-70) (Flayer Sherlock H-20, https://github.com/sherlock-audit/2024-08-flayer-judging/issues/615; Sentiment v2 Sherlock M-20, https://github.com/sherlock-audit/2024-08-sentiment-v2-judging/issues/564).
- **How to confirm**: test add-liquidity → swap through range → remove in one tx and compare fees with a passive LP; add a position exactly at the current tick boundary before a crossing and check claimable fees.
- **False positives**: canonical Uniswap v3/v4 fee math unmodified; rewards time-weighted (seconds-per-liquidity) or with min hold; protocol accepts JIT by design.
- **Fix**: initialize `feeGrowthInsideLast` from current inside growth; time-weight rewards (`secondsPerLiquidityInside`); min-hold or withdrawal fee for positions younger than N blocks.
- **Source**: pashov/skills@749903d attack-vectors #6, #14, #16, #56, #136 (MIT); Uniswap v3 whitepaper §6.3 (fee growth outside)

### EVM-111 Uniswap v3/v4 position NFT integrations: stale fees, collection and ownership · default P1
- **What to look for**: valuing or distributing a position's fees from `positions(tokenId).tokensOwed*` without first poking (`decreaseLiquidity(0)`/`collect` in v3; `modifyLiquidity` with 0 delta in v4) → stale/underestimated fees; `decreaseLiquidity` without `collect` (tokens stay in NonfungiblePositionManager); `collect` with `recipient` not the protocol; position principal computed at `slot0` price (EVM-44); position NFT accepted without checking `pool/token0/token1/fee` match the market; approvals on position NFTs left to operators.
- **How to confirm**: accrue fees via swaps, then read the protocol's valuation before/after a poke; liquidate/withdraw and check where collected tokens end up.
- **False positives**: protocol calls `collect` with `amount0Max = type(uint128).max` after poke and values with TWAP.
- **Fix**: poke then `collect(CollectParams(tokenId, address(this), type(uint128).max, type(uint128).max))`; validate position metadata against the allowed pool.
- **Source**: Uniswap v3-periphery NonfungiblePositionManager source (https://github.com/Uniswap/v3-periphery/blob/main/contracts/NonfungiblePositionManager.sol)

### EVM-112 Tick and range math in custom concentrated-liquidity code · default P1 (P0 when liquidity can be double counted)
- **What to look for**: ticks not aligned to `tickSpacing` or outside `MIN_TICK/MAX_TICK`; `tickLower >= tickUpper` accepted; crossing logic using `<` vs `<=` at the exact boundary price (sqrtPrice == boundary) so `liquidityNet` is applied twice or never (KyberSwap Elastic class); `int24` ↔ `int256` casts losing sign (EVM-28); `liquidityNet` overflow on `int128`; swap step rounding favouring the trader at the boundary.
- **Also check**: custom hooks or forks that keep their own per-tick reward or fee `growthOutside` must initialize it the Uniswap way (all growth so far assigned to outside when the tick is at or below the current tick, none otherwise) and only when the tick goes from uninitialized to initialized; re-initializing a tick that several new positions share in one block makes them start with accrued rewards (Sorella Angstrom Spearbit 2024-10 5.1.1, https://cdn.cantina.xyz/reports/Sorella-Spearbit-Security-Review-October-2024.pdf).
- **How to confirm**: fuzz swaps that land exactly on initialized tick boundaries back and forth and assert pool liquidity equals the sum of in-range positions; compare against Uniswap v3 reference math.
- **False positives**: canonical TickMath/SqrtPriceMath/SwapMath unmodified.
- **Fix**: reuse canonical libraries; invariant test "active liquidity == Σ in-range position liquidity" after every swap.
- **Source**: related to pashov/skills@749903d attack-vectors #6 (MIT); KyberSwap Elastic post-mortem (2023) (https://blog.kyberswap.com/post-mortem-kyberswap-elastic-exploit/)

### EVM-113 Uniswap V2-style fork: cumulative price and reserve update bugs · default P1
- **What to look for**: fork compiled with Solidity 0.8 without `unchecked` around `price0CumulativeLast += ...`/`timeElapsed = blockTimestamp - blockTimestampLast` (designed to overflow → pool bricks on overflow); `sync()`/`skim()` or custom fee-on-transfer paths updating reserves without `_update` accumulating the TWAP first; `uint32` timestamp handling changed; `MINIMUM_LIQUIDITY` removed; fee constant changed on one side of the K check (W3-69).
- **How to confirm**: diff against UniswapV2Pair; fuzz with large reserves/time jumps (`vm.warp(type(uint32).max)`); call `sync` after donation and read cumulative prices.
- **False positives**: unchanged V2 code under 0.5.16; oracles not used.
- **Fix**: wrap cumulative/timestamp math in `unchecked`; every reserve write goes through `_update(balance0, balance1, r0, r1)`.
- **Source**: pashov/skills@749903d attack-vectors #19 (MIT); Uniswap V2 core (UniswapV2Pair._update)

### EVM-114 Swap partial fills from price limits not handled · default P2 (P1 when leftover input is claimable by others)
- **What to look for**: integrations calling v3/v4 `swap` with a `sqrtPriceLimitX96` (or v4 `sqrtPriceLimitX96`, Curve/Balancer limits) that can stop the swap early while the code assumes the full `amountIn` was consumed: unspent input stays in the contract (later swept by anyone or credited to the wrong user), accounting records the requested amount, or `exactOutput` receives less than requested without revert.
- **How to confirm**: set a tight limit in a fork test and compare actual deltas (`amount0`, `amount1`) with the amounts the protocol records/refunds.
- **False positives**: limit set to `MIN_SQRT_PRICE+1`/`MAX_SQRT_PRICE-1` with a minOut check, or the code uses returned deltas and refunds the remainder.
- **Fix**: use returned deltas for accounting; refund unused input; `require(-amountOut >= minOut)`.
- **Source**: Uniswap v3 core `IUniswapV3PoolActions.swap` docs
