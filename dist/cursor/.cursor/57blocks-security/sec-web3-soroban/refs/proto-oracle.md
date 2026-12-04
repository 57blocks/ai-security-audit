# sec-web3-soroban protocol page: oracle

There is no separate sec-web3-common protocol page for oracles; the chain-agnostic principles are W3-11..16 in [sec-web3-common items-oracle-math](../../sec-web3-common/refs/items-oracle-math.md). This page covers SEP-40 consumers and price providers on Soroban. Back to [SKILL.md](../SKILL.md).

## Typical architecture on Soroban
- **SEP-40 interface** (https://github.com/stellar/stellar-protocol/blob/master/ecosystem/sep-0040.md): `base()`, `assets()`, `decimals()`, `resolution()`, `price(asset, timestamp)`, `prices(asset, records)` and `lastprice(asset)`, returning `Option<PriceData { price: i128, timestamp: u64 }>`. Assets are `Asset::Stellar(Address)` or `Asset::Other(Symbol)`.
- **Reflector** (pull model): operators aggregate CEX, DEX or SDEX prices off-chain and publish per resolution period (often 5 minutes); `decimals()` is set per deployment (14 on common feeds). Reflector v3 adds cross prices (`x_last_price`, `x_twap`), TWAP and a paid "Beam" variant that charges the consumer per call.
- **Signed-update providers** (Pyth Pro, RedStone, Band): a relayer submits signed data, the contract checks signer sets and thresholds, then stores the price; some consumers verify signed packages inline.
- **Consumers**: lending pools, CDPs, perps and vaults call the oracle per asset; some keep their own cache refreshed by a separate call, an admin fallback price, or a median over several sources.

## Invariants to write down
1. Every price used for value has `ledger().timestamp() - price.timestamp <= max_age`, with `max_age` tied to `resolution()`, and `price.timestamp <= ledger().timestamp()`.
2. Price is > 0, scaled by the oracle's own `decimals()` and the asset's token decimals exactly once.
3. `None`, missing records and a stopped feed fail closed for risk-increasing actions and leave repay and withdraw usable.
4. For providers: stored timestamps only move forward, by bounded steps; a signer set retired from updates is retired from every branch.
5. The fee a consumer pays equals the records actually returned.

## Checks
- **Staleness on the consumer side**: since Reflector commit 8fca97d (2026-09) `lastprice` returns the last record even when it is old instead of `None`, so consumers must compare `PriceData.timestamp` with `resolution()` themselves. Also reject future-dated timestamps. (SOR-45; W3-12)
- **`None` and short histories**: handle `None` per record; `prices()` order is not guaranteed by SEP-40 (Reflector returns newest first, others may not); a TWAP that needs exactly N records fails when one is missing. (SOR-45, SOR-31)
- **Decimals**: read `decimals()` from the oracle instead of assuming 7; do not convert twice through a 1e9 fixed-point type; a permissionless pool with a custom oracle whose `decimals()` is 0 or huge must not divide by zero or overflow. (SOR-41, SOR-74; W3-14, W3-20)
- **Cache and fallback**: a consumer-side cache refreshed only by a separate public call goes stale when nobody calls it; an admin fallback price needs a timestamp and the same age check. (SOR-45, SOR-23)
- **Thin collateral**: a VWAP or aggregated feed over a thin SDEX market passes manipulation through; require supply caps, a deviation check against a second source or a max per-update move, and a pause path per asset. (SOR-82; W3-13, W3-16)
- **Circuit breaker and fallback source**: one immutable oracle with no fallback freezes or misprices the protocol when the feed stops. (W3-16)
- **Partial updates and cross prices**: cross prices computed at the global last timestamp return `None` or mix ages when providers update assets separately; TWAP timestamp selection must use each asset's own records. (SOR-45)
- **Provider: timestamps**: a relayer-supplied timestamp with no upper bound blocks later updates; `force_relay`-style overwrite paths must be limited and validated; rate 0 rejected on every path. (SOR-45; W3-03)
- **Provider: signatures**: canonical signer encoding (no lowercasing raw bytes, no NUL-truncated feed ids as keys), low-S and `v` range, chain and contract domain in the signed package, one `secp256k1_recover` per signer within the instruction budget. (SOR-60, SOR-09, SOR-25, SOR-75)
- **Provider: governance**: retired guardian or signer sets still accepted on the upgrade branch during a grace window. (SOR-12; W3-02)
- **Paid oracles**: fee charged for requested records rather than returned ones; a paid call that returns `None` should not charge, and the consumer must handle `None`. (W3-62; SOR-45)
- **Provider storage**: parallel per-asset vectors pushed conditionally drift apart and break TTL extension; temporary price entries extended to `max_ttl()` error because temporary TTL is not clamped. (SOR-22, SOR-69)

## Known findings
- Reflector v3 C4 (bench soroban-1): H-01 (unauthenticated fee config setter), M-01, M-03, M-04 (fees vs records returned), M-02 (parallel vectors and TTL), M-05 (cross price under partial updates): https://code4rena.com/reports/2025-10-reflector-v3 ; Reflector commits 8fca97d (stale prices now returned), bae9e73 (Beam returns `None` for more than 20 records without charging).
- YieldBlox pool on Blend v2, 2026-02: thin SDEX market pumped, VWAP feed passed it through, no median or deviation guard. https://rekt.news/yieldblox-rekt
- Peridot Halborn HAL-8 (cache refreshed only by separate call), HAL-21 (fallback price without timestamp), bench soroban-3: https://halborn.com/audits/peridot-protocol/smart-contract-assessment-e9c4bc
- Slender Certora H-3 (assumed `prices()` order), M-5..M-7 (no staleness, fallback or breaker): https://www.certora.com/reports/slender
- Band Standard Reference Runtime Verification A1 (unbounded `resolve_time`), A3, A4, A5: https://github.com/runtimeverification/publications
- Pyth Pro Stellar Zellic 3.1 (retired guardian set on upgrade branch), 3.3 (signature verification exceeds budget), 3.4: https://github.com/Zellic/publications
- RedStone Veridise V-RED-VUL-001, 002: https://veridise.com/wp-content/uploads/2025/10/VAR-Redstone-251006-Oracles-SDK-V2.pdf
- Blend v2 C4 M-10 (custom oracle `decimals()` unchecked), QA-07 (immutable oracle, no fallback), bench soroban-2: https://code4rena.com/reports/2025-02-blend-v2-audit-certora-formal-verification
