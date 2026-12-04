# sec-web3-soroban items: arithmetic, fixed point and ledger time

Part of [sec-web3-soroban](../SKILL.md). Its "Read first" section, attacker model and platform guarantees apply to every item here.

### SOR-27 Release profile missing `overflow-checks = true` · default P1
- **What to look for**: `[profile.release]` in `Cargo.toml` lacks `overflow-checks = true`; in release builds `+ - *` wrap silently (Scout detector: `overflow-check`). In a workspace only the root `Cargo.toml` profile takes effect.
- **Also check**: `overflow-checks` set in a member or dependency crate's `Cargo.toml` is ignored; only the workspace-root profile counts (Veridise RedStone Stellar APP-VUL-005). Values that must wrap (TWAP price accumulators) should use explicit `wrapping_*`, not a workspace-wide `overflow-checks = false` (soroswap/core@3447d89). Non-primitive big integers such as `ethnum::U256` wrap in release builds even with `overflow-checks = true` (Quarkslab Allbridge Estrela HIGH-1; see SOR-74). `u32` ledger-sequence deltas inside the same ledger (`seq - (seq + 1)`) depend on overflow-checks to trap instead of wrapping (Blend v1 Certora BLRC-018). With overflow-checks off, the SDK itself mis-computed `Bytes::slice`, `Vec::slice` and `Prng::gen_range::<u64>` bounds before soroban-sdk 22.0.9 / 23.5.1 / 25.0.2 (GHSA-96xm-fv9w-pf3f).
- **How to confirm**: check the profile actually used for the build (workspace root).
- **False positives**: all arithmetic already uses `checked_*` and handles `None` (still recommended to enable as a backstop).
- **Fix**:
  ```toml
  [profile.release]
  overflow-checks = true
  panic = "abort"
  ```
- **Source**: coinfabrik/scout-audit@f99a7982 4-overflow-check.md; stellar/stellar-dev-skill@313832e9 skills/smart-contracts/SKILL.md (release profile); GHSA-96xm-fv9w-pf3f https://github.com/stellar/rs-soroban-sdk/security/advisories/GHSA-96xm-fv9w-pf3f; RedStone https://veridise.com/wp-content/uploads/2025/10/VAR-Redstone-251006-Oracles-SDK-V2.pdf

### SOR-28 Unchecked arithmetic and type truncation · default P1
- **What to look for**: funds-related `a * b / c` without `checked_*`; `as u32` / `as i64` truncating i128; subtracting times/ledger numbers can underflow (Scout detector: `integer-overflow-or-underflow`). Even with overflow-checks, an overflow panic DoSes liquidation/settlement paths that depend on it.
- **Also check**: value-carrying amounts typed `u32`/`u64` or capped at `i64::MAX` (a `u32` sale price caps at about 429 USDC with 7 decimals: OZ v0.3.0 audit C-01; vault `max_deposit` as `i64::MAX`: OZ v0.5.0 M-14); `u128 as i128` and `try_into().unwrap()` casts; `vec.len() - 1` on an empty `Vec` (u32 wrap or trap: Peridot Halborn HAL-61, bench soroban-3); unchecked `i128` `sum()` over fees (LayerZero Stellar endpoint Code4rena NC-20); division or remainder by a divisor that can reach 0 (empty reserve or supply), which panics on liquidation paths (XOXNO Scout `division-by-zero`); `I256::MIN / -1` (OZ v0.7.0 L-02). `U256`/`I256` checked operations (`checked_add`, `checked_mul`, `checked_pow`, ...) exist only from protocol 26 (CAP-82); the older `add`/`mul`/`pow` trap on overflow, so they are a DoS, not a wrap.
- **How to confirm**: find all arithmetic and `as` conversions on `i128`/`u64`/`u32`, and test with boundary values.
- **False positives**: the value range is provably bounded (e.g. multiplying constants).
- **Fix**:
  ```rust
  let out = amount.checked_mul(price).and_then(|v| v.checked_div(SCALE))
      .ok_or(Error::MathOverflow)?;
  let n: u32 = u32::try_from(len).map_err(|_| Error::Overflow)?;
  ```
  For 256-bit use `checked_*` on `U256`/`I256` (protocol 26+).
- **Source**: stellar/stellar-dev-skill@313832e9 security.md §5; coinfabrik/scout-audit@f99a7982 21-integer-overflow-or-underflow.md; CAP-82 https://github.com/stellar/stellar-protocol/blob/master/core/cap-0082.md; stellar/rs-soroban-sdk@bd6cc60f soroban-sdk/src/num.rs; OZ audits https://github.com/OpenZeppelin/stellar-contracts/tree/main/audits

### SOR-29 i128 amount not checked for non-negativity · default P0
- **What to look for**: an `amount: i128` argument without an `amount > 0` (or `>= 0`) check; `transfer(from, to, -1000)` pulls money from `to`; a negative deposit is a reverse withdrawal; a negative fee becomes a reward.
- **Also check**: `checked_sub` on `i128` does not catch a negative result (`5 - 10 = -5` is not an overflow), so `collateral.checked_sub(amount)` still needs an explicit `amount <= collateral` check (RV OctoLend A6: collateral went negative and the vault was drained). Negative fee, referral or allocation parameters flip a subtraction into an addition (Phoenix Veridise V-PHX-VUL-002, Critical, bench soroban-4: negative `referral_fee` inflated the swap output; RV OctoLend A1: negative `allocate` amount). Check every signed parameter, not only `amount`.
- **How to confirm**: call every entry point that takes an amount with a negative number.
- **False positives**: the amount is passed directly to a SAC/standard token and this contract's accounting does not depend on its sign (the SAC rejects negatives, but **this contract's accounting** may already have been modified).
- **Fix**:
  ```rust
  if amount <= 0 { return Err(Error::InvalidAmount); }
  ```
- **Source**: stellar/stellar-dev-skill@313832e9 security.md §5, development.md Data types; RV OctoLend https://github.com/runtimeverification/publications/blob/main/reports/smart-contracts/OctoLend.pdf; Phoenix https://github.com/Phoenix-Protocol-Group/phoenix-contracts/blob/main/docs/VAR_MoonBite_240103_OfficialR.pdf

### SOR-30 Precision loss, wrong rounding direction, `^` mistaken for exponentiation · default P1
- **What to look for**: divide before multiply (Scout: `divide-before-multiply`); share mint/redeem rounding in the user's favor (first-depositor/donation attacks, see sec-web3-common); `10 ^ decimals` is actually XOR (Scout: `incorrect-exponentiation`).
- **Also check**: a percentage fee rounds to 0 on low-decimal assets or small amounts, so splitting a trade avoids the fee (Cables finding 532 via stellarsecurityportal.com); integer APR caps or per-ledger compounding over ~5 s ledgers truncate to 0 when updates are frequent (Blend v2 Code4rena M-15, fee-vault APR cap, bench soroban-2; RV OctoLend A9); do not advance `last_accrual` when the computed increment is 0, or interest is suppressed forever; redeeming to 0 assets must revert (OZ v0.8.0 audit L-05).
- **How to confirm**: round-trip tests with small amounts and extreme ratios (does deposit -> withdraw yield a profit?).
- **False positives**: the error is bounded and favors the protocol.
- **Fix**: multiply before dividing; round mint down and the shares required for redeem up; `10_i128.checked_pow(d)`.
- **Source**: coinfabrik/scout-audit@f99a7982 1-divide-before-multiply.md, 20-incorrect-exponentiation.md; stellar/stellar-dev-skill@313832e9 development.md DeFi patterns; Blend v2 https://code4rena.com/reports/2025-02-blend-v2-audit-certora-formal-verification; RV OctoLend https://github.com/runtimeverification/publications/blob/main/reports/smart-contracts/OctoLend.pdf

### SOR-73 Ledger time semantics: shared timestamps, same-ledger caches, ledger-count vs wall clock · default P1 (P2 when only a display value or a non-financial window is affected)
- **What to look for**:
  - `if now == last_update { return cached }` memoization keyed on `env.ledger().timestamp()` or `sequence()` for a value another contract or transaction can change in the same ledger (exchange rate, b_rate, share price). All transactions in a ledger share one timestamp and sequence, and one user can bundle deposit -> state change -> withdraw in the same ledger or one batched invocation.
  - `elapsed = now - last; rate = x / elapsed` with no `elapsed == 0` guard, and "once per ledger/second" limits written as `now > last_ts`.
  - Constants converting ledgers to time (`17_280` per day, `5` s per ledger, `blocks_per_year`) used for lockups, interest, vesting, spending-limit windows; mixing `sequence()` and `timestamp()` in one comparison; a window written in the wrong unit (1 728 instead of 17 280 ledgers).
  - Why: ledger close time is a network setting validators can change (CAP-70, protocol 23), and the observed cadence has differed from 5 s. Under CAP-88 (protocol 30, implemented but not live at the time of writing) close times get millisecond resolution while Soroban's `timestamp()` stays in whole seconds, so consecutive ledgers can return the same timestamp. Validators choose close time within a small bound, so it can be shifted by seconds.
- **How to confirm**: in a test, keep `env.ledger().set_timestamp(t)` fixed while `set_sequence_number(n + 1)`, and run accrual, TWAP, rate-limit and cache paths (division by zero, skipped update or bypass = confirmed); for same-ledger caches, run deposit -> rate-changing action -> withdraw without advancing the ledger.
- **False positives**: the cached value cannot change within a ledger; windows long enough that seconds of skew and cadence drift are immaterial.
- **Fix**: recompute rates that other actors can move instead of caching per ledger; guard `elapsed == 0`; time-based logic uses `timestamp()`, ledger-count logic uses `sequence()`, and security windows never convert between them with a constant; rate limits use explicit per-key counters.
- **Source**: Blend v2 Code4rena M-11 (bench soroban-2) https://code4rena.com/reports/2025-02-blend-v2-audit-certora-formal-verification; CAP-88 https://github.com/stellar/stellar-protocol/blob/master/core/cap-0088.md (Soroban ledger timestamp); CAP-70 https://github.com/stellar/stellar-protocol/blob/master/core/cap-0070.md; Belvast-Innovation/Breakwater RollingCap demo (1 728 vs 17 280 ledgers); RV FxDAO B1.2 (5 s vs ~6 s ledgers) https://github.com/runtimeverification/publications/blob/main/reports/smart-contracts/FxDAO.pdf

### SOR-74 Fixed point and wide integers: wrapping bigints, signed division, misused floor/ceil · default P1
- **What to look for**:
  - `ethnum::U256`/`I256` (and other non-primitive bigint crates) in invariant maths: in release builds they wrap on overflow even with `overflow-checks = true`. The SDK's host-backed `U256`/`I256` trap instead (SOR-28).
  - `I256::MIN / -1` and `i128::MIN / -1`, `abs()` of `MIN`.
  - Negative `i128` division truncates toward zero, so `-7 / 2 == -3`: rounding favors the debtor or the loser of negative PnL; use `div_euclid` or an explicit floor/ceil.
  - `checked_sub` on `i128` does not reject a negative result (SOR-29).
  - `fixed_mul_floor` / `fixed_mul_ceil` / `fixed_div_*` with the direction reversed: payouts and fees owed by the protocol rounded up, debt rounded down; repeated small claims then drain the pool.
  - Scaling by `1e18` or `10^shift` before dividing: `a * b * 1e18` overflows `i128` for realistic 18-decimal amounts; cube/cbrt and weight sums overflow in stableswap invariants when an amplification parameter is unbounded.
- **How to confirm**: property or fuzz tests at the extremes (max supply with 18 decimals, A at its max, negative inputs) comparing against an exact `I256`/big-rational reference; check the release build profile and the bigint crate in use.
- **False positives**: bounds on every input that provably keep intermediates in range; rounding error bounded and in the protocol's favor.
- **Fix**: use host `U256`/`I256` with `checked_*` (protocol 26+) or `i128::checked_*` with explicit range checks; bound parameters such as A; choose the rounding direction per operation (protocol-favoring) and test each; avoid `ethnum` for security-critical maths or check every operation with its `checked_*` API.
- **Source**: Quarkslab Allbridge Estrela HIGH-1 https://allbridge.io/assets/docs/reports/24-03-1573-REP-Allbridge-Estrela-Review-V1.1.pdf; allbridge-io/allbridge-core-soroban-contracts@600a5a9; xycloo/xycloans@b26e012 (`fixed_mul_ceil` fee payout); RV OctoLend A6 https://github.com/runtimeverification/publications/blob/main/reports/smart-contracts/OctoLend.pdf; OZ v0.7.0 audit L-02 https://github.com/OpenZeppelin/stellar-contracts/tree/main/audits; stellar/rs-soroban-sdk@bd6cc60f soroban-sdk/src/num.rs (`I256::checked_div`)
