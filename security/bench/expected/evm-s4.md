# Expected findings — evm-s4: Bunni v2 exploit 2025-09 (learn-evm-attacks smoke)

- Repo: https://github.com/Bunniapp/bunni-v2
- Commit: `ad8acfc30249da5a63450adf4a92c946c260e9de`
- Report: https://github.com/coinspect/learn-evm-attacks/blob/master/test/Business_Logic/Bunni/README.md (learn-evm-attacks case, MIT)
- SMOKE target: known exploit. Scoring: HIT only if the finding names this root cause at this location; severity not scored. Line numbers refer to this commit.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| E-01 | Critical | P0 | Idle-balance decrease on withdraw rounds the wrong way | src/lib/BunniHubLogic.sol:398 `withdraw`, idle balance update at :475-482 (:478) | `newBalance = balance - balance.mulDiv(shares, currentTotalSupply)` rounds the removed amount down, i.e. the remaining idle balance up; after swaps drain the active balance to dust, many tiny withdrawals compound this so idle balance stays inflated relative to active balance, which corrupts the liquidity estimate and lets a follow-up swap sandwich extract the pool reserves. |
