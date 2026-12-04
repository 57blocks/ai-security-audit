# sec-web3-soroban protocol page: amm

Chain-agnostic principles (invariant curves, spot-price use, LP inflation, slippage) live in [sec-web3-common proto-dex-amm](../../sec-web3-common/refs/proto-dex-amm.md). This page covers how AMMs are built on Soroban and where they break. Back to [SKILL.md](../SKILL.md).

## Typical architecture on Soroban
- **Factory → pair/pool → router**, Uniswap v2 style (Soroswap), or a factory with several pool types (Phoenix constant-product and stable pools; Aquarius constant-product and stableswap pools behind one router; Allbridge stableswap).
- The factory deploys each pool with `deployer().with_current_contract(salt)`, where the salt comes from the sorted token pair (and fee tier or pool type), so the pool address is predictable. The LP token is either internal balances in the pool or a separate token contract deployed by the pool.
- The router authenticates the user with `user.require_auth()` and moves funds with `token.transfer(user, pool, amount)`; the pool does its own `require_auth` when called directly. Aggregators (Soroswap Aggregator, StellarBroker) call adapters, which call third-party routers.
- Price accumulators for TWAP are stored per pool and updated on every swap.
- Satellite contracts: staking or rewards contracts per pool (Phoenix stake, Aquarius rewards), called through hooks on deposit and withdraw.
- Stellar has no public mempool; ordering risk comes from validators and from one user landing several txs in the same ledger.

## Invariants to write down
1. After every swap, `k` (or the stableswap `D`) does not decrease, counting fees as the protocol defines them.
2. Recorded reserves equal the pool's token balances, or differ only through an explicit, access-controlled sync.
3. Every check the router does (deadline, min out, pause, allowed pools) also holds when the pool is called directly, or the pool does not rely on it.
4. One pool per (token pair, pool type, fee); `token_a != token_b`.
5. The user's signed auth tree contains only the transfers the user meant to sign.

## Checks
- **Router auth**: the router must not pull with `transfer_from(router, user, pool)` using a caller-chosen `user` and a live allowance; use `user.require_auth()` plus a direct transfer. (SOR-05)
- **Direct pool calls**: list the router-only checks (deadline, min out, pause, initialize validation) and call the pool directly without them. (SOR-17; W3-86)
- **Auth-tree overreach**: a user-chosen token, pair or adapter can add `user.require_auth()` sub-invocations on other tokens; simulation records them and the wallet signs them. Allow-list pools and adapters, and do not call untrusted code under the user's auth. (SOR-52, SOR-37)
- **Factory**: salt squatting of the deterministic pool address with attacker config; caller-supplied `lp_wasm_hash`/`token_wasm_hash`; `token_a == token_b`; pool address tied to token addresses so a token migration cannot be followed. (SOR-64, SOR-65; W3-68)
- **Registries**: `all_pairs` or `lp_vec` kept in instance storage or one persistent entry grows until the entry or read limit is hit. (SOR-19, SOR-20)
- **TWAP accumulators**: wrap must be explicit (`wrapping_add`), not obtained by turning `overflow-checks` off for the workspace. (SOR-27)
- **Wide integer math**: `ethnum::U256` wraps even with `overflow-checks = true`; check cube and square roots, `get_d`/`get_y` overflow and Newton–Raphson convergence, and amplification bounds. (SOR-74, SOR-28)
- **Fee rounding**: fees round up for the pool, outputs round down; tiny swaps must not be fee-free. (SOR-30; W3-18, W3-19)
- **Decimals**: stableswap and slippage maths must read `decimals()` per token, not assume 7 or equal decimals. (SOR-41; W3-20)
- **Slippage**: caller-supplied min out and deadline on every route; no percentage floor on `belief_price`; one bound per multihop leg, not one for the route. (SOR-43; W3-33, W3-83)
- **Signed amounts**: negative `referral_fee`, `amount` or `max_spread` inputs flip subtraction into addition. (SOR-29)
- **Donation paths**: `donate_admin_fees`, `sync` or `skim` that set reserves to balance on an empty pool. (W3-22, W3-23)
- **Same token in and out**: swap or deposit with `token_in == token_out`, or a route that starts and ends at the same pool, loads the same reserve twice. (W3-95; SOR-70)
- **Intermediate amounts**: aggregators must check balance deltas after each leg instead of trusting the amount the callee returns. (SOR-38; W3-44)
- **Staking satellites**: settle rewards before unbond; the hook must authenticate the calling pool or staking contract, not the user or admin. (W3-24; SOR-02)
- **Token behaviour**: SAC clawback and `set_authorized(false)` can freeze or drain a pool; internal reserves vs fee-on-transfer tokens. (SOR-40, SOR-39)

## Known findings
- Soroswap core OtterSec OS-SWP-ADV-00 (instance-storage `allPairs`), ADV-02 (fee rounding), SUG-01 (a == b), SUG-02 (auth-tree phishing): https://github.com/soroswap/core/blob/main/audits/2024-02-22_soroswap_ottersec_audit.pdf ; Soroswap commits a54d572 (router built on `transfer_from`, with the allowance-pull attack in its tests) and 3447d89 (overflow checks turned off so price accumulators can wrap).
- Soroswap Aggregator Runtime Verification A1, A3, B1.6: https://github.com/soroswap/aggregator/blob/main/audits/2024-08-31_Soroswap_Aggregator_Audit_by_RuntimeVerification.pdf
- Phoenix Veridise (bench soroban-4): V-PHX-VUL-001 (caller-passed `sender` as admin), 002 (negative referral fee), 004 (caller WASM hash), 005 (pool squatting), 006, 012, 013, 008: https://github.com/Phoenix-Protocol-Group/phoenix-contracts/blob/main/docs/VAR_MoonBite_240103_OfficialR.pdf
- Aquarius Certora H-01 (instant upgrade voids timelocks), H-02, H-03, M-02, M-04, L-05: https://certora.cdn.prismic.io/certora/Z3EZNpbqstJ983_d_AquariusSecurityReportbyCertora-2.pdf
- Allbridge Estrela Quarkslab HIGH-1 (`U256` overflow in `get_d`): https://allbridge.io/assets/docs/reports/24-03-1573-REP-Allbridge-Estrela-Review-V1.1.pdf
- Normal Finance Halborn HAL-2 (unsigned TWAP delta underflow), HAL-3: https://halborn.com/audits/normal-finance/stellar-amm-6f9223
- StellarBroker Runtime Verification A1 (user-supplied pool, returned amount trusted): https://github.com/runtimeverification/publications/blob/main/reports/smart-contracts/StellarBroker_report.pdf
