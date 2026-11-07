---
name: sec-web3-common
description: >-
  Chain-agnostic smart contract security checklist: access control, upgrades/initialization, oracle and price manipulation, precision and rounding, accounting invariants, signature replay, MEV/slippage, DoS, external calls, centralization and keys, pausing, events, cross-chain messages, token compatibility. Load when writing or auditing contracts on any chain (EVM/Solana/Move/Soroban/TON) or reviewing DeFi designs; for EVM details see sec-web3-evm.
user-invocable: false
---

# sec-web3-common · Chain-agnostic contract security

## Scope
Chain-agnostic issues in the **design, coding, and audit** phases of any on-chain program that holds or moves assets (EVM, Solana, Move, Soroban, TON, etc.). Example code is written in Solidity; the concepts hold on every chain.

## Read first
- Severity definitions: [severity.md](../sec-core/severity.md) (contracts follow Immunefi v2.3: direct theft or permanent freezing of funds = P0).
- Load per chain as well: `sec-web3-evm` (Solidity/EVM), `sec-web3-solana`, `sec-web3-soroban`, etc. (where they exist).
- Load `refs/proto-*.md` per protocol type (see "Protocol types" at the end).

## Hard defaults when writing code (AI-generated code must follow these)
1. Every state-changing external function starts with permission/precondition checks, then logic; funds-handling functions default to `nonReentrant` + CEI.
2. Never use spot prices (spot / reserves / slot0) for any valuation; external prices must be checked for freshness, sign, and precision.
3. Every swap / exchange / share deposit-withdraw interface takes a **caller-supplied** `minOut` and `deadline`.
4. Do accounting with the amount actually received (balance delta) and internal variables; do not derive shares from `balanceOf(this)`.
5. Signatures must bind `nonce + chainId + contract address + all business parameters + expiry`.
6. Privileged operations go through multisig + timelock and emit events; deployment and initialization happen in the same transaction.

---

## Checklist

### A. Access control and privileged roles

### W3-01 Sensitive function missing access control · default P0
- **What to look for**: functions that change critical state or move assets, such as `mint`/`burn`/`withdraw`/`set*`/`upgrade`/`sweep`/`rescue`/`initialize`, with no permission check at all; `public` internal helpers exposed by mistake.
- **How to confirm**: list every external/public entry point and call each from "an arbitrary address"; check whether it can change the owner, fee rate, oracle address, or move assets out.
- **False positives**: the function acts only on `msg.sender`'s own assets and has a balance check.
- **Fix**: `function setOracle(address o) external onlyRole(ADMIN_ROLE) { ... }`; deny by default and list allowed roles explicitly.
- **Source**: pashov/skills@eacfc09b solidity-auditor/access-control-agent; SWC-105/106

### W3-02 Multiple write paths to the same state with inconsistent permissions · default P0
- **What to look for**: variable X is written by function A (`onlyOwner`) and by function B (unprotected or weaker protection); an inherited/overridden function drops the parent's guard; an internal function is reused by entry points with different guards.
- **How to confirm**: for each storage variable list all write paths, take the weakest one, and check whether a normal user can reach it.
- **False positives**: the weak entry point's write is tightly constrained (can only decrease, can only write the caller's own entry).
- **Fix**: funnel critical writes into one guarded internal function; when auditing, check per "variable", not per "function".
- **Source**: pashov/skills@eacfc09b solidity-auditor/access-control-agent (inconsistent guards)

### W3-03 Roles can escalate themselves / role admin chain too broad · default P1
- **What to look for**: an operational role is its own admin role (can grant itself or others higher roles); a `grantRole` chain leads from a low-privilege role to `DEFAULT_ADMIN_ROLE`; keepers can modify the keeper list.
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
  - **Multisig/threshold variant · default P1**: the multisig/governance threshold (threshold/quorum) is checked only against the upper bound (`≤ number of signers`) and not the lower bound, or is checked in only one place: when it is set to 0, set above the number of signers, or signers are removed until the count drops below the threshold, the executor (multisig wallet, governance executor) can never reach the threshold for later orders, and all funds and permissions it holds are frozen permanently; the exact consequence depends on the vote-counting implementation, and in some implementations 0 actually means no signatures are needed (see [refs/proto-multisig.md](refs/proto-multisig.md)). The parameter change itself requires quorum, but signers can hardly foresee the consequence and there is no recovery path, so do not downgrade it as "privileged misconfiguration"; only downgrade to P2 when the missing validation is in deployment parameters and the problem would be noticed immediately after deployment and redeployed.
- **How to confirm**: after renounce, can you still unpause, upgrade, or rescue funds? At initialization, parameter change, and signer removal, construct `threshold = 0` / `threshold > signers` / `signers < threshold` after removal respectively, and check whether it is accepted and whether any order can still execute afterwards.
- **False positives**: the project explicitly requires "immutable after decentralization", and the pause/funds paths do not depend on the owner.
- **Fix**: `function renounceOwnership() public pure override { revert(); }`; or use `AccessControlDefaultAdminRules`; threshold `require(1 <= threshold && threshold <= signers.length)`.
- **Source**: pashov/skills@eacfc09b solidity-auditor/access-control-agent (renounceRole); bench ton-2 TOB-1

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
- **How to confirm**: compare old and new storage layouts (`forge inspect X storageLayout`, Anchor account schema diff); run the full test suite after performing the upgrade on a fork.
- **False positives**: fields only appended, with gaps/version numbers.
- **Fix**: only append, never reorder; `function initializeV2() external reinitializer(2) onlyOwner { ... }`; put fork tests of the upgrade script into CI.
- **Source**: pashov/skills@eacfc09b x-ray/references/threats.md (Upgrade storage collision); OpenZeppelin Upgrades docs

### C. Oracles and prices

### W3-11 Valuation from spot price / reserve ratio · default P1 (P0 when a zero-cost flash loan can drain it)
- **What to look for**: `getReserves()` ratios, `slot0`, `balanceOf(pool)` ratios, or `getAmountsOut` results used for collateral valuation, minting, liquidation, or share pricing.
- **How to confirm**: within one transaction flash loan → dump into the pool → call the target function → restore, and compute the profit.
- **False positives**: the price is used only for display or only for slippage estimation (and the user has minOut).
- **Fix**: use external feeds such as Chainlink/Pyth or a TWAP with a long enough window; cap price deviation and cross-check against a second source.
- **Source**: ECC@b38be6a7 skills/defi-amm-security (Oracle manipulation); pashov/skills@eacfc09b solidity-auditor/periphery-agent (single-block oracles)

### W3-12 External feed not checked for freshness and validity · default P1
- **What to look for**: price used directly without checking `updatedAt`, `price <= 0`, confidence interval (Pyth `conf`), or a publish time in the future.
- **How to confirm**: mock the oracle to return an old timestamp/0/negative value and check whether the protocol keeps lending or liquidating.
- **False positives**: the caller already has a unified price adapter layer that does all the checks.
- **Fix**:
  ```solidity
  require(price > 0 && block.timestamp - updatedAt <= heartbeat[feed], "stale");
  ```
  Configure heartbeat per feed, not as a global constant.
- **Source**: pashov/skills@eacfc09b x-ray/references/threats.md (Oracle latency under volatility); stellar/stellar-dev-skill@313832e9 security.md (Trusting cross-contract return values)

### W3-13 TWAP window too short or based on a low-liquidity pool · default P1
- **What to look for**: TWAP window of seconds to minutes; low pool TVL; insufficient observation cardinality making the effective window shorter.
- **How to confirm**: estimate the cost of keeping the price off for N blocks vs the achievable profit (multi-block manipulation is easier under PoS for consecutive block proposers).
- **False positives**: window ≥ 30 minutes and pool depth far larger than the protocol's borrowable amount.
- **Fix**: window ≥ 30min, only deep mainstream pools, cross-check deviation against Chainlink; lower LTV/caps for low-liquidity assets.
- **Source**: ECC@b38be6a7 skills/defi-amm-security (TWAP example); pashov/skills@eacfc09b x-ray/references/threats.md (Lending)

### W3-14 Wrong assumptions about price precision / unit of account · default P1
- **What to look for**: assuming every feed has 8 decimals; using an ETH-denominated feed as USD; `price * amount` not normalized by token decimals; precision mix-ups in multi-hop prices (A/ETH × ETH/USD).
- **How to confirm**: plug tokens and feeds with 6/8/18 decimals into the formula and check the order of magnitude of the result.
- **False positives**: the system supports only a single known feed and asserts decimals in the constructor.
- **Fix**: `value = amount * price * 1e18 / (10**tokenDecimals * 10**feed.decimals())`, reading and caching decimals at runtime.
- **Source**: ECC@b38be6a7 skills/evm-token-decimals; pashov/skills@eacfc09b solidity-auditor/math-precision-agent (mismatch decimals)

### W3-15 Derivative assets priced 1:1 or from reserves · default P1
- **What to look for**: stETH/wstETH/LSTs, bridged assets, stablecoins treated directly as 1:1 with the underlying; LP token price = (reserve0*p0 + reserve1*p1)/supply (manipulable by donation/pool dumping).
- **How to confirm**: on a depeg or one-sided pool dump, does the collateral valuation exceed the real realizable value?
- **False positives**: the protocol design accepts depeg risk and has a lower LTV and circuit breakers for it.
- **Fix**: price derivative assets with their own market price or (exchange rate × underlying price) with a cap; price LPs with "fair reserves" (based on √(k·p0·p1)).
- **Source**: pashov/skills@eacfc09b x-ray/references/threats.md (Correlated asset depeg)

### W3-16 Single price source, no circuit breaker or fallback strategy · default P2
- **What to look for**: failure of the only oracle freezes the whole protocol or uses a wrong price; no maximum per-update change limit; no handling when the feed is paused.
- **How to confirm**: simulate the oracle reverting / returning extreme values and check whether liquidation, withdrawal, and repayment still work.
- **False positives**: the protocol explicitly chooses "pause on failure" and offers users a price-independent withdrawal path.
- **Fix**: primary/backup sources + deviation threshold; on feed anomalies pause only "risk-increasing" operations (borrowing, minting) and keep repayment and withdrawal available.
- **Source**: pashov/skills@eacfc09b solidity-auditor/economic-security-agent (break dependencies)

### D. Precision and rounding

### W3-17 Division before multiplication loses precision · default P2
- **What to look for**: `a / b * c`; a function returns an already truncated value that is then multiplied; per-second rate `rate / SECONDS_PER_YEAR` divided first.
- **How to confirm**: plug in small principals/small rates and compare the theoretical value with the on-chain result.
- **False positives**: the dividend is already scaled to high enough precision (RAY) and the error is provably bounded.
- **Fix**: `Math.mulDiv(a, c, b)`; use WAD/RAY fixed point consistently and divide only in the last step.
- **Source**: pashov/skills@eacfc09b solidity-auditor/math-precision-agent (amplify truncation)

### W3-18 Rounding direction favors the user · default P1
- **What to look for**: shares on deposit rounded up, assets on withdrawal rounded up, debt rounded down, fees rounded down.
- **How to confirm**: repeat small deposit→withdraw or borrow→repay and check whether each round nets 1 wei or more and can be looped.
- **False positives**: the rounding error is fully absorbed by minimum amounts/fees and cannot be looped.
- **Fix**: principle "in favor of the protocol": deposit shares ↓, withdrawn assets ↓, shares required to withdraw ↑, debt ↑, fees ↑. `mulDiv(x, y, z, Math.Rounding.Ceil)`.
- **Source**: pashov/skills@eacfc09b solidity-auditor/math-precision-agent (wrong rounding); OpenZeppelin ERC4626 docs

### W3-19 Small amounts rounded to 0 (free ride or bypass) · default P2
- **What to look for**: fee `amount * fee / 10000` is 0 for small amounts; reward `reward * x / totalStaked` is 0 at large totals while the timestamp is still updated (rewards swallowed); shares are 0 but assets were transferred in.
- **How to confirm**: run every computation with 1 wei and 1 share as input.
- **False positives**: there is a minimum amount and it is large enough.
- **Fix**: `require(shares > 0)`; round fees up; accumulate rewards with high-precision `accRewardPerShare` (×1e18 or more) and keep the remainder.
- **Source**: pashov/skills@eacfc09b solidity-auditor/math-precision-agent (zero-round to steal)

### W3-20 Mixed token decimals / hard-coded 1e18 · default P1
- **What to look for**: USDC(6)/WBTC(8)/some 24-decimal tokens mixed with 18-decimal tokens in arithmetic; `18 - decimals` underflows when decimals>18; decimals assumed from the symbol (USDC), while same-named tokens have different decimals on different chains (e.g. USDC on BSC has 18).
- **How to confirm**: run deposits, withdrawals, and valuation with 6/8/18/24-decimal tokens.
- **False positives**: the allowlist contains only tokens whose decimals are asserted.
- **Fix**: normalize everything to WAD and handle >18:
  ```solidity
  d < 18 ? amt * 10**(18-d) : amt / 10**(d-18)
  ```
- **Source**: ECC@b38be6a7 skills/evm-token-decimals; pashov/skills@eacfc09b solidity-auditor/math-precision-agent

### W3-21 Intermediate overflow / narrow type truncation · default P2
- **What to look for**: `a*b` overflows in `a * b / c` (flash-loan-sized inputs); amounts stored as u128/u64 truncate at extreme values; intermediate overflow in `x << 64`. Underflow in the opposite direction counts too: `x - 1` or `supply - amount` under checked arithmetic reverts when `x == 0` (empty state, first operation), causing functional DoS (e.g. the pricing formula allows buying only 1 unit when `supply = 0`, or the first buy fails outright).
- **How to confirm**: plug in inputs on the order of `type(uint128).max`; plug first-operation combinations such as `supply = 0`, `amount > 1`, `amount = 0` into the pricing/share formulas one by one and check for reverts or abnormal results.
- **False positives**: the input range is strictly limited upstream; the deployment process guarantees the empty state never occurs.
- **Fix**: full-precision `mulDiv`; downcast with `SafeCast.toUint128(x)` (in Rust use `checked_*` / `try_into()?`); handle the `x == 0` branch separately for terms like `x - 1` in formulas.
- **Source**: pashov/skills@eacfc09b solidity-auditor/math-precision-agent (overflow intermediates / break downcasts); bench evm-1 M-08

### E. Accounting invariants

### W3-22 First-depositor share inflation (empty pool/empty vault) · default P1
- **What to look for**: the `totalSupply == 0` branch; shares = `assets * supply / totalAssets` where `totalAssets` can be inflated by a direct transfer; empty pools in newly listed lending markets. Direct transfers are not the only way to inflate value per share: the protocol's own donate, auction/interest inflows, bad-debt backfills, and zero-output swaps all count. Look not only at `supply == 0` but also at a tiny `supply > 0` (the attacker redeems down to 1 share, then donates). The first-deposit `MIN_LIQUIDITY` must actually be minted to an unredeemable address: deducting it from the first LP's shares without counting it in supply is the same as not locking it. If reward injection functions (`notify/inject/add_reward`) can be called when `totalSupply == 0`, the next depositor takes all rewards 1:1.
- **How to confirm**: the attacker deposits 1 wei → transfers a large amount directly → the victim deposits and gets 0 shares → the attacker redeems everything; repeat for each inflation path with `supply ∈ {0, 1}`; after injecting rewards into an empty pool, deposit 1 unit and see how much can be claimed.
  - When quantifying the victim's loss, use the value per share **after** the attack: with a tiny supply, one share equals the attacker's entire donated balance, so "rounding loses at most one share / 1 wei" is not small here and is not grounds for downgrading to P3.
  - If an empty pool or tiny supply can be reached naturally through a trusted role's **routine** operations (supply drops to 0 after the admin withdraws/rebalances, periodic reward distribution, operator yield reports), it is a normal reachable state, not a "requires privilege" reason to downgrade; it only counts as a privileged precondition if the role has to act maliciously or make a mistake. When the inflation path needs a protocol role's authorization (e.g. donate callable only by the pool) but normal users can trigger it indirectly via auction fills or interest inflows, also treat it as attacker-reachable.
- **False positives**: virtual shares/offsets are already used, or at deployment the protocol made an unredeemable initial deposit (dead shares) counted in supply. The injector being a trusted role itself is not a false-positive reason (reward injection into an empty pool is at least P2).
- **Fix**: virtual shares + virtual assets (OZ ERC4626 `_decimalsOffset()`); mint the first-deposit `MIN_LIQUIDITY` to `address(0xdead)` and count it in `totalSupply`; `require(shares > 0)`; when `totalSupply == 0` reject reward injection or move rewards into a pending pool.
- **Source**: pashov/skills@eacfc09b x-ray/references/threats.md (Yield Aggregator); OpenZeppelin ERC4626 inflation docs; bench soroban-2 M-18; bench aptos-1 (extra finding: MIN_LIQUIDITY not locked); bench sui-1 M-02

### W3-23 Accounting derived from `balanceOf(this)` · default P1
- **What to look for**: share price, reserves, or reward distribution read the contract balance directly; it can be changed by donations (direct transfers, force-sent native coin).
- **How to confirm**: transfer tokens directly to the contract, then call deposit/withdraw/claim and check whether the ratio changes and can be profited from.
- **False positives**: the donation only benefits all existing holders proportionally and cannot be captured first by an attacker.
- **Fix**: maintain an internal `totalAssets` variable updated only in deposit/withdraw/harvest; handle surplus balance through a controlled `skim`.
- **Source**: ECC@b38be6a7 skills/defi-amm-security (Donation or inflation attacks)

### W3-24 Coupled state not updated together (missing reward/debt checkpoint) · default P1
- **What to look for**: rewards not settled before changes in shares/stake (transfer, mint, burn, liquidate); A updated but an early return skips B; no `updateReward` before `setRewardRate`.
  - The checkpoint is wrapped in a condition (`if (fee > 0) checkpoint()`), skipped when the parameter is 0 or the feature is off, and later, when the parameter is restored, the whole period is back-calculated.
  - Multi-level accumulation (global → pool → user): list every entry point that changes the denominator at each level (draw/donate/slash/auction inflow/admin adjustment); each must settle that level first.
  - Settle pending before remove/disable/reweight (removing a pool, disabling an asset, changing weights).
  - When the protocol takes a cut of rewards: the inbound side (report/harvest) and the outbound side (claim/redeem) must use the same basis (gross or net) and the same fee-rate snapshot; changing the fee rate must not change the deduction on already accrued amounts; when the rewards actually received exceed the reported value, `total − collected` must not underflow.
- **How to confirm**: deposit → transfer to a new address → both addresses can claim the same period's rewards; after setting the fee rate to 0 and restoring it, or after draw/donate, compare claimable with the theoretical value; run report → change fee rate → full redeem in that order and check whether `total − collected` underflows or over/under-deducts.
- **False positives**: rewards are computed from snapshots and transfers do not affect historical snapshots.
- **Fix**: every balance-changing entry point (including `_update`/transfer hooks) first calls `_updateReward(from); _updateReward(to);`; checkpoints run unconditionally; settle before fee-rate changes and record a fee-rate snapshot for each accrual period.
- **Source**: pashov/skills@eacfc09b solidity-auditor/execution-trace-agent (partial state updates); bench evm-1 M-02; bench soroban-2 M-05; bench sui-2 NPO-5

### W3-25 Double claims / receipts usable more than once · default P0
- **What to look for**: the "used" flag for Merkle claims, withdrawal receipts, cross-chain messages, orders, or coupons is missing, uses the wrong key (e.g. by amount instead of index), or is written after the external call.
- **How to confirm**: call twice with the same proof/signature/receipt.
- **False positives**: the receipt itself is a one-time resource (e.g. an NFT that is burned).
- **Fix**: mark first, then transfer: `require(!claimed[id]); claimed[id] = true; token.safeTransfer(...)`; the key includes every uniqueness dimension.
- **Source**: pashov/skills@eacfc09b solidity-auditor/execution-trace-agent; SWC-107 (CEI)

### W3-26 Self-transfer / from == to doubles the balance · default P0
- **What to look for**: custom balance logic caches `balFrom` and `balTo` first and then writes each back; when `from == to` the second write overwrites the first.
- **How to confirm**: does the balance increase after `transfer(self, amount)`?
- **False positives**: uses the standard library (OZ ERC20 `_update`) with no custom caching.
- **Fix**: subtract then add, reading from storage each time; or `if (from == to) return;`.
- **Source**: pashov/skills@eacfc09b solidity-auditor/execution-trace-agent (stale reads)

### W3-27 Caller-controlled fee/reward/parameter with no upper bound · default P2
- **What to look for**: external functions accept `fee`, `bonus`, `slippageBps`, `referralRate` parameters; admin setters have no cap (fee can be set to 100%). Expiry/deadline only checks `>= now` with no upper bound: orders, proposals, and locks can be set to practically never expire, and funds or permissions locked in the meantime cannot be recovered.
- **How to confirm**: pass the maximum value and check whether it drains funds or bricks a path; is `expiration = u64::MAX` accepted?
- **False positives**: the parameter affects only the caller and cannot harm others.
- **Fix**: `require(fee <= MAX_FEE_BPS)`; `require(expiration <= now + MAX_LIFETIME)`; admin setters also get an upper bound + event + timelock.
- **Source**: pashov/skills@eacfc09b solidity-auditor/boundary-agent (caller-supplied fee has no upper bound); bench ton-2 TOB-8

### F. Signatures and replay

### W3-28 Signature without nonce, replayable · default P0
- **What to look for**: off-chain signed authorizations (withdrawals, mint, allowlists, meta-tx) only verify the signer and do not consume a nonce or the signature hash.
- **How to confirm**: submit the same signature twice.
- **False positives**: the signed content carries its own unique ID that is already marked as used in the W3-25 way.
- **Fix**: include `nonce` in the signed structure and do `nonces[signer]++` after successful verification; or record `usedDigest[digest] = true` (do not use the signature bytes themselves as the key, see EVM-22).
- **Source**: SWC-121; OpenZeppelin EIP712/Nonces docs

### W3-29 Signature missing chainId / contract address domain separation · default P1
- **What to look for**: the hash does not include `block.chainid` and `address(this)`; same-address deployments on multiple chains; one signer signs for multiple contracts. The cached chain ID is not refreshed after a fork.
- **How to confirm**: take a signature from chain A and execute it on chain B or on another contract instance.
- **False positives**: uses an EIP-712 domain (with chainId, verifyingContract) and checks chainId at runtime.
- **Fix**: use the standard EIP-712 domain (OZ `EIP712` recomputes the domain separator when chainId changes); on non-EVM chains include the network identifier and program ID.
- **Source**: SWC-121; EIP-712; pashov/skills@eacfc09b x-ray/references/threats.md (Bridge: chain ID confusion)

### W3-30 Signature not binding all critical parameters · default P0
- **What to look for**: the signature covers only `amount` and not `recipient`/`token`/`deadline`/`fee`; the caller can replace unsigned fields.
- **How to confirm**: intercept a valid signature, modify the uncovered parameters, and submit.
- **False positives**: the uncovered fields have no effect on funds flow.
- **Fix**: list **all** fields that affect funds flow in the typehash, including the recipient and expiry.
- **Source**: pashov/skills@eacfc09b solidity-auditor/execution-trace-agent (parameter divergence)

### W3-31 Signature with no expiry, cannot be revoked · default P2
- **What to look for**: no `deadline`; users/admins cannot invalidate issued signatures; old signatures remain valid after the signer key is rotated.
- **How to confirm**: check the signed structure and whether `invalidateNonce`/`cancel` is provided.
- **False positives**: the signature is one-time and the amount is tiny.
- **Fix**: `require(block.timestamp <= deadline)`; provide `cancelNonce(n)`; invalidate the old epoch when the signer changes.
- **Source**: EIP-2612; pashov/skills@eacfc09b x-ray/references/threats.md

### W3-32 Signature/permit can be front-run, causing DoS · default P2
- **What to look for**: the function first executes `permit(...)` and then the business logic; an attacker copies the permit from the mempool and submits it first, so the original transaction's permit reverts because the nonce is used.
- **How to confirm**: submit the same permit on its own first, then the original transaction.
- **False positives**: permit failure is tolerated and falls back to checking allowance.
- **Fix**: `try token.permit(...) {} catch { require(token.allowance(owner, address(this)) >= value); }`
- **Source**: OpenZeppelin ERC20Permit docs (front-running note)

### G. Front-running / MEV / slippage

### W3-33 Swap without minimum output or hard-coded to 0 · default P1
- **What to look for**: internal swaps (harvest, compounding, liquidation sells, zaps) pass `amountOutMin = 0`; user interfaces do not expose `minOut`. Not just swaps: vault withdraw/redeem in lossy scenarios (price per share < 1, losses shared pro rata, exit fees that vary with state) also need `minAssetsOut` (redeem) / `maxSharesIn` (withdraw) (bench evm-2 M-04).
- **How to confirm**: simulate a sandwich on the call and compute the extractable value.
- **False positives**: the transaction goes through a private channel and the amount is tiny (still recommend fixing). "The standard ERC4626 signature has no minOut", "handled by the router/integrator", "no attacker-manipulable price source", "not extractable MEV", and "losses shared pro rata, compliant with EIP-4626" are none of them reasons to dismiss (in lossy vaults this item targets users unknowingly exiting at a worse price than expected, and no attacker is needed): as long as the code has a branch where value per share < 1 (loss, recovery mode, exit fee), this item applies.
- **Fix**: `require(amountOut >= minAmountOut, "slippage")`, with `minAmountOut` supplied by the caller (off-chain quote).
- **Source**: ECC@b38be6a7 skills/defi-amm-security (Slippage protection); stellar/stellar-dev-skill@313832e9 security.md (Check-then-act races); bench evm-2 M-04

### W3-34 Missing deadline · default P2
- **What to look for**: swap/deposit/withdraw/liquidation transactions with no expiry; `deadline = block.timestamp` (equivalent to none).
- **How to confirm**: the transaction sits in the mempool for hours and executes after the price has moved significantly.
- **False positives**: strict minOut is present and the loss is bounded.
- **Fix**: `require(block.timestamp <= deadline)`, with `deadline` supplied by the user.
- **Source**: ECC@b38be6a7 skills/defi-amm-security

### W3-35 Slippage protection computed on-chain from the current price · default P1
- **What to look for**: `minOut = getAmountsOut(amountIn) * 99 / 100` computed in the same transaction — the protection fails once the price is manipulated.
- **How to confirm**: dump into the pool first, then trigger; minOut drops along with it.
- **False positives**: minOut is computed from an independent oracle price with a deviation cap.
- **Fix**: minOut comes from an off-chain quote, or from oracle price × (1 − max slippage).
- **Source**: pashov/skills@eacfc09b solidity-auditor/periphery-agent (divergence-check dead code)

### W3-36 Front-runnable first-come-first-served / bidding / public answers · default P2
- **What to look for**: the first to submit the correct answer wins a reward; auction bids are public and can be front-run; `claim` works for anyone holding the receipt; pool creation/name registration can be sniped.
- **How to confirm**: can an observer copy the transaction parameters and profit by front-running?
- **False positives**: the reward is bound to `msg.sender` and the receipt cannot be reused.
- **Fix**: commit-reveal (`commit = hash(value, salt, msg.sender)`); bind the reward to the submitter's address.
- **Source**: SWC-114

### W3-37 Privileged/keeper operations can be sandwiched by themselves or others · default P1
- **What to look for**: swaps inside `onlyKeeper rebalance()`/`harvest()` have no slippage protection; deposit/withdraw arbitrage around harvest (harvest sandwich).
- **How to confirm**: deposit → trigger harvest → withdraw, and check whether others' yield is captured.
- **False positives**: yield is released linearly (vesting) and deposits/withdrawals have a lock period.
- **Fix**: keeper passes minOut; release yield linearly over multiple blocks (`lockedProfit` decay); add a deposit/withdraw cooldown.
- **Source**: pashov/skills@eacfc09b solidity-auditor/trust-gap-agent (access × economics); x-ray/references/threats.md (Harvest sandwich)

### H. Denial of service

### W3-38 Unbounded loop over a user-growable collection · default P1
- **What to look for**: `for (i < users.length)` / iterating all positions, all reward tokens, all proposals; anyone can add elements to the collection.
- **How to confirm**: after adding many dust entries, do critical functions (liquidation, settlement, withdrawal) exceed the block/compute budget?
- **False positives**: the collection can only be modified by an admin and has a hard cap.
- **Fix**: cap with `require(list.length < MAX)`; paginate; switch to a pull model where each user settles individually.
- **Source**: SWC-128; stellar/stellar-dev-skill@313832e9 security.md (Resource exhaustion)

### W3-39 Push payments: one failing recipient blocks everyone · default P1
- **What to look for**: transfers to multiple addresses in a loop (native coin or blacklistable tokens), where any single revert fails the whole call; auction refunds to the previous bidder.
- **How to confirm**: use a reverting contract/blacklisted address as a recipient.
- **False positives**: all recipients are trusted protocol addresses.
- **Fix**: pull over push: record `owed[user] += amt`, and the user calls `withdraw()` themselves.
- **Source**: SWC-113

### W3-40 Dust/small-amount griefing blocks others' operations · default P2
- **What to look for**: liquidation requires "full liquidation" while the attacker leaves unliquidatable dust; closing a pool requires `totalSupply == 0` while the attacker leaves 1 wei; adding dust to someone else's position resets its lock period.
- **How to confirm**: operate on others' or shared state with the minimum unit and check whether the normal flow is blocked.
- **False positives**: the cost of the dust operation exceeds the damage.
- **Fix**: minimum position/minimum amount; functions that act on others' positions are restricted to the owner or authorized parties; state checks do not depend on "exactly 0".
- **Source**: pashov/skills@eacfc09b solidity-auditor/economic-security-agent (cheapest griefing vector)

### W3-41 External dependency failure freezes critical paths · default P1
- **What to look for**: withdrawal/repayment/liquidation depends on successful calls to oracles, external protocols, or blacklistable tokens; a price failure in one market blocks liquidation in all markets.
  - Out of scope ≠ not read: for out-of-scope dependencies called by in-scope paths (staking modules, DEXs, bridges, vaults, token contracts), read their assert/abort conditions, limits, caps, pause switches, and "once per block/per account" restrictions; they are revert sources for the in-scope paths. Typical: the protocol uses one shared proxy account (StakePool, vault object) to call downstream on behalf of all users, and the downstream allows only one call per caller per block (reentrancy lock keyed by block height) → the second user's deposit in the same block reverts; the downstream has a per-transaction/daily cap and the protocol batches several users' amounts into one submission → exceeding the cap fails the whole batch.
- **How to confirm**: mock the external dependency to revert and check whether users can still retrieve their principal; for each out-of-scope function called, list its failure conditions and determine which in-scope inputs/timings trigger them.
- **False positives**: there is an emergency withdrawal path that does not depend on that external component.
- **Fix**: isolate with `try/catch`; minimize dependencies on the withdrawal path; handle failures per market independently.
- **Source**: pashov/skills@eacfc09b solidity-auditor/economic-security-agent (break dependencies); bench aptos-2 M-01

### W3-42 Strict equality assertions on balances/state · default P2
- **What to look for**: `require(balance == expected)`, `require(totalSupply == 0)` used for state transitions.
- **How to confirm**: does the flow get stuck after donating 1 wei to the contract?
- **False positives**: the comparison is on an internal variable, not an externally modifiable balance.
- **Fix**: use `>=` and internal accounting variables; SWC-132 pattern.
- **Source**: SWC-132

### I. External calls and trust boundaries

### W3-43 Trusting user-supplied token/pool/router/market addresses · default P0
- **What to look for**: `token`, `pool`, `vault`, `pair` in function parameters are called without allowlist or factory validation, and their return values (prices, balances, amounts) are trusted.
- **How to confirm**: deploy a fake contract that returns arbitrary values/reenters via callback and check whether real assets can be extracted.
- **False positives**: the address is used only for the user's own operations, isolated from protocol funds.
- **Fix**: `require(factory.getPair(t0, t1) == pair)` or an allowlist mapping; on Solana validate account owner/PDA.
- **Source**: pashov/skills@eacfc09b solidity-auditor/boundary-agent (function that takes a token/contract address); stellar/stellar-dev-skill@313832e9 security.md (Arbitrary contract calls)

### W3-44 External return values used without validation · default P1
- **What to look for**: an external protocol's `getRate()`, `convertToAssets()`, or a bridge's `amountReceived` multiplied directly into valuations; query functions return different results from the actual execution functions (`previewX` vs `x`).
- **How to confirm**: compare query and execution results under extreme states.
- **False positives**: the external protocol is a trusted, non-upgradeable fixed implementation.
- **Fix**: validate magnitude and range; rely on actual execution results (balance delta), not predictions.
- **Source**: pashov/skills@eacfc09b solidity-auditor/execution-trace-agent (untrusted return values)

### W3-45 Callback does not validate the caller / initiator · default P0
- **What to look for**: flash loan callbacks (`executeOperation`, `onFlashLoan`, `uniswapV3SwapCallback`, `*Callback`) transfer funds or change state whenever called, without checking that `msg.sender` is the expected pool and `initiator == address(this)`.
- **How to confirm**: the attacker calls the callback directly, or points a self-initiated flash loan at the victim contract.
- **False positives**: the callback uses no funds held by the victim contract.
- **Fix**: see EVM-51; the core is `require(msg.sender == expectedPool && initiator == address(this))`.
- **Source**: pashov/skills@eacfc09b solidity-auditor/trust-gap-agent; Aave/Uniswap integration docs

### J. Centralization and key management

### W3-46 Privileged party can move user funds directly or mint without limit · default P1
- **What to look for**: `emergencyWithdraw(to)`, `sweep(token)` can move user deposits; owner can mint without limit; owner can point the oracle address to a self-controlled contract; arbitrary transfer blacklists can be set.
- **How to confirm**: list every path where "a single signature is enough to make users lose funds", and include them in the report as centralization risks.
- **Severity note**: give P1 only when user funds can be moved/minted away "in one step"; if the owner can only change parameters (fee rate, configuration, switches) and fund loss requires extra steps or depends on later user actions, downgrade to P2 (bench ton-1 BCJ-6).
- **False positives**: sweep excludes protocol-custodied assets (`require(token != asset)`).
- **Fix**: rescue functions exclude user assets; cap minting; sensitive setters go through a timelock; state the trust assumptions in the report.
- **Source**: pashov/skills@eacfc09b solidity-auditor/trust-gap-agent (access × asymmetry); Immunefi Vulnerability Severity Classification v2.3

### W3-47 Critical parameter changes with no delay, no events, affecting in-flight funds · default P2
- **What to look for**: `setFeeRecipient` does not first settle the old recipient's accrued fees; `setInterestModel` does not accrue first; parameter changes take effect immediately.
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

### L. Events and monitorability

### W3-51 Critical state changes with no events or inaccurate events · default P2
- **What to look for**: no events for permission changes, parameter changes, upgrades, pauses, or large fund movements; event parameters inconsistent with actual values (e.g. emitting the requested amount instead of the received amount).
- **How to confirm**: check `emit` against the list of setters and funds functions.
- **False positives**: none.
- **Fix**: `emit FeeUpdated(oldFee, newFee);`, recording old and new values; funds events use the amount actually received.
- **Source**: Immunefi v2.3 (missing monitoring is usually Low/Medium); severity.md P2 examples

### M. Cross-chain messages

### W3-52 Cross-chain message does not verify source chain and source sender · default P0
- **What to look for**: `lzReceive`/`ccipReceive`/`receiveWormholeMessages`/custom relayer entry points only check `msg.sender == endpoint` and not that `srcChainId` + `srcAddress` is a trusted peer; or do not even check the endpoint.
- **How to confirm**: send a forged payload from another chain/another contract.
- **False positives**: none.
- **Fix**:
  ```solidity
  require(msg.sender == endpoint && trustedRemote[srcChainId] == srcSender, "untrusted");
  ```
- **Source**: pashov/skills@eacfc09b x-ray/references/threats.md (Bridge: fake message crafter)

### W3-53 Cross-chain messages can be executed repeatedly / failed-message retries abused · default P0
- **What to look for**: messages not deduplicated by (srcChain, nonce/guid); anyone can retry failed messages with modified parameters; the message hash does not include all fields.
- **How to confirm**: replay the same message or replace the recipient on retry.
- **False positives**: the underlying messaging layer (LayerZero, CCIP) already guarantees exactly-once, and the application layer has no custom retry.
- **Fix**: `require(!processed[guid]); processed[guid] = true;` before execution; retries only with the original parameters.
- **Source**: pashov/skills@eacfc09b x-ray/references/threats.md (Message replay)

### W3-54 Cross-chain amount/address encoding truncation and precision differences · default P1
- **What to look for**: u256 → u64 amount conversion (LayerZero OFT shared decimals); non-EVM addresses (32 bytes) truncated to `bytes20`; refund address truncation; the source chain deducts fees while the destination chain mints the original amount.
- **How to confirm**: test encode/decode round trips with values/addresses wider than the target width.
- **False positives**: the encoding layer has explicit length checks that revert.
- **Fix**: `require(amount % decimalConversionRate == 0)` or strip dust and refund it; pass addresses as full-length `bytes32`; define field order on both ends with the same library.
- **Source**: pashov/skills@eacfc09b solidity-auditor/periphery-agent (truncate cross-encoded recipients), boundary-agent (bytes20 cast)

### W3-55 Wrong source-chain finality assumption (reorg) · default P1
- **What to look for**: the relayer releases funds on the destination chain after 1 confirmation on the source chain; L2 soft confirmations treated as final.
- **How to confirm**: check the number of confirmations the relayer waits for and each chain's finality model.
- **False positives**: uses an official messaging layer that already handles finality.
- **Fix**: configure confirmations/wait for finalization per chain; add delays and caps for large messages.
- **Source**: pashov/skills@eacfc09b x-ray/references/threats.md (Reorg exploitation)

### N. Token integration compatibility

### W3-56 Fee-on-transfer tokens accounted at the requested amount · default P1
- **What to look for**: accounting by `amount` after `transferFrom(user, this, amount)`; less actually arrives.
- **How to confirm**: deposit with a mock token charging a 1% fee, then withdraw in full; the difference comes from other users.
- **False positives**: the allowlist explicitly excludes such tokens (documented).
- **Fix**:
  ```solidity
  uint256 before = token.balanceOf(address(this));
  token.safeTransferFrom(msg.sender, address(this), amount);
  uint256 received = token.balanceOf(address(this)) - before;
  ```
- **Source**: ECC@b38be6a7 skills/defi-amm-security; pashov/skills@eacfc09b solidity-auditor/boundary-agent (non-standard token)

### W3-57 Rebasing / balance-changing tokens cached · default P1
- **What to look for**: balances of stETH, AMPL, aToken-like tokens change over time; caching balances in the contract leads to insolvency after a negative rebase, and positive rebase gains get stuck or are captured by the first withdrawer.
- **How to confirm**: simulate a rebase and compare internal accounting with the real balance.
- **False positives**: only the wrapped non-rebasing version (wstETH) is accepted.
- **Fix**: integrate only the wrapped version; or account in shares rather than amounts.
- **Source**: pashov/skills@eacfc09b x-ray/references/threats.md (Rebasing token integration bugs)

### W3-58 Tokens that return no bool / return false · default P1
- **What to look for**: direct `require(token.transfer(...))` (USDT returns nothing → revert) or ignoring the return value (tokens that return false instead of reverting → silent failure while accounting has already changed).
- **How to confirm**: test with mock tokens that return nothing and that return false.
- **False positives**: SafeERC20 is already used.
- **Fix**: `using SafeERC20 for IERC20; token.safeTransfer(to, amt);` (see EVM-18).
- **Source**: pashov/skills@eacfc09b solidity-auditor/boundary-agent (false-returning ERC20); SWC-104

### W3-59 Other token quirks: approve-to-zero first, zero-value transfer reverts, blacklists, pausable, upgradeable · default P2
- **What to look for**: changing a USDT-like token's allowance directly from non-zero (reverts); tokens that revert on 0-value transfers; USDC/USDT blacklists making transfers to an address fail permanently; the token itself is pausable/upgradeable.
- **How to confirm**: run every flow with the corresponding mocks (especially liquidation and withdrawal paths).
- **False positives**: the protocol supports only an allowlist of tokens whose behavior has been reviewed.
- **Fix**: `forceApprove`; transfer only `if (amt > 0)`; use the pull model for payments to blacklistable recipients; document the supported token behaviors.
- **Source**: pashov/skills@eacfc09b solidity-auditor/boundary-agent (non-standard token), economic-security-agent (token misbehavior)

### W3-60 Inconsistent branches for the native-coin placeholder address · default P1
- **What to look for**: the `if (token == ETH_SENTINEL)` branch does not check `msg.value == amount`; the placeholder address goes into `IERC20(token).transfer`; the ERC20 branch charges fees while the native branch does not; non-payable paths also accept ETH.
- **How to confirm**: call deposit with the placeholder address + `msg.value = 0` and check whether it is recorded successfully (see the Qubit Finance 2022 incident).
- **False positives**: none.
- **Fix**:
  ```solidity
  if (token == NATIVE) require(msg.value == amount, "value");
  else { require(msg.value == 0, "no eth"); IERC20(token).safeTransferFrom(msg.sender, address(this), amount); }
  ```
- **Source**: pashov/skills@eacfc09b solidity-auditor/boundary-agent (payable branches / sentinel), senior-auditor-sop (Socratic example)

### O. Metering, configuration and boundary consistency

### W3-61 Cap/capacity checks miss amounts pending mint or settlement · default P2
- **What to look for**: `maxDeposit`, supply caps, and narrow-type capacity (e.g. TWAB storing balances as `uint96`) compare only the current `totalSupply`/balance, without accounting for amounts that "will land sooner or later", such as accrued but unminted fee shares, pending rewards, or queued withdrawals; once the cap is filled, these amounts revert when they land, or bypass the cap.
- **How to confirm**: deposit exactly up to the cap → call `claimFee`/`harvest`/`mintFees` or claim rewards, and check whether it reverts (bricking the fee/reward path) or the total exceeds the cap.
- **False positives**: pending amounts are already reserved in the cap computation, or the landing path explicitly handles exceeding the cap (truncates and records).
- **Fix**: cap checks use `totalSupply + pendingMint` (including accrued fee shares and pending rewards); size narrow types for "the maximum amount eventually reachable" or `SafeCast` at the point of entry.
- **Source**: bench evm-2 M-05, M-07

### W3-62 Charged quantity differs from delivered quantity · default P2
- **What to look for**: charging by the requested count/periods/amount while actual delivery is truncated (caps, insufficient availability), skips empty values (`None`/records not found), or is hard-coded to 1; on partial fills, the fee is computed on `amount_in` and the actual fill is recomputed afterwards without adjusting the fee.
- **How to confirm**: call once with a request larger than what can be delivered (or including nonexistent records) and compare the fee charged with actual delivered quantity × unit price; for partial fills compare the fee with filled amount × fee rate; construct a history where some period/asset in the middle has no data, request N items, and compare the number charged with the number returned.
- **False positives**: the protocol documentation explicitly charges by requested quantity and refunds the overcharge. The cited documentation must match the issue's granularity: a README saying only "charged per call / caller must have a balance" only exempts "charging for a whole call with no results"; when charging per item/period, items skipped in the loop (`None`, not found) still count as overcharges and cannot be dismissed with "charged per call".
- **Fix**: determine the actual delivered quantity first, then charge by it; for partial fills compute the fee after recomputing the fill and refund the overcharge.
- **Source**: bench soroban-1 M-01, M-03, M-04; bench solana-1 M-01

### W3-63 Price/shares/pool size computed from gross amount before fees, inconsistent with the net amount recorded · default P1
- **What to look for**: on buy/deposit the fee is deducted first, but updates to price, shares, reserves, curve progress, or graduation threshold use the gross amount before fees (e.g. `msg.value`, `amount_in`), inflating the price, over-issuing shares, or recording pool reserves above the actual balance.
- **How to confirm**: find the "net after fee" variable in the function and check which one each later price/share/reserve computation uses; after one buy compare recorded reserves with the actual balance.
- **False positives**: fees stay in the pool and are counted in reserves by design (confirm the documentation says so).
- **Severity**: keep P1 when the wrong price determines the initial DEX pool ratio, the graduation threshold, or other users' shares; "affects only this trader" and "deviation is bounded (≤ fee rate)" are not reasons to downgrade.
- **Fix**: use the net amount after fees for all accounting and pricing; account for fees separately.
- **Source**: bench ton-1 BCJ-2

### W3-64 Config setter misses fields / validated parameters not persisted · default P2 (P1 when it affects fund allocation, migration, or settlement amounts)
- **What to look for**: `set_params`/`update_settings` receives a config struct and misses a field when copying field by field; or validates a parameter but never writes it to storage; or writes to a temporary copy instead of a storage reference. The parameter stays at its initial value forever while admins believe it changed.
- **How to confirm**: compare the input struct's fields with the storage struct's fields one by one and confirm every field is written; read storage back after calling the setter. Intent is defined by the input struct, validation function, and defaults: a README / SPEC description that happens to match the stuck value is not a reason to downgrade; when the field drives fund allocation, migration, or settlement amounts and the actual amounts do not match the configuration intent, report it as P1 and mark it "spec defect" in the description (documentation and code both deviate from the configuration intent); do not downgrade because "the current value happens to work".
- **False positives**: the field is intentionally immutable and neither the documentation nor the input struct contains it.
- **Fix**: assign the whole struct or copy every field; in tests assert "write → read back all fields" for setters.
- **Source**: bench solana-1 H-02 (including the severity miscalibration)

### W3-65 Piecewise fee/price curves discontinuous at boundaries · default P2
- **What to look for**: fee rate or price curves piecewise by time/slot/supply where the formula coefficients of adjacent segments are not aligned, jumping abruptly at the boundary (e.g. 8.76% at the end of one segment, 1% at the start of the next); this can be arbitraged by transactions timed at the boundary or make users overpay.
- **How to confirm**: for each segment boundary t, compute the values at `t−1`, `t`, `t+1` and check whether they are continuous and monotonic as designed.
- **False positives**: the jump is intended by design and documented.
- **Fix**: derive coefficients back from boundary values to ensure `f_prev(t) == f_next(t)`; write a unit test for each boundary.
- **Source**: bench solana-1 M-03

### W3-66 Adding to a collection without duplicate checks / tautological assertions · default P3
- **What to look for**: adding elements to allowlists, signers, asset lists, etc. without dedup, causing double counting (votes, weights, iteration counts); assertions written as tautologies, e.g. `assert(a != X || set.contains(a))` is true for most inputs and does not actually validate anything.
- **How to confirm**: add the same element twice and check the count/length; substitute each branch of the assertion and look for inputs that should fail but pass.
- **False positives**: the collection type deduplicates by itself (Set/Map keys), and counts are based on the collection size.
- **Fix**: `require(!set.contains(a))` before adding; rewrite the assertion as a condition that directly expresses the intent and add tests.
- **Source**: bench sui-1 L-02

### W3-67 Pro-rata allocation loop gives the whole remainder to the last item · default P2
- **What to look for**: when a total is allocated pro rata across multiple pools/recipients/validators/tiers, the first n−1 items are computed as `total * w_i / W` and the last takes `total − Σ previous` (`if i == last { remain } else { ratio * amount }`). The last item's capacity, balance, or cap is not checked: when the remainder exceeds what it can absorb, the deduction underflows and aborts (DoS of the whole allocation/redemption/rebalance), or more than it holds is taken from that item (misappropriating other users' funds); the last item is determined by list order, so when the caller or admin can change order/weights, rounding errors and shortfalls can be concentrated on a chosen target.
- **How to confirm**: make the last item the smallest pool (or one with zero balance, or whose weight was just removed); make the total larger than the sum of the rounded pro-rata shares; for the "withdraw from each item" direction (redemption, undelegation) check whether `item.amount − share` can go negative; compare each item's share after changing the list order.
- **False positives**: the last item's remainder is capped by `min(remain, item.capacity)` and the difference is handled further (error or distributed to other items); the remainder is provably always < number of items (pure rounding dust) and the last item can always absorb it.
- **Fix**: cap each item at its own capacity and carry the shortfall forward or reallocate by balance; the remainder only distributes rounding dust, with a capacity check on the last item:
  ```solidity
  uint256 share = (i == n - 1) ? remain : total * w[i] / W;
  share = share > cap[i] ? cap[i] : share;   // cap
  remain -= share;                            // afterwards require(remain == 0) or handle separately
  ```
- **Source**: bench aptos-2 M-04; sec-web3-move MOV-51 (same class as Sui StakedSui allocation)

### W3-68 Pool / market uniqueness not enforced · default P2
- **What to look for**: the entry point for creating pools/markets/vaults is permissionless and there is no canonical registry keyed by parameters (asset pair, fee tier, curve type, etc.), or the pool address and LP type are chosen by the creator: multiple pools can exist for the same parameters and liquidity is fragmented; when routers, oracles, or aggregators pick "the first/the last registered/the caller-supplied `pool_addr`" pool, they can be steered to an empty or thin pool created by the attacker (compounding with first-depositor inflation W3-22 and spot price W3-11); rewards and fee routing counted per pool or indexed by asset pair can also be siphoned off by duplicate pools.
- **How to confirm**: call create/register twice with the same parameters and check whether both succeed; check how the router/oracle selects pools and whether it accepts a caller-supplied pool address without verifying it is the canonical pool for those parameters; on a duplicate pool perform a first-deposit inflation + a swap or quote through the router.
- **False positives**: the pool address is deterministically derived from the parameters (CREATE2 salt / PDA / object ID containing all parameters) and duplicate creation fails; multiple coexisting pools are intended by design and every pool selector requires an allowlist or explicit validation.
- **Fix**: maintain a registry keyed by normalized parameters (sorted asset pair + fee tier, etc.) and `require(registry[key] == 0)` on creation; routers/oracles take pools only from the registry and do not accept caller-supplied pool addresses. Upgrade to P1 when it is exploitable together with first-depositor inflation.
- **Source**: bench aptos-1 HAL-01, SEC-008; sec-web3-common refs/proto-dex-amm.md (pool uniqueness)

### W3-69 Inconsistent scaling / precision constants on the two sides of an invariant check · default P0
- **What to look for**: the invariant check after swap/deposit/withdraw (`k_after >= k_before`, `x*y`, stable curve `x^3y+y^3x`, weighted product) applies different normalization to the two sides: one side is scaled by fee precision (`× FEE_DENOM`), decimals, or a scaling factor, while the other side is not scaled or is scaled a different number of times (e.g. the curve is degree 4 but is multiplied only by `1e8`, matching degree 2, instead of `1e16`); before uses raw reserves while after uses fee-adjusted reserves; one side is integer-truncated before scaling. As a result the check is almost always true or always false: when always true, a tiny input can swap out almost all reserves; when always false, the pool is unusable.
- **How to confirm**: write out the "dimensions" of both sides: how many times each reserve term is multiplied by the scaling constant; both sides must match; write a PoC with an input of 1 minimum unit requesting almost all reserves as output and check whether the check passes; repeat with small reserves/new pools/high-decimal tokens (where truncation is most visible).
- **False positives**: both sides go through the same normalization function, and that function applies the same number of scalings to every term (check term by term, not just the function name).
- **Fix**: before and after go through the same normalization path, with the degree of the scaling factor matching the degree of the invariant; do not truncate before comparing; write a regression test for "input 1 unit, output all reserves":
  ```solidity
  // degree-2 x*y: multiply both sides by FEE_DENOM**2
  require(xAdj * yAdj >= x0 * y0 * FEE_DENOM**2, "K");
  ```
- **Source**: bench aptos-1 SEC-001; the K check in Uniswap V2 `swap` (`balance*1000 − amountIn*3`, both sides multiplied by 1000**2)

---

## Audit perspectives
When auditing, go through each of the following five perspectives (the same line of code exposes different issues from different perspectives). Every finding must give `file:line` + exploit path + concrete numbers. Without a PoC, follow the severity.md evidence rule: a fully traced path keeps its level as `needs-verification`; a finding whose exploit path cannot be written drops to P2.

**1. Permissions perspective (who can do it)**
- Draw the permission graph: all roles, modifiers, inline checks, who grants whom (W3-01~06).
- List all write paths per **storage variable** and find the weakest guard (W3-02).
- List every path where "one signature can harm users" and its delay (W3-09, W3-46~48).
- Confused deputy: which approvals/assets does this contract hold? Who can make it call on their behalf (W3-06, W3-45)?
- Output an "entry point × sender/receiver/owner restriction" matrix: for each external entry point, what constraints apply to the caller, the recipient, and the asset owner; every empty cell is a candidate.

**2. Funds flow perspective (where money comes from and goes)**
- For every value-moving function trace from the entry point to the final transfer: requested amount vs received amount vs recorded amount vs event amount (W3-23, W3-56, W3-60).
- Round-trip tests: can deposit→withdraw, borrow→repay, mint→redeem, stake→unstake net a profit (W3-18, W3-22)?
- Is every "used" flag written before the transfer (W3-25, W3-28, W3-53)?
- Edge cases: small amounts/zero/maximum/self-transfer/empty pool (W3-19, W3-21, W3-26, W3-40).
- Loops allocating pro rata across multiple pools/recipients: who gets the remainder, and can the last item absorb it (W3-67)?
- For every fee-rate/share/exchange-rate input, list all write points and pair the inbound side with the outbound side to confirm the basis is consistent (gross/net, fee-rate snapshot, charged quantity vs delivered quantity) (W3-24, W3-62, W3-63).

**3. Oracle and price perspective (can the price lie)**
- Trace the price path: source → validation → normalization → valuation → health/shares (W3-11~16).
- Which pool the price/quote comes from: is the pool unique, does the pool selector accept caller-supplied pools (W3-68); is scaling consistent on both sides of the invariant check (W3-69)?
- Ask: can "borrow → manipulate → profit → repay" happen in one transaction? What does multi-block manipulation cost?
- Are paired functions symmetric: asymmetries such as spot on deposit and TWAP on withdrawal get arbitraged (pashov trust-gap seam 2).
- Do all internal swaps have an externally supplied minOut and deadline (W3-33~37)?

**4. State and upgrade perspective (time dimension)**
- Lifecycle: deployment/initialization → empty state → steady state → market stress → upgrade/governance window → sunset migration.
- Initialization atomicity, implementation locking, upgrade authority and delay, storage compatibility (W3-07~10).
- Operations inserted or config modified in the middle of multi-step flows (request → wait → execute) (pashov execution-trace: mid-operation config mutation).
- Are users trapped during pause/resume; does withdrawal still work when external dependencies fail (W3-41, W3-49)?

**5. Sibling-function diff table (horizontal comparison)**
- Build a diff table for each group of variant functions: single/batch, single-asset/cross-price, buy/sell, deposit/mint, withdraw/redeem, twap/x_twap, last_price/x_last_price, add/remove/has. Compare column by column: precondition checks, timestamp/index selection, charged quantity, rounding direction, events, cleanup actions; list every difference as a candidate and give a conclusion (intentional design / bug).
- For each design assumption (account uniqueness, fixed PDA, "role X will only ever be account Y", no duplicates in collections), mark whether "the code enforces it"; any unenforced one is a candidate (W3-66).
- Source: bench solana-2 H-2, sui-1 M-01, soroban-1 M-05.

**Self-check process**: first restate, Feynman-style, what each function does in "business language" → ask "why" three levels deep for each assumption → reason backwards about "how to make it not behave as intended" (adapted from pashov solidity-auditor senior-auditor-sop).

## Protocol types
First determine the protocol type from code signals (multiple allowed, rank primary/secondary by number of signals), then load the corresponding page:

| Type | Signals | Page |
|---|---|---|
| DEX / AMM | `swap`, `addLiquidity`, `getAmountOut`, `sqrtPriceX96`, tick, LP mint/burn | [refs/proto-dex-amm.md](refs/proto-dex-amm.md) |
| Lending | `borrow`, `repay`, `liquidate`, healthFactor, LTV, interest rate model | [refs/proto-lending.md](refs/proto-lending.md) |
| Vault / yield aggregator | ERC4626, `totalAssets`, strategy, `harvest` | [refs/proto-vault-yield.md](refs/proto-vault-yield.md) |
| Staking / liquid staking | `stake`/`unstake`, rewardPerToken, exchange rate, withdrawal queue, validators | [refs/proto-staking.md](refs/proto-staking.md) |
| Bridge | lock/unlock, burn/mint, relayer, Merkle proof, chainId | [refs/proto-bridge.md](refs/proto-bridge.md) |
| Stablecoin | collateralized minting, redemption, PSM, debtCeiling, peg | [refs/proto-stablecoin.md](refs/proto-stablecoin.md) |
| Governance | `propose`/`vote`/`queue`/`execute`, quorum, delegation, timelock | [refs/proto-governance.md](refs/proto-governance.md) |
| Airdrop / Launchpad | Merkle claim, vesting, IDO, bonding curve, allowlist | [refs/proto-airdrop-launchpad.md](refs/proto-airdrop-launchpad.md) |
| NFT | ERC721/1155, mint phases, royalties, marketplace listings, NFT lending | [refs/proto-nft.md](refs/proto-nft.md) |
| Multisig / wallet contracts | `threshold`, signers, order/proposal, approve, seqno, `execute` arbitrary messages | [refs/proto-multisig.md](refs/proto-multisig.md) |

## Further reading
- SWC Registry: https://swcregistry.io/
- Immunefi Vulnerability Severity Classification System v2.3: https://immunefi.com/immunefi-vulnerability-severity-classification-system-v2-3/
- OpenZeppelin Contracts docs (Access Control, Upgrades, ERC4626, EIP712): https://docs.openzeppelin.com/contracts/
- SlowMist Knowledge Base (link only): https://github.com/slowmist/Knowledge-Base
- softstack Smart Contract Security Audits (link only): https://github.com/softstack/Smart-Contract-Security-Audits
- Trail of Bits building-secure-contracts (CC-BY-SA, link only): https://github.com/crytic/building-secure-contracts ; trailofbits/skills: https://github.com/trailofbits/skills
- rekt.news incident database: https://rekt.news/
