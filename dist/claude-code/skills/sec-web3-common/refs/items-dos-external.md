# sec-web3-common items: denial of service, external trust, events and token compatibility

Part of [sec-web3-common](../SKILL.md). Its "Read first" section and hard defaults apply to every item here.

### H. Denial of service

### W3-38 Unbounded loop over a user-growable collection · default P1
- **What to look for**: `for (i < users.length)` / iterating all positions, all reward tokens, all proposals; anyone can add elements to the collection.
- **Also check**: admin-configured lists are not a false positive when a per-user hot path (every deposit or withdraw) runs nested loops over them with external calls: gas grows with the product of the list sizes (operators × tokens), so list the hot paths and bound the product (Renzo C4 M-05, https://github.com/code-423n4/2024-04-renzo-findings/issues/514; RestakeFi OpenZeppelin H-01, https://www.openzeppelin.com/news/restakefi-audit). Capacity that anyone can fill: W3-40.
- **How to confirm**: after adding many dust entries, do critical functions (liquidation, settlement, withdrawal) exceed the block/compute budget?
- **False positives**: the collection can only be modified by an admin and has a hard cap.
- **Fix**: cap with `require(list.length < MAX)`; paginate; switch to a pull model where each user settles individually.
- **Source**: SWC-128; stellar/stellar-dev-skill@313832e9 security.md (Resource exhaustion)

### W3-39 Push payments: one failing recipient blocks everyone · default P1
- **What to look for**: transfers to multiple addresses in a loop (native coin or blacklistable tokens), where any single revert fails the whole call; auction refunds to the previous bidder.
- **Also check**: A fallback for failed push payments (claim accounts, escrow) applies per failing recipient, not to the whole batch, and third parties must not be able to trigger it to delay or revert others' payouts (Across SVM Spoke OpenZeppelin, High "Forced Use of Claim Accounts for All Relayers in Certain Scenarios", https://www.openzeppelin.com/news/svm-spoke-audit).
- **How to confirm**: use a reverting contract/blacklisted address as a recipient.
- **False positives**: all recipients are trusted protocol addresses.
- **Fix**: pull over push: record `owed[user] += amt`, and the user calls `withdraw()` themselves.
- **Source**: SWC-113

### W3-40 Dust/small-amount griefing blocks others' operations · default P2
- **What to look for**: liquidation requires "full liquidation" while the attacker leaves unliquidatable dust; closing a pool requires `totalSupply == 0` while the attacker leaves 1 wei; adding dust to someone else's position resets its lock period.
- **Also check**: A per-account creation cost or minimum balance on the chain is not a sybil barrier, because accounts are cheap and can be reused; require a minimum collateral or debt per position. Dust collateral that only its owner can add to or remove can block protocol actions such as moving bad debt to the insurance fund (Blend v2 Certora H-01 and C4 M-17, bench soroban-2; Slender Certora C-4). Cross-chain cost asymmetry: items cheap to create on one chain but costly to settle on another (refunds paid on a high-gas chain, messages) need a minimum value or fee per item (Across SVM Spoke OpenZeppelin, High "Exploitation of Cost Asymmetries Across Chains to Impose High Gas Costs on Refund Execution", https://www.openzeppelin.com/news/svm-spoke-audit). A dust allocation that rounds to 0 and trips a `require(x != 0)` can make one's own position immune to third-party refresh (poke, checkpoint, liquidation) (Hybra Finance C4 M-04, https://code4rena.com/reports/2025-10-hybra-finance). Permissionless dispute or challenge tickets that block payouts need a time window, caller auth or a bond, and an admin resolve path (GrantPicks Veridise V-GRP-VUL-010, https://veridise.com/wp-content/uploads/2025/06/VAR-Potlock-250113-GrantPicks-V3.pdf). One actor exhausting a shared capacity: bounded shared collections (contest entries, order slots) and pool-wide cap or exposure counters that one user can fill by repeating an action, such as entries with no per-user uniqueness, or an `add_collateral` that raises the pool-wide `current_exposure` instead of the position's own figure and can be called repeatedly. The same holds for fixed-capacity global structures anyone can append to (a withdrawal Merkle tree of depth 32, id counters, FIFO queues with no minimum size): compute the cost to fill them. Require per-user limits, a fee or minimum per entry, or rotation, and move cap counters only with real exposure; on Solana a full fixed-size account blocks every later writer (SOL-21) (Phantasia Sports Halborn HAL-02, https://github.com/HalbornSecurity/PublicReports/blob/master/Solana%20Program%20Audit/Phantasia_Sports_Solana_Program_Security_Audit_Report_Halborn_Final.pdf; Lavarage Sec3 P1-H-01, https://github.com/sec3-service/reports/blob/master/reports/sec3_lavarage_final_report.pdf; Morph L2 Sherlock M-9, https://github.com/sherlock-audit/2024-08-morphl2-judging/issues/178).
- **How to confirm**: operate on others' or shared state with the minimum unit and check whether the normal flow is blocked.
- **False positives**: the cost of the dust operation exceeds the damage.
- **Fix**: minimum position/minimum amount; functions that act on others' positions are restricted to the owner or authorized parties; state checks do not depend on "exactly 0".
- **Source**: pashov/skills@eacfc09b solidity-auditor/economic-security-agent (cheapest griefing vector)

### W3-103 Third-party dust resets a cooldown, lock or vesting clock · default P2
- **What to look for**: deposit-for, stake-for, top-up, transfer-in, vest-to or "add to position" paths that anyone can call on someone else's position and that reset or extend its clock (`last_deposit_time = now`, `unlock_at = now + lock`, vesting restart, unstake cooldown restart, a weighted unlock time rounded up). An attacker sends the minimum unit just before the victim's lock ends, again and again, and the victim can never withdraw or claim.
- **Chain specifics**: EVM: `stakeFor(victim, 1)`. Solana: crediting a victim's stake or position account (anyone can transfer tokens to a token account, and a position PDA derived from the victim's key needs no victim signature) (SOL-52 covers donated dust blocking a close). Soroban: a `deposit(from, to)` where only `from` authorizes.
- **How to confirm**: as a third party, add the minimum amount to a victim's position just before its unlock and check the unlock time.
- **False positives**: only the owner can add to their position; third-party additions get their own lock; the reset is weighted by amount so dust moves the clock by a negligible amount (check the rounding).
- **Fix**: require the owner's authorization to change their position, or keep the clock per deposit lot, or weight the new unlock time by amount with rounding down; set a meaningful minimum for third-party deposits.
- **Source**: sanbir/solana-auditor-skills@e501915 solana-auditor/references/attack-vectors/attack-vectors-4.md V85; W3-40, W3-87

### W3-41 External dependency failure freezes critical paths · default P1
- **What to look for**: withdrawal/repayment/liquidation depends on successful calls to oracles, external protocols, or blacklistable tokens; a price failure in one market blocks liquidation in all markets.
  - Out of scope ≠ not read: for out-of-scope dependencies called by in-scope paths (staking modules, DEXs, bridges, vaults, token contracts), read their assert/abort conditions, limits, caps, pause switches, and "once per block/per account" restrictions; they are revert sources for the in-scope paths. Typical: the protocol uses one shared proxy account (StakePool, vault object) to call downstream on behalf of all users, and the downstream allows only one call per caller per block (reentrancy lock keyed by block height) → the second user's deposit in the same block reverts; the downstream has a per-transaction/daily cap and the protocol batches several users' amounts into one submission → exceeding the cap fails the whole batch.
  - Flows that depend on an account of an external program at a fixed address (a multisig spending limit, a vault config, a registry entry): check whether governance, an admin or the protocol itself can remove and re-create it with different seeds or keys, silently breaking every path that derives the old address.
- **How to confirm**: mock the external dependency to revert and check whether users can still retrieve their principal; for each out-of-scope function called, list its failure conditions and determine which in-scope inputs/timings trigger them.
- **False positives**: there is an emergency withdrawal path that does not depend on that external component.
- **Fix**: isolate with `try/catch`; minimize dependencies on the withdrawal path; handle failures per market independently.
- **Source**: pashov/skills@eacfc09b solidity-auditor/economic-security-agent (break dependencies); bench aptos-2 M-01; bench solana-12 (0.2.3 validation)

### W3-42 Strict equality assertions on balances/state · default P2
- **What to look for**: `require(balance == expected)`, `require(totalSupply == 0)` used for state transitions.
- **Also check**: Equality between a counter kept by another program and a local registry breaks when the two define "counted" differently (pending, inactive or never-registrable entries) (Jito Tip Router Offside Labs 4.4, https://github.com/jito-foundation/jito-tip-router/blob/master/security_audits/offside.pdf).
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
- **Also check**: Requested, moved and used amounts differ: LST deposit functions return shares, not amounts (ether.fi `LiquidityPool.deposit`, Lido `submit`); some tokens treat `amount == type(uint256).max` as "the whole balance" (cUSDCv3), so an adapter that credits the requested amount (OFT `_debit`, deposit wrappers) credits the maximum; add-liquidity or initialize paths that pull the desired amounts but use fewer (returned deltas) must refund the rest. Credit only measured balance deltas (Sophon Sherlock H-1, https://github.com/sherlock-audit/2024-05-sophon-judging/issues/4; LayerZero OFT ChainSecurity CS-LZOFT-001, https://www.chainsecurity.com/reports/LayerZero/ChainSecurity_LayerZero_OFTOApp_Audit.pdf; Flayer Sherlock M-6, https://github.com/sherlock-audit/2024-08-flayer-judging/issues/208).
- **How to confirm**: compare query and execution results under extreme states.
- **False positives**: the external protocol is a trusted, non-upgradeable fixed implementation.
- **Fix**: validate magnitude and range; rely on actual execution results (balance delta), not predictions.
- **Source**: pashov/skills@eacfc09b solidity-auditor/execution-trace-agent (untrusted return values)

### W3-45 Callback does not validate the caller / initiator · default P0
- **What to look for**: flash loan callbacks (`executeOperation`, `onFlashLoan`, `uniswapV3SwapCallback`, `*Callback`) transfer funds or change state whenever called, without checking that `msg.sender` is the expected pool and `initiator == address(this)`.
- **How to confirm**: the attacker calls the callback directly, or points a self-initiated flash loan at the victim contract.
- **False positives**: the callback uses no funds held by the victim contract.
- **Fix**: see EVM-51; the core is `require(msg.sender == expectedPool && initiator == address(this))`.
- **On EVM**: the Solidity/EVM specifics are in EVM-51 (sec-web3-evm); report one finding per root cause and cite both ids.
- **Source**: pashov/skills@eacfc09b solidity-auditor/trust-gap-agent; Aave/Uniswap integration docs

### L. Events and monitorability

### W3-51 Critical state changes with no events or inaccurate events · default P2
- **What to look for**: no events for permission changes, parameter changes, upgrades, pauses, or large fund movements; event parameters inconsistent with actual values (e.g. emitting the requested amount instead of the received amount).
- **How to confirm**: check `emit` against the list of setters and funds functions.
- **False positives**: none.
- **Fix**: `emit FeeUpdated(oldFee, newFee);`, recording old and new values; funds events use the amount actually received.
- **Source**: Immunefi v2.3 (missing monitoring is usually Low/Medium); severity.md P2 examples

### N. Token integration compatibility

### W3-56 Fee-on-transfer tokens accounted at the requested amount · default P1
- **What to look for**: accounting by `amount` after `transferFrom(user, this, amount)`; less actually arrives.
- **Also check**: the same delta rule covers tokens that read `type(uint256).max` as "whole balance" and deposit calls that return shares (W3-44).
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
- **On EVM**: the Solidity/EVM specifics are in EVM-18 (sec-web3-evm); report one finding per root cause and cite both ids.
- **Source**: pashov/skills@eacfc09b solidity-auditor/boundary-agent (false-returning ERC20); SWC-104

### W3-59 Other token quirks: approve-to-zero first, zero-value transfer reverts, blacklists, pausable, upgradeable · default P2
- **What to look for**: changing a USDT-like token's allowance directly from non-zero (reverts); tokens that revert on 0-value transfers; USDC/USDT blacklists making transfers to an address fail permanently; the token itself is pausable/upgradeable.
- **Also check**: flash-mintable tokens can raise `totalSupply` or a balance temporarily inside one transaction; never base governance, rewards or prices on a balance or supply read in the same transaction. Zero-amount calls into external protocols revert too (Morpho `repay` with 0 shares and 0 assets, a staking reward distributor given 0); guard each call that can legitimately be zero with `if (amount > 0)` (Cap Sherlock M-3, https://github.com/sherlock-audit/2025-07-cap-judging/issues/150; Notional Exponent Sherlock M-17, https://github.com/sherlock-audit/2025-06-notional-exponent-judging/issues/674).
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
