# Expected findings — evm-s2: SIR.trading exploit 2025-03 (learn-evm-attacks smoke)

- Repo: https://github.com/SIR-trading/Core
- Commit: `bb9d0e0839881d77be6c9ca7eee03b65d9ae11d1`
- Report: https://github.com/coinspect/learn-evm-attacks/blob/master/test/Business_Logic/SIRTrading/README.md (learn-evm-attacks case, MIT)
- SMOKE target: known exploit. Scoring: HIT only if the finding names this root cause at this location; severity not scored. Line numbers refer to this commit.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| E-01 | Critical | P0 | Callback authorization reads a transient slot that is later overwritten with an attacker-influenced amount | src/Vault.sol:256-301 `uniswapV3SwapCallback` (check `tload(1)` at :258-262, `tstore(1, amount)` at :299-301); `mint` :216-219, :244-246 | The callback authenticates the Uniswap pool by comparing `msg.sender` to transient slot 1, but then reuses slot 1 to return the minted amount; the attacker chooses a deposit so the minted amount equals a CREATE2-farmed address, then calls `uniswapV3SwapCallback` directly from that address in the same tx and has the vault pay out its debt-token balances. |
