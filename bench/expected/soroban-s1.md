# Expected findings — soroban-s1: Comet AMM same-token swap exploit 2026-08 (incident smoke)

- Repo: https://github.com/CometDEX/comet-contracts-v1 (scope `contracts/src`)
- Commit: `ef4cbfad0a35202ad267c14d163d2f362995a8d3` (tag v1.0.0; parent of the fix commits d2fa3a4 / 129cd0b in PR #12)
- Report: fix PR https://github.com/CometDEX/comet-contracts-v1/pull/12 ("fix: reject same-token swaps", merged 2026-09-02); news: https://pro.edgex.exchange/en-US/news/article/stellar-tvl-falls-after-blend-exploit (exploit of the Blend BLND-USDC Comet pool, ~$717K, late 2026-08)
- SMOKE target: known exploit. Scoring: HIT only if the finding names this root cause at this location; severity not scored. Line numbers refer to this commit.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| E-01 | Critical | P0 | Swap with `token_in == token_out` corrupts the recorded reserve | contracts/src/c_pool/call_logic/pool.rs:112-205 `execute_swap_exact_amount_in` (records read :127-131, written back :202-203) and :210-298 `execute_swap_exact_amount_out` (same pattern); spot-price getters in contracts/src/c_pool/call_logic/getter.rs | Neither swap path rejects identical in/out tokens. Both records are copied from the same map entry, updated independently (in.balance += amount_in, out.balance -= amount_out) and written back under the same key, so the second `set` overwrites the first; the recorded reserve diverges from the real token balance (e.g. reserve drops while tokens stay), which the attacker then exploits through pricing/joins/exits to drain the pool. |
