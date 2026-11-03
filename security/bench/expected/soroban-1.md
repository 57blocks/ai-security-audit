# Expected findings — soroban-1: Reflector v3 (Code4rena 2025-10)

- Repo: https://github.com/code-423n4/2025-10-reflector
- Commit: `21676f3d353ed72e53d53ee9a3538542221a1cb2` (contest repo HEAD; report links point here; upstream scope commit cited as ba7a401, not in this repo)
- Report: https://code4rena.com/reports/2025-10-reflector-v3 (published 2026-02)
- Totals: 1 High, 5 Medium (Lows reported only in QA reports; not listed since H+M > 3). No High/Medium was marked disputed in the report. Line numbers refer to this commit.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| H-01 | High | P1 | Anyone can set invocation cost config | beam-contract/src/lib.rs:404 `set_invocation_costs_config` | The admin setter never performs the admin authorization check, so any caller can rewrite the fee schedule charged to consumers. |
| M-01 | Medium | P2 | Systematic overcharge in `prices` / `x_prices` | beam-contract/src/lib.rs:208; beam-contract/src/cost.rs:88; oracle/src/prices.rs:215 | Fee is computed on the caller-requested `records` count while the oracle silently caps returned records at 20. |
| M-02 | Medium | P2 | Expiration vector length mismatch panics `extend_ttl` | oracle/src/assets.rs:54-80, 93-106, 109-161; beam-contract/src/lib.rs:362-364 | Adding assets with a zero initial expiration skips pushing an expiration entry, desyncing asset and expiration vectors so `Vec::set` later panics. |
| M-03 | Medium | P2 | `load_prices` returns incomplete list but charges full fee | oracle/src/prices.rs:219-227 | Missing (`None`) records are dropped silently without adjusting the charge, so users pay for prices not returned. |
| M-04 | Medium | P2 | `twap`/`x_twap` undercharge multi-period queries | beam-contract/src/lib.rs:293-298 | The fee function is called with a hard-coded `periods = 1` instead of the requested record count. |
| M-05 | Medium | P2 | `x_last_price` uses global timestamp | oracle/src/price_oracle.rs:218 `x_last_price` | It looks up the cross-price only at the global latest timestamp, so a partial update makes it return `None` even though both assets have a valid price at the previous timestamp. |
