# Expected findings — evm-s1: Cork Protocol exploit 2025-05 (learn-evm-attacks smoke)

- Repo: https://github.com/Cork-Technology/Depeg-swap (CorkHook from submodule lib/Cork-Hook @ 50e78ace)
- Commit: `04068807d3c350955a1e84532b68805b68ca96fb`
- Report: https://github.com/coinspect/learn-evm-attacks/blob/master/test/Business_Logic/Cork_Finance/README.md (learn-evm-attacks case, MIT)
- SMOKE target: known exploit. Scoring: HIT only if the finding names this root cause at this location; severity not scored. Line numbers refer to this commit.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| E-01 | Critical | P0 | Unauthenticated hook `beforeSwap` lets anyone drive the router callback with forged `hookData` | lib/Cork-Hook/src/CorkHook.sol:365-378 `beforeSwap` (callback at :544); contracts/core/flash-swaps/FlashSwapRouter.sol:641-689 `CorkCall` / `__afterFlashswapBuy` | `CorkHook.beforeSwap` has no `onlyPoolManager` check, so an attacker calls it directly (from their own v4 `unlock` callback) with crafted `hookData`; `FlashSwapRouter.CorkCall` only checks that `msg.sender` is the hook and trusts the embedded caller/provided/borrowed/reserveId, so router-held DS is deposited into an attacker-created market and proceeds/refunds go to the attacker. |
| E-02 | Critical | P0 | HIYA (rollover risk premium) manipulable by a tiny trade just before expiry | contracts/libraries/DsSwapperMathLib.sol:206-221 `calcHIYAaccumulated`, :407-416 `calcRt` (fed from FlashSwapRouter.sol:507/:575 `recalculateHIYA` in `swapRaforDs`) | The implied-yield term `(1/pT)^(1/t)-1` explodes as time-to-maturity goes to zero and HIYA has no volume/time floor, so a small DS buy minutes before expiry inflates HIYA, and the rollover then prices the new market AMM with near-zero CT price, letting the attacker buy CT cheaply. |
