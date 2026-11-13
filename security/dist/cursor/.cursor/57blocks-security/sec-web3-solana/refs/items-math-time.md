# sec-web3-solana items: arithmetic and time

Part of [sec-web3-solana](../SKILL.md). Its "Read first" section, attacker model and platform guarantees apply to every item here.

### SOL-31 Release build without overflow checks / raw arithmetic · default P1 (P0 when it directly affects balances)
- **What to look for**: `cargo build-sbf` is a release build, where `overflow-checks` is **off** by default and `a + b` wraps silently; `[profile.release]` placed in the program crate's `Cargo.toml` (Cargo only reads profiles from the workspace root; those in members are ignored); AI removed this setting from the Anchor template.
- **How to confirm**: `grep -A5 'profile.release' Cargo.toml` (workspace root); boundary-test amounts with `u64::MAX`.
- **False positives**: overflow-checks is on and critical paths use `checked_*` returning explicit errors.
- **Fix**:
  ```toml
  # workspace root Cargo.toml
  [profile.release]
  overflow-checks = true
  ```
  `let bal = user.balance.checked_add(amount).ok_or(ErrorCode::Overflow)?;`
- **Source**: slowmist@1efbc2e9 "Integer overflow or underflow"; radar `unchecked_arithmetics`

### SOL-32 Type truncation, rounding direction, division by zero, saturating masking errors · default P1
- **What to look for**: `u128 as u64`, `i64 as u64` silently truncate/change sign (overflow-checks does not cover `as`); share/interest math rounds in the user's favor (`try_round_u64` should be `try_floor_u64`, W3-18); `saturating_sub` turns an underflow that should error into 0 (an overpaid fee becomes 0); a zero divisor panics; `f64` for amounts (Anchor v2 lets NaN into instruction arguments).
- **How to confirm**: minimum/maximum/zero inputs; whether a deposit->withdraw round trip yields a net profit.
- **False positives**: the value range is already strictly limited by earlier checks.
- **Fix**: `u64::try_from(x).map_err(|_| ErrorCode::Overflow)?`; round deposits down and withdrawals/debt up; use `checked_sub` and return an error; integer fixed-point instead of floating point.
- **Source**: slowmist@1efbc2e9 "Loss of precision", "Inaccurate calculation results", "Panic due to division by zero"; solana-foundation/anchor@d5b56d8d release-notes/2-0-0-rc-2.mdx (NaN); radar `unsafe_integer_downcast`, `loss_of_precision`
