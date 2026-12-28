# sec-web3-solana items: arithmetic and time

Part of [sec-web3-solana](../SKILL.md). Its "Read first" section, attacker model and platform guarantees apply to every item here.

### SOL-31 Release build without overflow checks / raw arithmetic · default P1 (P0 when it directly affects balances)
- **What to look for**: `cargo build-sbf` is a release build, where `overflow-checks` is **off** by default and `a + b` wraps silently; `[profile.release]` placed in the program crate's `Cargo.toml` (Cargo only reads profiles from the workspace root; those in members are ignored); AI removed this setting from the Anchor template.
- **Also check**: unchecked multiplication or addition of caller-supplied sizes and counts (`capacity * item_size`, `num_accounts * account_size`) in allocators, layout or realloc sizing: with overflow checks off, a wrapped size makes later index and bounds math read or write outside the allocated region. Rate it by what the wrapped size breaks (overwritten state, out-of-bounds access), not as a hardening note.
- **How to confirm**: `grep -A5 'profile.release' Cargo.toml` (workspace root); boundary-test amounts with `u64::MAX`.
- **False positives**: overflow-checks is on and critical paths use `checked_*` returning explicit errors.
- **Fix**:
  ```toml
  # workspace root Cargo.toml
  [profile.release]
  overflow-checks = true
  ```
  `let bal = user.balance.checked_add(amount).ok_or(ErrorCode::Overflow)?;`
- **Source**: slowmist@1efbc2e9 "Integer overflow or underflow"; radar `unchecked_arithmetics`; bench solana-13 (release round 2026-12)

### SOL-32 Type truncation, rounding direction, division by zero, saturating masking errors · default P1
- **What to look for**: `u128 as u64`, `i64 as u64` silently truncate/change sign (overflow-checks does not cover `as`); share/interest math rounds in the user's favor (`try_round_u64` should be `try_floor_u64`, W3-18); `saturating_sub` turns an underflow that should error into 0 (an overpaid fee becomes 0); a zero divisor panics; float amounts (SOL-69).
- **Also check**: a shift amount or `pow` exponent taken from input or account data (bit lengths, decimals, exponents): `x >> n` with `n >= 64` or `10u128.pow(d)` with a large `d` panics or wraps, so bound it (zk-token-sdk OtterSec OS-ZKT-ADV-03, https://github.com/solana-labs/security-audits/blob/master/spl/OtterSecZkTokenSdkAudit-2023-11-04.pdf). Normalization loops that divide by 10 until a value fits an exponent range lose almost all precision on small values (sums of inverse confidences), so derived prices or TWAPs diverge; rescale once with a full-width multiply and divide (Pyth oracle OtterSec OS-PYO-ADV-00, https://raw.githubusercontent.com/pyth-network/audit-reports/HEAD/2022_07_08/pyth-oracle-ottersec.pdf).
- **How to confirm**: minimum/maximum/zero inputs; whether a deposit->withdraw round trip yields a net profit.
- **False positives**: the value range is already strictly limited by earlier checks.
- **Fix**: `u64::try_from(x).map_err(|_| ErrorCode::Overflow)?`; round by quantity in the protocol's favour (W3-18): shares minted on deposit ↓, assets paid on redemption ↓, shares burned for an exact-asset withdrawal ↑, debt ↑; use `checked_sub` and return an error.
- **Source**: slowmist@1efbc2e9 "Loss of precision", "Inaccurate calculation results", "Panic due to division by zero"; solana-foundation/anchor@d5b56d8d release-notes/2-0-0-rc-2.mdx (NaN); radar `unsafe_integer_downcast`, `loss_of_precision`

### SOL-68 Slot vs seconds: durations, rates and staleness in slots (slot time is no longer ~400 ms) · default P1 (P2 when display-only)
- **What to look for**: constants such as `SLOTS_PER_DAY = 216_000` or `SLOTS_PER_YEAR = 78_840_000`, or `slots * 400 / 1000`, used to turn slots into time; vesting, lockups, cooldowns, auction lengths or grace periods counted in slots but specified in seconds; interest or emissions accrued per slot from an annual rate; oracle staleness in slots compared with a publish time in seconds; one formula mixing `Clock::slot` and `Clock::unix_timestamp`; per-epoch rates assuming a two-day epoch. SIMD-0525 stepped mainnet slot time down from 400 ms through 350/300/250 to 200 ms in 2026-10, with epochs still 432,000 slots: slot-based windows now last half as long in wall-clock time, and per-slot accrual from an annual rate earns about twice as much.
- **False positives**: slots used only for ordering or same-slot guards (one action per slot, same-slot flash checks); display-only values.
- **How to confirm**: list every time constant and conversion; recompute each window and rate at 200 ms; check which unit each oracle staleness check uses.
- **Fix**: durations and rates in seconds from `Clock::get()?.unix_timestamp`; keep slots for ordering only; if slot math is unavoidable, make the conversion a bounded, timelocked config value rather than a constant.
- **Source**: solana-foundation/solana-improvement-documents@ae7b00f proposals/0525-reduce-slot-times.md; sanbir/solana-auditor-skills@e501915 solana-auditor/references/attack-vectors/attack-vectors-3.md V68; solanabr/auditor-skill@8ecccb4 known-vectors/138-slot-denominated-time-assumptions.md (ideas only)

### SOL-69 Floating point in value math · default P2
- **What to look for**: `f32`/`f64`, `as f64`, `powf`, `sqrt` or `ui_amount` in amounts, prices, shares, fees or interest. `f64` holds integers exactly only up to 2^53, so large `u64` base-unit amounts lose units; float-to-int `as` saturates silently (NaN becomes 0, negatives 0, infinity `u64::MAX`); rounding direction cannot be chosen per side (W3-18); equality tests on floats; NaN/infinity reaching math from instruction arguments (Anchor v2 accepts NaN there). SBF has no FPU, so float operations are software-emulated and cost many CU (SOL-45).
- **False positives**: logging or display only; a float heuristic whose result is bounded afterwards by integer checks.
- **How to confirm**: test with amounts above 2^53, values that round in the user's favour, and NaN/infinity arguments.
- **Fix**: integer fixed-point (`u128` scaled by 1e12/1e18, or Q64.64) with explicit floor/ceil; integer square root; reject float instruction arguments.
- **Source**: sanbir/solana-auditor-skills@e501915 solana-auditor/references/attack-vectors/attack-vectors-3.md V74; SOL-32
