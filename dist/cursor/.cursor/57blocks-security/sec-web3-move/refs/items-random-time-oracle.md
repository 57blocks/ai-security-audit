# sec-web3-move items: randomness, time, oracles and front-running

Part of [sec-web3-move](../SKILL.md). Its "Read first" section, attacker model and platform guarantees apply to every item here.

### MOV-37 [Sui] Misuse of `Random` · default P1 (P0 for high-value lotteries)
- **What to look for**: the function consuming `Random` is not a **private `entry`** (the compiler / `public_random` lint rejects or warns on `public` functions taking `Random`/`RandomGenerator`); accepts `RandomGenerator` as a parameter (caller can pre-seed the generator); returns or exposes the random result before an abort, or runs a costly branch only after checking the result. In a PTB only `TransferObjects`/`MergeCoins` are allowed after using `Random`, but do not rely on that to protect business logic.
- **How to confirm**: can the result be observed and aborted on in the same transaction (test-and-abort), or filtered through the gas budget (MOV-39)?
- **False positives**: randomness used only for valueless cosmetic attributes.
- **Fix**:
  ```move
  entry fun draw(r: &Random, game: &mut Game, ctx: &mut TxContext) { // private entry, no return value
      let mut g = random::new_generator(r, ctx);
      let win = g.generate_u64_in_range(1, 100) <= game.odds;
      settle(game, win, ctx); // win/lose paths cost similar gas
  }
  ```
- **Source**: sui-docs@1c8d524f security/best-practices.mdx §onchain-randomness, randomness-onchain.mdx; sui-move-security-review/time-and-randomness.md SM-L2

### MOV-38 [Aptos] `#[randomness]` function is composable (test-and-abort) · default P1 (P0 for high-value lotteries)
- **What to look for**: a function calling `aptos_framework::randomness` is `public` / `public entry` and suppresses the compiler check with `#[lint::allow_unsafe_randomness]`; or a private helper was changed to `public`. The attacker calls it from their own module, checks the result (e.g. `exists<WIN>(addr)`), and aborts and retries if unsatisfied.
- **How to confirm**: the VM requires the outermost frame of the call stack to be a private entry function with `#[randomness]`; search for `allow_unsafe_randomness`.
- **False positives**: random functions callable only by admin.
- **Fix**: `#[randomness] entry fun play(user: &signer) { .. }` (no `public`); keep randomness-related helpers private.
- **Source**: aptos-docs@07181b6c move-security-guidelines.mdx §Randomness - test-and-abort; randomness.mdx

### MOV-39 [General] Asymmetric gas across random-outcome branches (undergasing) · default P1
- **What to look for**: the winning path uses less gas than the losing path (or vice versa); the attacker sets a gas limit just enough for the favorable branch so the unfavorable branch fails out-of-gas, then retries. Aptos docs state the randomness API does not prevent this attack.
- **How to confirm**: measure the gas of both branches; is the unfavorable branch significantly more expensive?
- **False positives**: the result is committed in this transaction and executed in the next (commit-reveal).
- **Fix**: favorable branch consumes ≥ the unfavorable one; or this transaction only records the random result and the next transaction settles; or only admin/keeper may trigger the draw.
- **Source**: aptos-docs@07181b6c move-security-guidelines.mdx §Randomness - undergasing; sui-docs@1c8d524f security/best-practices.mdx "Balance gas across outcome paths"

### MOV-40 [General] Wrong time source and units · default P2 (P1 when the error disables a protective control for every user)
- **What to look for**: **[Sui]** deadlines/auctions/vesting use `ctx.epoch_timestamp_ms()` (epoch start time, unchanged for about 24 hours) instead of `clock.timestamp_ms()` from `Clock` (`0x6`); **[Aptos]** mixing `timestamp::now_seconds()` and `now_microseconds()`; mixing milliseconds/seconds with oracle timestamp units (a `cooldown_end` stored in seconds compared with `clock.timestamp_ms()` always passes).
- **Also check**: public functions that take `now` or `current_time` as a `u64` argument instead of reading `Clock` or `timestamp::now_seconds()` let the caller choose the time for fee windows, partner rates and expiry (MoveBit Cetus Aptos 5.2, https://github.com/movebit/Sampled-Audit-Reports/tree/main/reports).
- **How to confirm**: can operations still be performed within the same epoch after the deadline? Are unit conversions consistent? Write a test that starts the cooldown and calls the guarded function one second later.
- **Severity**: a unit or source error that makes a protective control (cooldown, unstake delay, lockup, timelock, auction end) ineffective **for every user** is P1 even though no principal is taken directly: the control exists to protect the protocol and its users, and losing it changes the risk of every position. Keep P2 when the error only shifts timing by a bounded amount or affects one path.
- **False positives**: only epoch precision is needed (e.g. per-epoch reward distribution).
- **Fix**: `assert!(clock.timestamp_ms() <= order.deadline_ms, EExpired);` store and compare times in one unit, named in the field (`cooldown_end_ms`).
- **Source**: sui-move-security-review/time-and-randomness.md SM-L1; bench sui-1 H-01 (Elixir sdeUSD `unstake` compares ms with a seconds value, cooldown disabled; rated P2 by the baseline, expected P1): https://github.com/pashov/audits/blob/master/team/pdf/Elixir-security-review_2025-08-17.pdf

### MOV-41 [General] Oracle price not validated for freshness, confidence interval, exponent, feed ID and future timestamps · default P1
- **What to look for**: Pyth: using a read interface that does not check age, not using `get_price_no_older_than` (or equivalent) to bound `max_age`, ignoring `conf` (should reject when the confidence interval is too wide), mishandling a negative `I64` `expo`, `PriceInfoObject`/price identifier supplied by the caller without comparing to the expected feed ID (on Sui the caller can pass any `PriceInfoObject`); Switchboard: result timestamp and variance not checked; single price source with no fallback.
- **Also check**: a future-dated publish time: `now - publish_time` aborts when the oracle timestamp is ahead of the chain clock (clock skew or a signed update from the future), so every price read halts; compute age as `if (publish_time > now) 0 else now - publish_time` and bound how far ahead is accepted (Thala Swap, OtterSec, Jan 2025, "Underflow Due to Future-dated Oracle Timestamp", indexed in the Move Vulnerability Database, link only: https://movemaverick.github.io/move-vulnerability-database/ ). Also a "last updated" field bumped by unrelated writes (config change, fee update, a permissionless refresh with no new price), which makes a stale price look fresh (MOV-59).
- **How to confirm**: pass another asset's feed object, a stale price, a wide-confidence price, and see whether they are accepted.
- **False positives**: read-only display use.
- **Fix**: store the expected feed ID and compare along the lines of `assert!(price_info_object::get_price_info_from_price_info_object(p).get_price_identifier() == cfg.feed_id)`; `assert!(conf * 10000 / price <= MAX_CONF_BPS)`; normalize uniformly to protocol precision. (Exact APIs depend on the Pyth/Switchboard SDK version in use)
- **Source**: sui-docs@1c8d524f security/best-practices.mdx "Validate offchain data"; aptos-docs@07181b6c move-security-guidelines.mdx §Price Oracle Manipulation; corresponds to W3-12, W3-14, W3-16

### MOV-42 [General] Front-running and caller constraints not enforced on-chain · default P1
- **What to look for**: result disclosure and settlement in two transactions (`set_winning_number` first, then `evaluate`), allowing bets to be inserted in between; swap/withdraw `min_out`, `deadline`, `max_price` set only in the SDK and not asserted in Move; **[Sui]** everything in a PTB is attacker-controlled.
- **How to confirm**: can a transaction inserted in between profit? Is a call with `min_out = 0` accepted?
- **False positives**: none.
- **Fix**: reveal and settle in the same function; `assert!(out >= min_out, ESlippage); assert!(clock.timestamp_ms() <= deadline, EExpired);`
- **Source**: aptos-docs@07181b6c move-security-guidelines.mdx §Front-running; sui-move-security-review/object-lifecycle.md SM-D1; corresponds to W3-33~36

### MOV-59 [General] Query, quote or refresh function changes state at a time the attacker chooses · default P1 (P0 when the changed value drives minting, pricing or liquidation)
- **What to look for**: Move forms of the chain-agnostic class (principle: sec-web3-common W3-112):
  - `get_*`, `quote_*`, `preview_*` or `calc_*` that take `&mut Pool` / `&mut Market` and update an index, rate, snapshot or cache as a side effect, callable by anyone in any PTB position;
  - **[Aptos]** `#[view]` functions that reach `borrow_global_mut`, `move_to` or `move_from` (lint `mutable_view_function`); views are callable from other modules, not only from RPC;
  - a permissionless `update_references` / `refresh` / `sync` that bumps `last_update_ts` or a reference price unconditionally, which resets a volatility or decay window, restarts a TWAP, or makes a stale value look fresh;
  - a "price last updated" field written by unrelated updates (MOV-41).
- **How to confirm**: list every function whose name says read or refresh and grep its body for `&mut` parameters and writes; for each write, construct a PTB that calls it right before a deposit, swap or liquidation and compare the result with and without the call.
- **False positives**: the update is idempotent within a timestamp (re-running it in the same ms changes nothing) and running it earlier cannot change what the next state-changing call computes.
- **Fix**: split reads (`&` only) from accruals; make refresh update the timestamp only when the reference value actually changes; let the state-changing entry points accrue internally instead of relying on a separate public refresh.
- **Source**: Nemo incident 2025-09 (a query function that could change state, shipped in an unaudited upgrade): https://olivine-hydrofoil-637.notion.site/Nemo-Security-Incident-Cause-Process-and-Fund-Tracing-Report-V1-1-26a6b8723d8a80e29cb8cb48fe1390f2 ; Magma DEX (Three Sigma) "Unconditional timestamp update in `update_references` allows volatility fee manipulation", indexed in the Move Vulnerability Database (link only): https://movemaverick.github.io/move-vulnerability-database/ ; aptos-core@1d701f7ed4 move-linter `mutable_view_function.rs`

### MOV-60 [General] Predictable pseudo-randomness used instead of the randomness API · default P1 (P0 when it decides a high-value prize or mint rarity)
- **What to look for**: lotteries, trait rolls, matching or validator selection seeded from values the caller can predict or grind: **[Sui]** `tx_context::digest(ctx)`, `tx_context::fresh_object_address`, UID or object ID bytes, `ctx.epoch()`, `clock.timestamp_ms()`, a stored seed updated by the previous user; **[Aptos]** `transaction_context::get_transaction_hash()`, `generate_auid_address`, `account::get_sequence_number`, `timestamp::now_microseconds()`, block height. Hashing these (`sha3_256`, `blake2b256`) does not make them unpredictable. MOV-37 and MOV-38 cover misuse of the real APIs.
- **How to confirm**: show that the attacker can compute the outcome before submitting (dry-run with `sui client dry-run` / `aptos move simulate`) or can vary an input it controls (gas price, PTB contents, object creation order, sender address) until the outcome is favourable.
- **False positives**: the value is only cosmetic, or it seeds a commit-reveal where the secret is committed before the predictable part is known.
- **Fix**: Sui `sui::random::Random` in a private `entry` (MOV-37); Aptos `aptos_framework::randomness` in a private `#[randomness] entry` (MOV-38); otherwise commit-reveal with a deadline.
- **Source**: pantheraudits/move-auditor SUI-43 digest/UID as randomness (link only): https://github.com/pantheraudits/move-auditor ; Move Vulnerability Database front-running "The seed for minting does not update" (link only): https://movemaverick.github.io/move-vulnerability-database/ ; sui-docs@1c8d524f randomness-onchain.mdx; corresponds to W3-36
