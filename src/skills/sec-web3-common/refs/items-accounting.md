# sec-web3-common items: accounting invariants, metering and configuration

Part of [sec-web3-common](../SKILL.md). Its "Read first" section and hard defaults apply to every item here.

### E. Accounting invariants

### W3-22 First-depositor share inflation (empty pool/empty vault) · default P1
- **What to look for**: the `totalSupply == 0` branch; shares = `assets * supply / totalAssets` where `totalAssets` can be inflated by a direct transfer; empty pools in newly listed lending markets. Direct transfers are not the only way to inflate value per share: the protocol's own donate, auction/interest inflows, bad-debt backfills, and zero-output swaps all count. Look not only at `supply == 0` but also at a tiny `supply > 0` (the attacker redeems down to 1 share, then donates). The first-deposit `MIN_LIQUIDITY` must actually be minted to an unredeemable address: deducting it from the first LP's shares without counting it in supply is the same as not locking it. If reward injection functions (`notify/inject/add_reward`) can be called when `totalSupply == 0`, the next depositor takes all rewards 1:1.
- **Also check**: Time-based emissions that start at deployment while `totalSupply == 0` are captured entirely by the first depositor; start accrual on first deposit or redirect pre-deposit emissions (pashov #247).
- **How to confirm**: the attacker deposits 1 wei → transfers a large amount directly → the victim deposits and gets 0 shares → the attacker redeems everything; repeat for each inflation path with `supply ∈ {0, 1}`; after injecting rewards into an empty pool, deposit 1 unit and see how much can be claimed.
  - When quantifying the victim's loss, use the value per share **after** the attack: with a tiny supply, one share equals the attacker's entire donated balance, so "rounding loses at most one share / 1 wei" is not small here and is not grounds for downgrading to P3.
  - If an empty pool or tiny supply can be reached naturally through a trusted role's **routine** operations (supply drops to 0 after the admin withdraws/rebalances, periodic reward distribution, operator yield reports), it is a normal reachable state, not a "requires privilege" reason to downgrade; it only counts as a privileged precondition if the role has to act maliciously or make a mistake. When the inflation path needs a protocol role's authorization (e.g. donate callable only by the pool) but normal users can trigger it indirectly via auction fills or interest inflows, also treat it as attacker-reachable.
- **False positives**: virtual shares/offsets are already used, or at deployment the protocol made an unredeemable initial deposit (dead shares) counted in supply. The injector being a trusted role itself is not a false-positive reason (reward injection into an empty pool is at least P2).
- **Fix**: virtual shares + virtual assets (OZ ERC4626 `_decimalsOffset()`); mint the first-deposit `MIN_LIQUIDITY` to `address(0xdead)` and count it in `totalSupply`; `require(shares > 0)`; when `totalSupply == 0` reject reward injection or move rewards into a pending pool.
- **On EVM**: the Solidity/EVM specifics are in EVM-46 (sec-web3-evm); report one finding per root cause and cite both ids.
- **Source**: pashov/skills@eacfc09b x-ray/references/threats.md (Yield Aggregator); OpenZeppelin ERC4626 inflation docs; bench soroban-2 M-18; bench aptos-1 (extra finding: MIN_LIQUIDITY not locked); bench sui-1 M-02

### W3-23 Accounting derived from `balanceOf(this)` · default P1
- **What to look for**: share price, reserves, or reward distribution read the contract balance directly; it can be changed by donations (direct transfers, force-sent native coin).
- **Also check**: Protocols with internal accounting reintroduce donation effects through `gulp`, `sync`, `skim`-to-reserves or `donate_fees` paths that set the recorded reserve to the live balance, and through fee payment that treats the whole contract balance as the caller's payment, crediting earlier dust or donations to the next caller (Blend v2 C4 M-02, bench soroban-2; Aquarius Certora M-04; LayerZero Stellar endpoint C4 L-01).
- **How to confirm**: transfer tokens directly to the contract, then call deposit/withdraw/claim and check whether the ratio changes and can be profited from.
- **False positives**: the donation only benefits all existing holders proportionally and cannot be captured first by an attacker.
- **Fix**: maintain an internal `totalAssets` variable updated only in deposit/withdraw/harvest; handle surplus balance through a controlled `skim`.
- **Source**: ECC@b38be6a7 skills/defi-amm-security (Donation or inflation attacks)

### W3-115 Shares or price computed from state that already includes the caller's deposit · default P1
- **What to look for**: deposit, mint, stake or lock paths that move the incoming assets into place first (transfer in, lock into a veNFT, deposit into a strategy or external vault, merge into an existing position) and only then read `totalAssets()`, a reserve, a vault balance or a price to size the caller's shares. The denominator already contains the deposit, so the caller gets `amount * supply / (assets + amount)` instead of `amount * supply / assets` and the difference goes to existing holders. The mirror cases on exit: assets removed before the price is read (supply unchanged) lower assets per share, so a fixed-share redemption pays the caller less and a fixed-asset withdrawal burns more shares; shares burned before pricing against an unchanged asset balance raise assets per share and overpay the caller.
- **Chain specifics**: EVM: `ve.deposit_for(id, amount); shares = calculateShares(amount)`. Solana: a CPI deposit into the vault followed by share math on the reloaded vault token account (SOL-26). Move: `balance::join` into the pool before reading its total value. Soroban: `token.transfer(from, contract)` before `token.balance(contract)` feeds the share formula. TON: a deposit handler that adds the incoming jettons to the stored total before pricing the mint.
- **How to confirm**: with supply S and assets A and no fees, deposit X and check that the shares minted equal `X * S / A`; compare with the shares computed from a snapshot taken before the call.
- **False positives**: the formula explicitly subtracts the incoming amount; assets and supply are snapshotted before the funds move; the deposit is the first one and handled on its own branch.
- **Fix**: snapshot assets and supply, compute shares, then move the funds; or subtract the incoming amount from the post-transfer total. Add a round-trip test (deposit then redeem returns the deposit minus fees).
- **Source**: Hybra Finance C4 H-01, https://code4rena.com/reports/2025-10-hybra-finance (shares computed after the deposit was locked into the veNFT)

### W3-24 Coupled state not updated together (missing reward/debt checkpoint) · default P1
- **What to look for**: rewards not settled before changes in shares/stake (transfer, mint, burn, liquidate); A updated but an early return skips B; no `updateReward` before `setRewardRate`.
  - The checkpoint is wrapped in a condition (`if (fee > 0) checkpoint()`), skipped when the parameter is 0 or the feature is off, and later, when the parameter is restored, the whole period is back-calculated.
  - Multi-level accumulation (global → pool → user): list every entry point that changes the denominator at each level (draw/donate/slash/auction inflow/admin adjustment); each must settle that level first.
  - Settle pending before remove/disable/reweight (removing a pool, disabling an asset, changing weights).
  - When the protocol takes a cut of rewards: the inbound side (report/harvest) and the outbound side (claim/redeem) must use the same basis (gross or net) and the same fee-rate snapshot; changing the fee rate must not change the deduction on already accrued amounts; when the rewards actually received exceed the reported value, `total − collected` must not underflow.
- **Also check**: `notifyRewardAmount` must carry over the undistributed remainder of the active period (`rate = (amount + remaining) / duration`) instead of overwriting it (pashov #155). Two-way indexes (name to owner and owner to name, id to account and back) must be cleared or rewritten together on expiry, transfer and re-registration; a stale entry still resolves to the previous owner and misroutes payments (Initia Move C4 M-01, https://code4rena.com/reports/2025-01-initia-move). Liquidity and capacity checks read the net available amount, not a raw field that still includes reserved fees or protocol reserves (Alula Finance Halborn HAL-14, https://www.halborn.com/audits/alula-finance/smart-contracts-cd8f6d).
- **How to confirm**: deposit → transfer to a new address → both addresses can claim the same period's rewards; after setting the fee rate to 0 and restoring it, or after draw/donate, compare claimable with the theoretical value; run report → change fee rate → full redeem in that order and check whether `total − collected` underflows or over/under-deducts.
- **False positives**: rewards are computed from snapshots and transfers do not affect historical snapshots.
- **Fix**: every balance-changing entry point (including `_update`/transfer hooks) first calls `_updateReward(from); _updateReward(to);`; checkpoints run unconditionally; settle before fee-rate changes and record a fee-rate snapshot for each accrual period.
- **Source**: pashov/skills@eacfc09b solidity-auditor/execution-trace-agent (partial state updates); bench evm-1 M-02; bench soroban-2 M-05; bench sui-2 NPO-5

### W3-25 Double claims / receipts usable more than once · default P0
- **What to look for**: the "used" flag for Merkle claims, withdrawal receipts, cross-chain messages, orders, or coupons is missing, uses the wrong key (e.g. by amount instead of index), or is written after the external call.
- **Also check**: An external receipt or batch id that several internal requests can share or overlap needs per-request amounts; otherwise finalising one request redeems the others' share (Notional Exponent Sherlock H-3, https://github.com/sherlock-audit/2025-06-notional-exponent-judging/issues/297).
- **How to confirm**: call twice with the same proof/signature/receipt.
- **False positives**: the receipt itself is a one-time resource (e.g. an NFT that is burned).
- **Fix**: mark first, then transfer: `require(!claimed[id]); claimed[id] = true; token.safeTransfer(...)`; the key includes every uniqueness dimension.
- **Source**: pashov/skills@eacfc09b solidity-auditor/execution-trace-agent; SWC-107 (CEI)

### W3-26 Self-transfer / from == to doubles the balance · default P0
- **What to look for**: custom balance logic caches `balFrom` and `balTo` first and then writes each back; when `from == to` the second write overwrites the first.
- **Also check**: Other equal-identity cases with the same stale-copy root cause: recovery where the lost account equals the new one, self-transfer in vote or receipt tokens, self-liquidation, and a recipient equal to the contract itself (OZ stellar-contracts v0.5 C-01; Soroban Governor OtterSec OS-SGR-ADV-00; Blend v1 OtterSec OS-BCL-ADV-00). The general form is W3-95; protocol addresses as arguments are W3-97.
- **How to confirm**: does the balance increase after `transfer(self, amount)`?
- **False positives**: uses the standard library (OZ ERC20 `_update`) with no custom caching.
- **Fix**: subtract then add, reading from storage each time; or `if (from == to) return;`.
- **Source**: pashov/skills@eacfc09b solidity-auditor/execution-trace-agent (stale reads)

### W3-95 Same record loaded twice and written back separately: the later write wins (in == out, filler == user, from == to) · default P1 (P0 when the lost write is a debit, so value is duplicated)
- **What to look for**: a function that loads two records by caller-chosen keys (`from`/`to`, `token_in`/`token_out`, `filler`/`user`, `old`/`new`, `src_pool`/`dst_pool`), changes both in memory, and stores both. When the keys are equal, the second store silently overwrites the first, so one leg (usually the debit) disappears. The same root cause appears with load-once caches flushed at the end of a call: a sub-path reloads the record from storage while a modified copy is still held, a new entry path (flash loan, liquidation fill) forgets to put its copy into the cache, or an early return skips the flush. Language value semantics make this easy: reading a struct out of a map or storage usually returns a copy, not a reference.
- **How to confirm**: for each multi-key function, call it with the two keys equal and compare balances or totals before and after (sum of balances, total supply, reserve vs token balance). For cache-based code, list every load and every store of the same key in one call graph, then run each entry path that touches the record twice and check the stored result.
- **False positives**: the function rejects equal keys up front; or it reads, writes and re-reads storage per leg (no copies held across the other leg); or it handles the equal-key case on a separate branch that is tested.
- **Fix**: reject equal identities where they make no sense (`require(from != to)`, `require(filler != user)`); otherwise apply the debit, store it, then load and apply the credit; with caches, keep one canonical in-memory copy per key and flush it on every exit path.
- **Chain specifics**: Soroban: SOR-70 (and SOR-26); EVM: EVM-39 (sec-web3-evm). W3-26 is the token-transfer case of this item.
- **Source**: Blend v1 OtterSec OS-BCL-ADV-00 (self-liquidation, stale user copy overwrites the update) https://github.com/blend-capital/blend-contracts/blob/main/audits/blend_capital_final.pdf; Blend v2 C4 H-01 (flash loan copy not cached, later repay reloads stale reserve), bench soroban-2 https://code4rena.com/reports/2025-02-blend-v2-audit-certora-formal-verification; Soroban Governor OtterSec OS-SGR-ADV-00 (votes self-transfer) https://github.com/script3/soroban-governor/blob/main/audits/soroban_governor_audit_final.pdf

### W3-96 Overwrite instead of accumulate; balance, allowance or quota not reduced after use · default P1 (P0 when the counter limits what can be withdrawn or minted)
- **What to look for**: `pending[user] = amount`, `lock.amount = new`, `unlock_at = now + d`, `reward[user] = accrued` where earlier unclaimed or locked value should be added to (`+=`) or merged; a second deposit into a locked position that resets the unlock time or replaces the share count; a counter moved in the wrong direction on the reverse operation (deallocate adds instead of subtracts); allowances, spending limits, mint quotas, rate-limit windows or "remaining" fields that are checked but never reduced by the amount actually used; a "reset expiry" helper anyone can call that also resets accumulated state.
- **How to confirm**: perform the operation twice in a row (deposit, request, lock, approve-then-spend twice) and compare stored totals with the sum of inputs; for every `check(x <= limit)` find the matching `limit -= x` on the same path; for each paired operation (allocate/deallocate, lock/unlock) check the counter returns to its start value.
- **False positives**: overwriting is the documented semantics and the old value is settled or refunded first (e.g. replacing an order after cancelling the old one); the limit is per call by design and documented as such.
- **Fix**: accumulate (`+=`) or merge with the existing record (weighted unlock time, settle then add); reduce the allowance or quota by the consumed amount in the same function that checks it; add round-trip invariant tests (do then undo returns to the start state).
- **Chain specifics**: Soroban: SOR-42 (SEP-41 allowance), SOR-62 (wallet spending windows).
- **Source**: FxDAO Runtime Verification A1 (deposit into a locked deposit overwrites `unlocks_at` and shares) https://github.com/runtimeverification/publications/blob/main/reports/smart-contracts/FxDAO.pdf; OctoLend Runtime Verification A5, A11 (counter moved the wrong way on deallocate) https://github.com/runtimeverification/publications/blob/main/reports/smart-contracts/OctoLend.pdf; Blend v2 C4 M-12 (`gulp_emissions` resets the emission expiry), bench soroban-2; soroban-invariant-fuzzer demo (`transfer_from` never reduces the allowance) https://github.com/robustfengbin/soroban-invariant-fuzzer

### W3-97 Protocol's own address accepted as the user or recipient argument · default P1
- **What to look for**: functions that take an arbitrary account argument with no signature from it (`liquidate(user)`, `new_auction(user)`, `claim_for(user)`, `deposit(from, to)`, `bridge(destination)`, `donate(from)`) and never exclude the contract itself, its treasury, backstop or insurance fund, its factory or sibling contracts, or the caller in another role (filler == user, recipient == pool). Accounting then runs against protocol-owned balances: liquidating the backstop, filling an auction as the backstop, sending output to the pool so it is counted twice, bridging to the bridge itself or to the current chain.
- **Also check**: A user-chosen route, pool or venue equal to the protocol's own pool can trigger side effects on the protocol, such as an allowance reset that blocks later deposits (Notional Exponent Sherlock M-5, https://github.com/sherlock-audit/2025-06-notional-exponent-judging/issues/320).
- **How to confirm**: list every address argument of each external function; for each, call it with the contract's own address and each protocol-role address, and check whether balances, reserves, shares or emissions change in a way no user paid for.
- **False positives**: the subject address must authorize the call (protocol contracts never sign for it); or the function explicitly rejects protocol addresses; or the protocol address case is harmless and documented (e.g. sweeping to treasury).
- **Fix**: reject `self`, treasury, backstop, factory and other protocol role addresses for user-subject arguments; reject `filler == user` where it would net out; validate destination chain and recipient (not self, not zero, not the local chain).
- **Chain specifics**: Soroban: SOR-81 (address kind and identity).
- **Source**: Blend v1 OtterSec OS-BCL-SUG-00 (liquidation auction against the backstop) and Certora BLRC-011/012 (`from == backstop` in deposit/donate) https://github.com/blend-capital/blend-contracts/tree/main/audits; Blend fixes 9b9bfce (block liquidation of the pool or backstop) https://github.com/blend-capital/blend-contracts/commit/9b9bfce and a10f49d (block self-liquidation); Axelar FYEO-AX-SOR-03 (destination chain == self) https://github.com/axelarnetwork/audits/blob/main/audits/2025-01%20FYEO_Soroban.pdf

### W3-100 Forwarding the whole balance after an external call instead of the measured delta · default P2
- **What to look for**: after a swap, claim, unwrap, withdrawal from a strategy or any external call, the code sends, credits or re-deposits the contract's (or escrow account's) entire balance of the output asset (`balanceOf(this)`, the token account's `amount`, the native balance) rather than `after - before`. The balance also holds other users' pending deposits, fees owed to the protocol, earlier dust and donations, so the caller receives them, or the next leg uses an amount the call never produced.
- **Also check**: the reverse: a refund of "whatever is left" after a partial fill sweeps value that belongs to the protocol; an empty or no-op call (zero-length route, a callee the caller chose) that still triggers the sweep (W3-83); escrow accounts shared between users.
- **Chain specifics**: EVM: sweep with `balanceOf(address(this))` after a router call. Solana: reading the output token account after a CPI and transferring all of it (SOL-26 reload, SOL-75 callbacks). Soroban: `token.balance(&env.current_contract_address())` after `invoke_contract`.
- **How to confirm**: leave a balance in the contract (another user's pending deposit, a donation), call the path with a tiny or empty external leg, and check whether the caller receives more than the call produced.
- **False positives**: the contract holds no balance between transactions by construction (every path ends at zero) and that is enforced; the sweep goes only to the protocol treasury.
- **Fix**: measure `before`/`after` around the external call and forward only the delta; keep per-user and protocol balances in internal accounting (W3-23).
- **Source**: W3-23, W3-83; solanabr/auditor-skill@8ecccb4 checklists/04-program-cpi-pda.md RE-006 (idea: snapshot balances around a CPI)

### W3-111 Per-call limit bypassed by repeating the call inside one atomic batch · default P2 (P0 when the limit is the only bound on a withdrawal, mint or price impact)
- **What to look for**: caps, cooldowns, slippage or price-impact bounds, "one action per block/epoch" rules and fee tiers enforced per call (`require(amount <= maxPerCall)`) while the platform lets one transaction call the function many times: a Sui PTB, an EVM multicall or a contract loop, a Solana transaction with several instructions, a Soroban `submit(Vec<Request>)` batch. Also cooldowns keyed on the block or ledger timestamp when all calls in the batch share it, and checks that read state before the batch and are not re-read between steps.
- **Also check**: Fees priced from the post-operation state (a kinked ratio fee) are cheaper when one operation is split into small ones, across transactions as well as in a batch; price the fee over the whole move or from the worse endpoint (Cap Sherlock M-7, https://github.com/sherlock-audit/2025-07-cap-judging/issues/449).
- **How to confirm**: build one transaction that calls the capped function N times (or splits one action into N small ones) and compare the total moved, minted or the price impact with the documented limit; check that per-epoch counters are updated inside each call, not only at the end.
- **False positives**: the limit is accumulated in storage per user and per window, and every call reads and updates it; the limit exists only to bound computation, not value.
- **Fix**: enforce limits on cumulative state (per user and per window, updated in each call), not on the argument of a single call; use a re-entrancy-style flag or a per-transaction counter where the platform exposes one.
- **Chain specifics**: Move: Sui PTBs (see sec-web3-move); EVM: multicall and batching contracts; Soroban: request batches (proto-lending).
- **Source**: MystenLabs/sui@f5f3cd0c crates/sui-prompt/src/skills/sui-move-security-review (PTB composition, Apache-2.0); Blend v2 Code4rena M-14 (supply → borrow → withdraw in one request vector bypasses caps), bench soroban-2, https://code4rena.com/reports/2025-02-blend-v2-audit-certora-formal-verification

### W3-112 A read, quote or refresh function changes state · default P1 (P2 when the change only moves a timestamp or cache that is recomputed anyway)
- **What to look for**: functions named or documented as views, getters, `quote`, `preview`, `refresh`, `sync`, `update_price`, `accrue` that are callable by anyone and write state (accrue interest, roll an epoch, cache a price, update an index, consume a nonce, bump a TTL) in a way that changes what the next caller gets; integrators that call them "to read" inside their own transaction and rely on the value staying put; view functions in languages without a view qualifier (Move `public fun` taking `&mut`, Tolk/FunC get-methods versus internal handlers).
- **How to confirm**: call the read/refresh function between two user actions in one transaction or ledger and compare the second action's outcome with and without it; list every state write reachable from functions that look read-only.
- **False positives**: the write is idempotent within a block/ledger and every user-facing path calls it first anyway; the function is permissioned.
- **Fix**: make read paths pure; if a refresh is needed, call it inside every state-changing entry point before reading, and make it idempotent per block/ledger; document which functions write.
- **Chain specifics**: Move: query functions taking `&mut` objects; Aptos `#[view]` with side effects is rejected by the lint `mutable_view_function`.
- **Source**: Nemo Protocol incident, 2025-09 (a query function that changed state) https://olivine-hydrofoil-637.notion.site/Nemo-Security-Incident-Cause-Process-and-Fund-Tracing-Report-V1-1-26a6b8723d8a80e29cb8cb48fe1390f2; Magma DEX Three Sigma finding on `update_references` via the Move Vulnerability Database (link only) https://movemaverick.github.io/move-vulnerability-database/; Aptos lint `mutable_view_function` (aptos-core, Apache-2.0)

### W3-113 Value parked where no code path can withdraw it · default P2 (P0 when user deposits land there by default)
- **What to look for**: funds sent to an address, object, sub-account or contract that has no withdraw/claim path: fees credited to a struct field nothing reads, tokens sent to an object or account address whose type has no `receive`/withdraw function, refunds and dust sent to the protocol with no sweep, rewards accrued for a removed pool or market, balances held for an address that can never sign (zero address, burned key, a derived address with no owner path).
- **Also check**: An optional recipient (`referrer = None`, an empty recipient map) whose fee is still deducted strands that fee; deduct only what is paid, or credit it to a claimable bucket (GrantPicks Veridise V-GRP-VUL-014, https://veridise.com/wp-content/uploads/2025/06/VAR-Potlock-250113-GrantPicks-V3.pdf; Alula Finance Halborn HAL-05, https://www.halborn.com/audits/alula-finance/smart-contracts-cd8f6d).
- **How to confirm**: for every balance-increasing write, find the matching decreasing path and who can call it; send the asset to each such destination in a test and try to get it back.
- **False positives**: the lock is intended and documented (burn, permanent liquidity); an admin sweep exists and the trust model covers it.
- **Fix**: give every destination a withdraw or sweep path with the right authority; reject transfers to destinations that cannot release them; account dust and fees into a claimable bucket.
- **Chain specifics**: Sui `transfer::public_transfer`/`send_funds` to an object address without `Receiving` handling (sec-web3-move); TON messages to addresses with no handler.
- **Source**: Sui docs, Transfer to Object and `Receiving` (MystenLabs/sui-docs, CC-BY-4.0); Blend v2 Code4rena M-16 (emissions distributed to a pool removed from the reward zone can no longer be gulped), bench soroban-2, https://code4rena.com/reports/2025-02-blend-v2-audit-certora-formal-verification

### W3-114 Assets delivered outside the intended entry point bypass the flow's guards · default P2 (P0 when the bypass lets anyone settle or withdraw without the checks)
- **What to look for**: multi-step flows (buy, sell, migrate, deposit-then-mint) whose checks live in the entry point, while the same assets can arrive another way the contract also reacts to: a direct token transfer to the protocol's wallet or vault that triggers a notification handler (TON jetton `transfer_notification`, ERC-777/1363 hooks, ERC-721 `onERC721Received`), a donation that changes balances the flow reads, or a callback reachable without the first step. Dismissals of such transfers as "user self-harm" when the handler credits, settles or advances state for the sender.
- **How to confirm**: skip the entry point and deliver the asset directly with the payload or callback the handler expects; check whether the flow's guards (stage, stop flag, limits, reserve checks) still run.
- **False positives**: the handler rejects or refunds every delivery that did not come through the entry point (checks the sender, a pending-request record or a nonce created by step one).
- **Fix**: put the guards in the handler that actually moves value, or require a pending record created by the entry point and consume it in the handler.
- **Chain specifics**: TON: jetton notifications to the protocol's jetton wallet (sec-web3-ton); EVM: token hooks.
- **Source**: bench ton-1 BCJ-5 (MeMeStore; direct jetton transfer bypasses the buy/sell guards), report linked in bench/expected/ton-1.md

### W3-27 Caller-controlled fee/reward/parameter with no upper bound · default P2
- **What to look for**: external functions accept `fee`, `bonus`, `slippageBps`, `referralRate` parameters; admin setters have no cap (fee can be set to 100%). Expiry/deadline only checks `>= now` with no upper bound: orders, proposals, and locks can be set to practically never expire, and funds or permissions locked in the meantime cannot be recovered.
- **Also check**: Measure a maximum lock, expiry or lifetime from now: checking only the extension (`new_expiry - old_expiry <= MAX`) lets the expiry reach well past `now + MAX` (Initia Move C4 H-03, https://code4rena.com/reports/2025-01-initia-move).
- **How to confirm**: pass the maximum value and check whether it drains funds or bricks a path; is `expiration = u64::MAX` accepted?
- **False positives**: the parameter affects only the caller and cannot harm others.
- **Fix**: `require(fee <= MAX_FEE_BPS)`; `require(expiration <= now + MAX_LIFETIME)`; admin setters also get an upper bound + event + timelock.
- **Source**: pashov/skills@eacfc09b solidity-auditor/boundary-agent (caller-supplied fee has no upper bound); bench ton-2 TOB-8

### O. Metering, configuration and boundary consistency

### W3-61 Cap/capacity checks miss amounts pending mint or settlement · default P2
- **What to look for**: `maxDeposit`, supply caps, and narrow-type capacity (e.g. TWAB storing balances as `uint96`) compare only the current `totalSupply`/balance, without accounting for amounts that "will land sooner or later", such as accrued but unminted fee shares, pending rewards, or queued withdrawals; once the cap is filled, these amounts revert when they land, or bypass the cap.
- **How to confirm**: deposit exactly up to the cap → call `claimFee`/`harvest`/`mintFees` or claim rewards, and check whether it reverts (bricking the fee/reward path) or the total exceeds the cap.
- **False positives**: pending amounts are already reserved in the cap computation, or the landing path explicitly handles exceeding the cap (truncates and records).
- **Fix**: cap checks use `totalSupply + pendingMint` (including accrued fee shares and pending rewards); size narrow types for "the maximum amount eventually reachable" or `SafeCast` at the point of entry.
- **Source**: bench evm-2 M-05, M-07

### W3-102 Exposure caps measured on the wrong base or grouping · default P2
- **What to look for**: concentration, allocation, deposit or borrow caps whose numerator or denominator uses the wrong base: a per-asset cap checked against the deposit amount instead of the resulting total; a share-of-TVL cap computed against TVL that already includes the new deposit, or against a stale total; caps in token units on one side and value units on the other; caps keyed per market, pool or vault while the risk is shared by several of them (same underlying, same oracle, same counterparty, wrapped and unwrapped forms of one asset, several pools that redeploy into one venue).
- **Also check**: caps that are only checked on deposit while price moves, interest or rebalancing push the exposure past them (W3-86); caps that count only active positions and miss pending or queued amounts (W3-61).
- **How to confirm**: write the intended limit as a formula (exposure to X / total assets <= k); compare with the code term by term; split the same exposure across two markets or two wrappers and check whether each passes while the sum breaks the limit.
- **False positives**: the cap is documented per instrument and the shared risk is bounded elsewhere; the denominator choice only makes the cap stricter.
- **Fix**: define each cap on the grouping that carries the risk (underlying asset, oracle, counterparty) and on post-operation totals in one unit; re-check on every writer of the exposure.
- **Source**: solanabr/auditor-skill@8ecccb4 checklists/06-program-economic-logic.md ECON-074 (idea: concentration and counterparty caps); W3-61, W3-86

### W3-62 Charged quantity differs from delivered quantity · default P2
- **What to look for**: charging by the requested count/periods/amount while actual delivery is truncated (caps, insufficient availability), skips empty values (`None`/records not found), or is hard-coded to 1; on partial fills, the fee is computed on `amount_in` and the actual fill is recomputed afterwards without adjusting the fee.
- **Also check**: A wrapper that computes the user's charge from a live global parameter while the core charges a per-round or per-order snapshot overcharges (excess stuck in the wrapper) or under-approves (calls revert) once the parameter changes (Megapot C4 M-02, https://code4rena.com/reports/2025-11-megapot). The total fee across partial settlements plus a refund must stay within the fee fixed at order creation; track a remaining fee budget per order (Centiiv Veridise V-CENT-VUL-004, https://stellarsecurityportal.com/report/81).
- **How to confirm**: call once with a request larger than what can be delivered (or including nonexistent records) and compare the fee charged with actual delivered quantity × unit price; for partial fills compare the fee with filled amount × fee rate; construct a history where some period/asset in the middle has no data, request N items, and compare the number charged with the number returned.
- **False positives**: the protocol documentation explicitly charges by requested quantity and refunds the overcharge. The cited documentation must match the issue's granularity: a README saying only "charged per call / caller must have a balance" only exempts "charging for a whole call with no results"; when charging per item/period, items skipped in the loop (`None`, not found) still count as overcharges and cannot be dismissed with "charged per call".
- **Fix**: determine the actual delivered quantity first, then charge by it; for partial fills compute the fee after recomputing the fill and refund the overcharge.
- **Source**: bench soroban-1 M-01, M-03, M-04; bench solana-1 M-01

### W3-63 Price/shares/pool size computed from gross amount before fees, inconsistent with the net amount recorded · default P1
- **What to look for**: on buy/deposit the fee is deducted first, but updates to price, shares, reserves, curve progress, or graduation threshold use the gross amount before fees (e.g. `msg.value`, `amount_in`), inflating the price, over-issuing shares, or recording pool reserves above the actual balance.
- **Also check**: Composite flows (leveraged deposit or withdraw, zaps) built on the protocol's own borrow, repay and withdraw primitives must use each primitive's net result: a repay that charges a repay fee does not reduce debt 1:1, and tokens the primitive already booked as fees must not be spent again by the wrapper (Alula Finance Halborn HAL-16, HAL-17, HAL-18, https://www.halborn.com/audits/alula-finance/smart-contracts-cd8f6d).
- **How to confirm**: find the "net after fee" variable in the function and check which one each later price/share/reserve computation uses; after one buy compare recorded reserves with the actual balance.
- **False positives**: fees stay in the pool and are counted in reserves by design (confirm the documentation says so).
- **Severity**: keep P1 when the wrong price determines the initial DEX pool ratio, the graduation threshold, or other users' shares; "affects only this trader" and "deviation is bounded (≤ fee rate)" are not reasons to downgrade.
- **Fix**: use the net amount after fees for all accounting and pricing; account for fees separately.
- **Source**: bench ton-1 BCJ-2

### W3-64 Config setter misses fields / validated parameters not persisted · default P2 (P1 when it affects fund allocation, migration, or settlement amounts)
- **What to look for**: `set_params`/`update_settings` receives a config struct and misses a field when copying field by field; or validates a parameter but never writes it to storage; or writes to a temporary copy instead of a storage reference. The parameter stays at its initial value forever while admins believe it changed.
- **Also check**: The same parameter must have the same bounds in the setter and in every consumer; a consumer that silently falls back to a default on out-of-range values hides the misconfiguration (Hybra Finance C4 M-01, https://code4rena.com/reports/2025-10-hybra-finance). The reverse gap: a stored parameter the code reads but no function can update, such as an asset price fixed at creation (Bluefin Pro OtterSec OS-FDX-ADV-16, https://github.com/fireflyprotocol/bluefin-pro-contracts-public/blob/main/audits/bluefin_firefly_dex_audit_final.pdf).
- **How to confirm**: compare the input struct's fields with the storage struct's fields one by one and confirm every field is written; read storage back after calling the setter. Intent is defined by the input struct, validation function, and defaults: a README / SPEC description that happens to match the stuck value is not a reason to downgrade; when the field drives fund allocation, migration, or settlement amounts and the actual amounts do not match the configuration intent, report it as P1 and mark it "spec defect" in the description (documentation and code both deviate from the configuration intent); do not downgrade because "the current value happens to work".
- **False positives**: the field is intentionally immutable and neither the documentation nor the input struct contains it.
- **Fix**: assign the whole struct or copy every field; in tests assert "write → read back all fields" for setters.
- **Source**: bench solana-1 H-02 (including the severity miscalibration)

### W3-65 Piecewise fee/price curves discontinuous at boundaries · default P2
- **What to look for**: fee rate or price curves piecewise by time/slot/supply where the formula coefficients of adjacent segments are not aligned, jumping abruptly at the boundary (e.g. 8.76% at the end of one segment, 1% at the start of the next); this can be arbitraged by transactions timed at the boundary or make users overpay.
- **Also check**: The default or `else` branch of a tiered price table must not price at zero; with tiers for short inputs and `else 0`, every input past the last tier is free (Initia Move C4 M-02, https://code4rena.com/reports/2025-01-initia-move).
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
- **Also check**: The opposite direction also matters: when every item is computed independently with floor division, `Σ shares < total` and the dust stays locked; give the remainder to a designated sink with a capacity check (pashov #124).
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
- **Also check**: Pair or leg distinctness checks compare the underlying assets, not wrapper, pool or market ids that can differ for the same asset (Alula Finance Halborn HAL-13, https://www.halborn.com/audits/alula-finance/smart-contracts-cd8f6d).
- **Ids derived from hashed fields**: for each request, order or deposit id built as `hash(timestamp, user, …, index)`, list the inputs and find two calls that give the same id: same block, a constant index or nonce (`0` passed by a wrapper), fields the caller does not control. A collision that overwrites a paid request loses the payment (P2); one that lets another user's request be replaced is P1.
- **How to confirm**: call create/register twice with the same parameters and check whether both succeed; check how the router/oracle selects pools and whether it accepts a caller-supplied pool address without verifying it is the canonical pool for those parameters; on a duplicate pool perform a first-deposit inflation + a swap or quote through the router.
- **False positives**: the pool address is deterministically derived from the parameters (CREATE2 salt / PDA / object ID containing all parameters) and duplicate creation fails; multiple coexisting pools are intended by design and every pool selector requires an allowlist or explicit validation.
- **Fix**: maintain a registry keyed by normalized parameters (sorted asset pair + fee tier, etc.) and `require(registry[key] == 0)` on creation; routers/oracles take pools only from the registry and do not accept caller-supplied pool addresses. Upgrade to P1 when it is exploitable together with first-depositor inflation.
- **Source**: bench aptos-1 HAL-01, SEC-008; sec-web3-common refs/proto-dex-amm.md (pool uniqueness); Sherlock 2025-03 Crestal Network M-1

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

### P. Exits, queues and multi-step flows

### W3-70 Exit at the pre-loss rate: request-time rate lock or withdrawal before loss realization · default P1
- **What to look for**: withdrawal requests that fix the exchange rate at request time (LST/vault queues) so users can request just before a known/visible loss (slashing report, bad-debt socialization, depeg, oracle update) and be paid at the old rate; instant withdrawals possible while a loss-causing tx is pending; losses realized in a separate step from the share-price update.
- **Fulfilled but unclaimed redemptions**: an async vault (ERC-7540 style) that fixes each payout when the manager fulfils the request, while the assets stay invested or carry unrealized gains in NAV, turns the claim into a fixed liability: a later loss falls entirely on the holders still in the vault, and claimable liabilities can exceed assets so the last claimers cannot be paid. List every amount fixed at fulfilment and what backs it until the claim. "The manager decides when to fulfil" does not dismiss it: no one misbehaves, the loss moves by itself.
- **How to confirm**: request/withdraw → realize loss → claim; compare paid amount with post-loss value per share and remaining users' loss.
- **False positives**: claims paid at `min(requestRate, claimRate)`; loss realization atomic with the price update; withdrawal delay longer than loss reporting delay.
- **Fix**: settle at `min(rateAtRequest, rateAtClaim)`; apply pending losses before processing exits; cooldown.
- **Source**: pashov/skills@749903d attack-vectors #7, #117 (MIT); Code4rena 2025-11 SukukFi M-02

### W3-99 Refresh or report that cannot lower a value (loss-blind refresh) · default P1
- **What to look for**: functions that update an exchange rate, NAV, `totalAssets`, collateral value or a strategy's tracked balance but only move it up: `if new > old { stored = new }`, `max(previous, current)`, a report that adds rewards but ignores slashing, penalties, bad debt or a strategy loss, unsigned `current - last` that saturates to zero (loss dropped) or underflows (refresh reverts, so the loss can never be booked). The stored value then stays above reality: exits are paid at the pre-loss rate (W3-70), collateral is overvalued and fees are taken on gains that never happened.
- **Chain specifics**: EVM: strategy `report(gain, loss)` that ignores `loss`. Solana: a stake-pool or LST balance update that counts rewards but not slashed or deactivated lamports (SOL-76). Soroban: a vault that keeps the higher of the stored and observed underlying balance.
- **How to confirm**: create a loss (slash, write-off, depeg of the underlying, losing strategy, funds taken out of a sub-vault) and call the refresh; check whether the value drops by the loss and whether the call reverts.
- **False positives**: losses are tracked separately and applied before every valuation and exit; a high-water mark is used only for the performance fee, never for the share price.
- **Fix**: use signed deltas and apply losses on the same path as gains, before any exit is priced; add tests with negative yield.
- **Source**: W3-70

### W3-71 Withdrawal queue integrity: totals not reduced and head-of-line blocking · default P1
- **What to look for**: partial fills that do not reduce `totalQueuedShares`/`totalPendingAssets` proportionally (share price and capacity skewed); queue processing that `break`s/reverts on a cancelled/zero/unfillable entry, blocking everyone behind it; cancelled requests left in the array; entries whose recipient reverts.
- **Also check**: Any exit path that bypasses the queue (direct burn, instant redeem, a liquidity-op withdraw, an admin or rebalance move) must leave untouched the liquidity already reserved for queued or ticketed withdrawals. Draining that reserve is direct loss for the queued users, not a fairness issue: rate it as theft of their funds (bench solana-5 OS-JRS-ADV-00). A keeper or anyone executing a queued request on the user's behalf is W3-108.
- **How to confirm**: partial-fill a request and compare tracked totals with Σ outstanding; cancel or zero an entry at the head and process the queue; with requests queued, take the instant path and check that `available = balance - reserved_for_queue` still covers every queued claim.
- **False positives**: per-request tracking with totals derived; queue skips zero/cancelled entries; recipient failures escrowed; every non-queue exit is capped at unreserved liquidity.
- **Fix**: update totals with the same delta as the request; skip-and-continue; pull-based claims; subtract reserved amounts from what any other exit can take.
- **Source**: pashov/skills@749903d attack-vectors #8, #104 (MIT); bench solana-5 OS-JRS-ADV-00

### W3-108 Permissionless execution of a queued user action with a stale stored bound · default P1
- **What to look for**: queued withdrawals, tickets, limit orders, delayed redemptions or cross-chain messages that anyone (keeper, crank, any caller) can execute for the user, using a `min_amount_out`, max price or deadline the user stored at request time, or none at all. The executor picks the moment: right after a fee increase, before rewards or a pending gain are booked, after a price move, so the user settles at the worst rate the stale bound still allows. A stored bound set to zero, or set long before execution, is no protection.
- **Chain specifics**: EVM: `executeWithdrawal(requestId)` callable by anyone. Solana: a permissionless crank that burns a withdrawal ticket with no staker signature (SOL-71). Soroban: a keeper entry point that settles a stored request without `require_auth` from the owner.
- **How to confirm**: queue a request with a loose stored bound; move fees, rates or prices within what the protocol allows; execute as a third party and compare the payout with what the owner would get by executing at a time of their choice.
- **False positives**: only the owner (or a delegate they signed for this request) can execute; execution must first refresh state (W3-99) and the stored bound is tight and re-checked against current fees; execution timing cannot change the payout.
- **Fix**: require the owner's signature to settle, or bound execution with fresh data (fees and rate as of request, `min(rateAtRequest, rateAtClaim)` per W3-70), and let the owner update or cancel the stored bound.
- **Source**: bench solana-5 OS-JRS-ADV-03; W3-70, W3-71

### W3-72 Redemption at a projected (not realized) rate · default P1
- **What to look for**: fixed-term or yield-bearing products redeeming early exits at the expected end-of-term rate, target APY, or accrued-but-unrealized yield; early redeemers drain realized assets, late redeemers find a shortfall.
- **How to confirm**: early-redeem a large share before yield is realized and check remaining assets vs remaining claims.
- **False positives**: early redemption uses realized `totalAssets/totalSupply` or charges a penalty covering the gap.
- **Fix**: price early exits at realized value; accrue projected yield only when received.
- **Source**: pashov/skills@749903d attack-vectors #51 (MIT)

### W3-83 Per-leg token/route fields not cross-validated (incl. empty swap path) · default P0
- **What to look for**: multi-step flows (deposit → swap → bridge → withdraw) where each leg takes its own user-specified token/amount without checking it equals the previous leg's output; empty swap data returning the input amount without `require(tokenIn == tokenOut)`; output token measured from the contract's total balance instead of the delta.
- **Also check**: User-supplied trade data must not choose the trade kind: an exact-out mode with an allowance sized from the caller's limit lets the caller buy any amount with the contract's balance; pin the mode and the allowance (Notional Exponent Sherlock H-10, https://github.com/sherlock-audit/2025-06-notional-exponent-judging/issues/715).
- **How to confirm**: deposit token A but name token B as swap output/withdraw token with empty swap data; check whether the contract pays out its B balance.
- **False positives**: each leg's input derived from the previous leg's actual output (balance delta); contract holds no idle balances.
- **Fix**: carry token and amount through the pipeline from on-chain results; `if (data.length == 0) require(tokenIn == tokenOut)`.
- **Source**: pashov/skills@749903d attack-vectors #105, #120 (MIT)

### W3-107 Two-leg operations: the end leg is not bound to what the start leg recorded · default P1
- **What to look for**: flows split into a start and an end step (start/end rebalance, flash borrow/repay, begin/finish withdraw, request/settle, open/close in the same transaction or later) where the end step re-reads its parameters from the caller (destination asset, account, pool entry, amount owed) instead of from a record written by the start step. The end leg can then name a different asset, repay into the wrong account or close with an amount that does not cover what was taken. Also: the start step does not check the operation is warranted (the source actually needs rebalancing, the destination is an allowed entry).
- **Chain specifics**: EVM: flash loan callback that trusts arguments instead of stored loan state. Solana: a start instruction that checks the paired end instruction through the instructions sysvar but not every account it will use (SOL-28). Soroban: two entry points in one transaction sharing state in Temporary storage.
- **How to confirm**: run the start leg, then the end leg with a different destination mint, account or amount; check whether the end accepts it and what the pool loses.
- **False positives**: the start leg stores every parameter the end uses (asset, account, amount, expected value), checks each account it names against the protocol's own registry (allowed mint, pool entry, vault), and the end reads only that record and clears it. A value check across the pair (value after ≥ value before) does not close this when the start leg accepts an account that was never validated: write one row per account the start leg names.
- **Fix**: persist a start record (asset ids, accounts, amount, value before) and make the end leg verify against it, enforce a value invariant across the pair, then delete the record.
- **Source**: bench solana-4 OS-SCT-ADV-01

### W3-84 Record written without checking the key is free · default P1
- **What to look for**: `orders[id] = ...`, `requests[user] = ...`, `refunds[key] = ...` overwriting an existing unclaimed record (id chosen by caller, per-user single slot, hash without nonce), so a victim's pending claim is erased or redirected.
- **Also check**: Ids issued by an external provider (VRF or entropy sequence numbers, bridge nonces) are unique only per provider; key pending records by (provider, id) and resolve or clear them when the provider changes (Megapot C4 M-06, https://code4rena.com/reports/2025-11-megapot).
- **How to confirm**: create a record for victim, then call the writer with the same key from attacker/victim and check the old value.
- **False positives**: keys include a monotonic nonce; `require(records[key].amount == 0)`.
- **Fix**: existence check or append-only ids.
- **Source**: pashov/skills@749903d attack-vectors #119 (MIT)

### W3-106 Update-only "upsert" over a zero-initialised fixed-size array · default P2
- **What to look for**: fixed-size arrays or slot tables created with default (zeroed) entries, plus a setter that only updates entries whose key already matches (`for e in arr { if e.key == key { e.value = v } }`) and never inserts into an empty slot. Every update silently does nothing, so the per-key value (auction end, cap, last update time) is never written and every check that reads it passes against zero. The mirror bug: an insert that matches the zero key, so the default address or id gets data.
- **Chain specifics**: EVM: `struct[10]` in storage with a find-and-update loop. Solana: fixed arrays in zero-copy accounts (SOL-61). Soroban: a missing map entry read with a default value (SOR-23).
- **How to confirm**: call the setter on a fresh account for a new key and read the stored value back; call it with the zero key.
- **False positives**: the setter inserts into the first free slot when no key matches and fails when the table is full; zero is never a valid key.
- **Fix**: implement find-or-insert, reject the zero key, revert when no slot is free, and test the first write.
- **Source**: bench solana-3 3.2.9

### W3-109 Removing an entry from a list corrupts the entries that remain · default P1
- **What to look for**: removal from an array, vector or packed list (validator lists, market lists, reward tokens, basket members, order books) by swap-with-last, shift-down or manual memcpy: off-by-one in the copy range, copying from or to the wrong offset, a length decremented before or after the wrong step, a removed index that other records still hold (positions, per-entry balances, a parallel array not shifted the same way), or removal while the entry still carries value.
- **Chain specifics**: EVM: swap-and-pop that leaves a moved element's index mapping stale. Solana: lists packed in account data or zero-copy arrays shifted with `copy_within` / `sol_memmove` (SOL-59, SOL-61). Soroban: `Vec::remove` on a `Vec` mirrored by an index map (SOR-70).
- **How to confirm**: build a list of three or more distinct entries, remove the first, a middle and the last one, and compare every remaining entry field by field with the expected list; check every record that stores an index into the list.
- **False positives**: removal only from the end; entries are addressed by stable key, not position; parallel structures are updated in the same helper and covered by a test with distinct entries.
- **Fix**: one removal helper used everywhere, a test with distinct entries at every position, stable keys instead of indices, and a guard that the entry holds no value before removal.
- **Source**: bench solana-4 ND-SCT01-H1

### W3-110 Steps of one flow read the same quantity from different snapshots · default P2
- **What to look for**: a flow split across instructions or calls (distribute then crank, accrue then claim, settle then pay out, snapshot then vote) where each step reads a shared quantity (total supply, supply including pending fees, total shares, index) at a different time or with a different definition, so the amounts do not add up: one step counts pending fees or minted-but-unclaimed shares and the other does not, or a mint between the steps changes the denominator.
- **Chain specifics**: EVM: `totalSupply()` read in two transactions of a keeper flow. Solana: a crank instruction recomputing supply from the mint after another instruction minted fees. Soroban: a cached total in instance storage next to a live SAC supply (SOR-26).
- **How to confirm**: list each step's reads of the shared quantity with their definition; run step 1, mint or burn in between, run step 2, and sum what was paid out against what was set aside.
- **False positives**: step 1 stores the quantity it used and step 2 reads only that stored value; or the quantity cannot change between steps.
- **Fix**: snapshot the quantity once (with one definition) and pass or store it for the later steps; assert the total paid equals the total set aside.
- **Source**: bench solana-3 3.2.7

### W3-85 Duplicate entries in caller-supplied arrays · default P0 (P2 when duplicates only waste gas)
- **What to look for**: `claim(ids[])`, `withdraw(positions[])`, `vote(gauges[], weights[])`, `liquidate(accounts[])`, signature arrays for multisig thresholds — no uniqueness check, and per-item state is checked before but updated after the loop (or not keyed per item), so the same id counts several times.
- **How to confirm**: pass `[id, id]` and compare payouts/votes/signature count with `[id]`.
- **False positives**: strictly increasing ids required; per-item state zeroed inside the loop before the next iteration reads it.
- **Fix**: `require(ids[i] > ids[i-1])` or a seen-mapping; update per-item state inside the loop.
- **Source**: pashov/skills@749903d attack-vectors #204 (MIT)

### W3-86 Invariant or cap enforced on one entry path only · default P1
- **What to look for**: supply caps, max position size, collateral ratio, per-user limits or pause checks enforced in `deposit()` but not in `mint()`, `depositFor`, reward compounding, interest accrual, settlement, liquidation, migration, or emergency paths.
- **Also check**: Alternate entry points that re-implement the main pipeline, such as a flash-loan entry beside a batch entry, often skip status, enabled-asset, max-position or cap checks; token extension hooks (compliance, votes checkpoints, caps, freezes) must run on every mint, burn, recovery, admin-mint and `transfer_from` path (Blend v2 C4 M-01 and Certora M-01, bench soroban-2; OZ stellar-contracts v0.7 M-01, M-02, v0.8 M-01). When the protocol wraps an external market (Morpho, Aave, Euler), users can often use that market directly; a price adjustment or check applied only in the router must live in the oracle or collateral token so that it also holds for direct use (Notional Exponent Sherlock H-4, https://github.com/sherlock-audit/2025-06-notional-exponent-judging/issues/450).
- **Variant branches**: where code branches on a kind, role or authority type (`if kind == X { .. } else { .. }`, a `match` with a catch-all arm), list every variant of the enum and confirm each lands in the branch its account layout and privileges require. Derived forms of a variant (session, delegated, wrapped or sub-account forms of X) often fall into the `else` branch and get the other variant's account indexes, signer handling or restrictions.
- **Phase and allowlist gates**: a restriction meant for a phase (whitelist-only creation, allowlisted sale, KYC-only mint) must sit on every entry point that reaches the same outcome: the NFT-gated or signature variant beside the whitelist variant, the batch beside the single call. List the outcome, then every function that produces it, and check the gate on each.
- **How to confirm**: for each invariant list every function that changes the guarded quantity (per variable, as in W3-02) and confirm each checks it; exceed the cap via the unchecked path.
- **False positives**: invariant checked in a shared internal function or a post-condition modifier on all writers; the path without the check gives the attacker nothing that a direct call with the same signatures or permissions already gives (a guard that one handler has and another lacks is a finding only when reaching the second handler that way gains something).
- **Fix**: centralize in `_checkInvariants()` called by every writer; invariant fuzz tests across all entry points.
- **Source**: pashov/skills@749903d attack-vectors #251 (MIT); W3-02, W3-61; bench solana-11 (0.2.3 validation); Sherlock 2025-03 Crestal Network M-6

### W3-87 Locks and per-account limits bypassed by modification or receipt transfer · default P2 (P1 when it unlocks reward or governance weight)
- **What to look for**: minimum lock/cooldown enforced on create/remove but not on increase/decrease (keep a tiny old position, top up right before a reward/fee event, decrease after); per-address withdrawal/rate limits bypassed by transferring shares to fresh addresses; lock timestamps not reset when receipts move.
- **Also check**: On account or position owner transfer, reset or re-derive every per-owner field (payout or emissions destination, delegates, session keys); a permissionless claim that pays a stored destination keeps paying the previous owner (marginfi v2 Ackee M12, https://github.com/mrgnlabs/marginfi-v2/blob/main/audits/June_03_2026_ackee_fullAudit.pdf).
- **How to confirm**: create a dust position, wait out the lock, increase massively, capture the event, decrease; split shares across addresses and withdraw beyond the limit.
- **False positives**: `lastModified` updated on every increase; limits tracked per position/underlying; receipts non-transferable or transfers reset locks.
- **Fix**: lock applies to newly added amount (weighted lock time); limits keyed by position, transfers inherit or reset limits.
- **Source**: pashov/skills@749903d attack-vectors #73, #227 (MIT)

### W3-89 Aggregator vault accepts deposits it cannot deploy · default P2
- **What to look for**: aggregator/meta-vault `maxDeposit` not reflecting combined sub-vault capacity; excess sits idle earning nothing and dilutes all depositors; allocation order fixed regardless of caps.
- **How to confirm**: fill sub-vault caps then deposit and compare APY/share price evolution.
- **False positives**: `maxDeposit = Σ sub-vault remaining capacity`; idle buffer bounded by design.
- **Fix**: cap deposits at deployable capacity; route excess to a fallback strategy.
- **Source**: pashov/skills@749903d attack-vectors #80 (MIT); EVM-47

### W3-90 Rewards emitted by the underlying protocol never claimed or forwarded · default P2
- **What to look for**: vaults/strategies depositing into Aave/Morpho/Convex/Pendle/staking modules that emit extra reward tokens but have no `claim` path, or claim to the vault without distribution or sweep, so rewards accrue to nobody.
- **How to confirm**: list the reward tokens of each integrated protocol and trace where they go.
- **False positives**: harvest claims and distributes or compounds; explicit treasury sweep for non-core tokens (excluding user assets, W3-46).
- **Fix**: add `claimRewards()` with distribution; track reward tokens dynamically.
- **Source**: pashov/skills@749903d attack-vectors #183 (MIT)

### W3-92 Boundary errors: `<` vs `<=`, first and last iteration, skipped updates · default P2 (P1 when the boundary lets a check pass that should fail on funds or permissions)
- **What to look for**: threshold, deadline, cap and health comparisons whose equality case disagrees with the spec or with a sibling function (`deposit` uses `<=` cap, `mint` uses `<`); loops whose first or last element is handled differently (`i = 1` start, `length - 1` end, an early `break`/`continue` that skips the state update for that element); inverted or mis-combined conditions (`&&` where `||` was meant, De Morgan mistakes); index arguments not bounds-checked or stale after a swap-and-pop removal.
- **Also check**: Running min/max searches must update both the best value and its index; updating only the index compares every later element with the initial value (Bluefin Pro OtterSec OS-FDX-ADV-11, https://github.com/fireflyprotocol/bluefin-pro-contracts-public/blob/main/audits/bluefin_firefly_dex_audit_final.pdf). Status checks on multi-state lifecycles (warmup, active, cooldown) classify every intermediate state the way the dependency program does (Jito Tip Router Offside Labs 4.9, https://github.com/jito-foundation/jito-tip-router/blob/master/security_audits/offside.pdf).
- **How to confirm**: for each comparison on a protected quantity, test exactly at the boundary (cap, deadline second, health = 1) and one unit on either side; test loops with 0, 1 and many elements and with the target element first and last.
- **False positives**: the spec defines the equality case and every sibling function uses the same operator; tests cover the boundary.
- **Fix**: define the boundary once (a shared internal check) and test it; never `continue` past a state update.
- **Source**: Cyfrin audit-checklist SOL-Basics-Math-10, SOL-Heuristics-7, SOL-Heuristics-8, SOL-Basics-AL-1/5/8/13 (link only); OWASP SCSVS S7.2 (link only)
