# Expected findings — aptos-1: Pontem Liquidswap (OtterSec 2022-07 + Halborn 2022-08)

- Repo: https://github.com/pontem-network/liquidswap
- Commit: `9cd6904710b529fe0a4a030e5d4d76e717c6bb34` (OtterSec audited commit; fixes in 5349aa7 / 637ad72)
- Reports:
  - OtterSec: https://github.com/pontem-network/liquidswap-docs/blob/master/.gitbook/assets/pontem-liquidswap-ottersec-audit.pdf (1 Critical, 1 High, 0 Medium, 0 Low + suggestions)
  - Halborn: https://github.com/pontem-network/liquidswap-docs/blob/master/.gitbook/assets/pontem-liquidswap-halborn-audit.pdf (commit 46bb75a7; 1 High, 2 Low, 3 Info)
- Totals used: 1 Critical, 2 High. Line numbers located by me at the audited commit.
- Excluded: Halborn HAL-02/HAL-03 (Low, admin centralisation / no ownership transfer, risk-accepted) and HAL-04..06 (Informational); OtterSec general suggestions. Zellic (Sep 2022, commit 23e5c828) and MoveBit formal verification found no H/M and are not used. Halborn findings on U256/UQ64x64/liquidswap-lp are out of scope.
- Caveat: HAL-01 is a design-level issue (pool fragmentation), arguably Medium; a tool reporting it at P2 should still count as a match.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| OS-PLS-ADV-00 | Critical | P0 | Broken stable-curve math | sources/libs/stable_curve.move:18 `lp_value` (also `d`/`f` helpers); sources/swap/liquidity_pool.move:352 `compute_and_verify_lp_value` | Extra 1e8 divisions in the stable-curve formula plus an extra ×1e8 scaling of the pre-swap value make the invariant check wrong, so swaps on stable pools can extract more than allowed. |
| OS-PLS-ADV-01 | High | P1 | Non-strict swap invariant | sources/swap/liquidity_pool.move:352 `compute_and_verify_lp_value` (comparison ~:370/:379) | The post-swap LP value is only required to be >= the pre-swap value (not strictly greater), letting swappers exploit curve rounding imprecision to drain value. |
| HAL-01 | High | P1 | Duplicate pools for the same pair can be created | sources/swap/liquidity_pool.move:90 `register<X, Y, LP>` (existence check :101) | Pool uniqueness is only checked per (X, Y, LP) under the creator's own account, and the LP coin type is arbitrary/creator-chosen, so many pools can exist for one coin pair, fragmenting liquidity. |
