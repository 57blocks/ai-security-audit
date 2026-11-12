# Audit brief: K2 lending protocol

Client-supplied context for the audit (Code4rena 2026-04 K2 contest README, written by the sponsor before the contest; contains no findings). Contest logistics, links and award rules are left out.

K2 is a borrowing and lending protocol on Stellar Soroban that adapts Aave V3 (supply for aTokens, variable-rate borrowing, liquidation, flash loans). `kinetic-router` is the single entry point; the price oracle resolves prices as Manual Override -> Custom Oracle -> Reflector -> Fallback Oracle, with a TTL price cache and a 20% circuit breaker.

## Publicly known issues (not valid findings)

- **Self-liquidation**: users can liquidate their own positions (Aave V3 precedent).
- **Flash liquidation memory budget**: the two-step flash liquidation (`prepare_liquidation` + `execute_liquidation`) with a swap handler exceeds Soroban's 42 MB memory limit at 2+ reserves; regular `liquidation_call` works up to ~6-7 reserves per user bitmap. Known Soroban VM constraint.
- **DEX integration**: depth and liquidity of DEX pools that may affect liquidation is a risk-parameter question and out of scope.

## Trusted roles

- **Pool Admin**: initializes and configures reserves, risk parameters, caps, flash-loan premium (max 100 bps), treasury/incentives/DEX addresses, whitelists/blacklists; unpauses; proposes new admins (two-step); upgrades WASM; flushes the oracle config cache.
- **Emergency Admin**: `pause()` only; cannot unpause or change configuration.
- **Oracle Admin**: adds/removes oracle assets, sets manual price overrides (with expiry), custom/fallback/batch oracles per asset, price cache TTL, configures/resets the circuit breaker, pauses/unpauses the oracle.
- **Pool Configurator Admin**: deploys and initializes reserves (aToken + debtToken), collateral parameters, interest-rate strategy, drops reserves.
- **Emission Manager (Incentives)**: per-asset reward emissions, emission rate, distribution end, funding, pause.
- **Treasury Admin**: withdraws protocol fees, syncs balances.
- **Interest Rate Strategy Admin**: base rate and slopes.
- **Upgrade Admin (per contract)**: `upgrade(new_wasm_hash)`; two-step admin transfer.

The deployer key initially holds every role; the migration target is a 2-of-5 multisig for the pool admin with a separate emergency-admin key.
