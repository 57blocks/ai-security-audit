# Expected findings — evm-s3: 1inch Fusion v1 Settlement exploit 2025-03 (learn-evm-attacks smoke)

- Repo: https://github.com/1inch/fusion-protocol
- Commit: `93255ab33299fb93f50d603301bfdaac18de535f`
- Report: https://github.com/coinspect/learn-evm-attacks/blob/master/test/Bad_Data_Validation/1inch/README.md (learn-evm-attacks case, MIT)
- SMOKE target: known exploit. Scoring: HIT only if the finding names this root cause at this location; severity not scored. Line numbers refer to this commit.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| E-01 | Critical | P0 | Unvalidated interaction length in `_settleOrder` assembly lets attacker relocate the appended suffix | contracts/Settlement.sol:98-150 `_settleOrder` (length read at :116-118, suffix offset at :136-144) | `interactionLength` is read from attacker-controlled calldata and only checked `>= 20`; a huge value (e.g. -512) makes `ptr + interactionOffset + interactionLength` wrap so the real suffix (resolver, fee) is written into padding while `DynamicSuffix` reads an attacker-placed fake suffix at the end, naming a victim resolver whose `resolveOrders` is then invoked to pay out. |
