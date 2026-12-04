# Expected findings — evm-s6: LyraDepositWrapper exploit 2025-09 (learn-evm-attacks smoke)

- Repo: https://github.com/derivexyz/v2-aa
- Commit: `290518e50229b32e6ff115017cafdbd01cb43457`
- Report: https://github.com/coinspect/learn-evm-attacks/blob/master/test/Bad_Data_Validation/LyraDepositWrapper/README.md (learn-evm-attacks case, MIT)
- SMOKE target: known exploit. Scoring: HIT only if the finding names this root cause at this location; severity not scored. Line numbers refer to this commit.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| E-01 | Critical | P0 | Caller-supplied `socketVault` receives an unlimited approval of any token held by the wrapper | src/helpers/LyraDepositWrapper.sol:44-57 `depositToLyra` (approve at :53; same pattern in `depositETHToLyra` :33) | `socketVault` is not validated against trusted vaults and `amount` may be 0, so anyone can call `depositToLyra(token, attacker, …, 0, …)` to have the wrapper `approve(attacker, max)` and then `transferFrom` every token balance stuck in the wrapper. |
