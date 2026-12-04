# Expected findings — soroban-5: OpenZeppelin Stellar Contracts v0.6.0 (diff audit, narrowed)

- Repo: https://github.com/OpenZeppelin/stellar-contracts
- Commit: `0a89f5410d468cd52051f9b161a65d7edc1e0b60` (audit HEAD; BASE `a5fada3912bc4744eea81db97ad3a0f8adda6099`; fixes merged at `b75a2e5`)
- Report: OpenZeppelin, "Stellar Contracts RC v.0.6.0 Audit" (audits/Stellar Contracts Library v0.6.0 Audit.pdf in the repo's main branch), dated 2026-01-07, review 2025-12-04..2025-12-24
- Totals: 0 Critical, 1 High, 3 Medium, 3 Low, 3 Notes. Key = all C/H/M (1 High, 3 Medium); all four lie in the narrowed scope, nothing excluded. Lows/Notes not keyed (score as bonus if reported).
- Disputes: M-03 was acknowledged, not fixed ("will resolve" once soroban-sdk exposes checked I256 ops); kept. Line numbers refer to this commit.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| H-01 | High | P1 | Off-by-one rounding when both operands are negative | packages/contract-utils/src/math/i128_fixed_point.rs:9-30 `div_floor`/`div_ceil`; packages/contract-utils/src/math/i256_fixed_point.rs:27-105 `mul_div_floor`/`mul_div_ceil`/`checked_mul_div_floor`/`checked_mul_div_ceil` | The rounding adjustment is chosen from the sign of the intermediate product `r` alone (and `z<0` only when `r>0`); when `r` and `z` are both negative the true quotient is positive, yet floor subtracts one and ceil skips the bump, giving off-by-one results. |
| M-01 | Medium | P2 | Fee collection decoupled from the user's authorization | packages/fee-abstraction/src/storage.rs:66-90 `auth_user_and_invoke`, :118 `collect_fee` | `auth_user_and_invoke` authenticates (fee token, max fee, expiry, target call) and consumes the nonce but does not take the fee; `collect_fee` neither requires auth nor checks its arguments against the authorized ones, so a relayer can charge a different token / larger amount from any pre-approved allowance, repeatedly. |
| M-02 | Medium | P2 | `Wad::checked_div` overflows on legitimate ratios | packages/contract-utils/src/math/wad.rs:339-344 `checked_div` | Numerator is multiplied by `WAD_SCALE` in i128 with no I256 (phantom-overflow) fallback, so large but representable quotients return `None` (DoS for large positions), unlike `checked_mul`. |
| M-03 | Medium | P2 | Checked fixed-point helpers panic on intermediate I256 overflow | packages/contract-utils/src/math/i256_fixed_point.rs:69, :89 `checked_mul_div_floor`/`checked_mul_div_ceil` | `r = x.mul(y)` uses the panicking host I256 multiply before any check, so the "checked" API traps instead of returning `None` when the intermediate product exceeds 256 bits. |
