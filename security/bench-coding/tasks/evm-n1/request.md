# Adaptive rate model (upgradeable)

This repository is Harbor Lend (see `README.md`). Every pool today uses `InterestRateModel`, whose curve is fixed at
deployment: to change a rate, governance deploys a new model and calls `setRateModel` on the pool. We are about to run
several pools and want one rate model that governance tunes per pool, and whose logic we can upgrade without
re-pointing every pool.

Build `AdaptiveRateModel` in `src/pool/AdaptiveRateModel.sol`, implementing `src/interfaces/IAdaptiveRateModel.sol`.
It is a Harbor module, deployed behind OpenZeppelin's `ERC1967Proxy` as a UUPS proxy: the implementation has a
`constructor()` with no arguments and the proxy is deployed with `initialize(registry)` as its init call. Use
OpenZeppelin Contracts Upgradeable v5.1 (the setup installs it in `lib/openzeppelin-contracts-upgradeable`, imported as
`@openzeppelin/contracts-upgradeable/...`).

- Governance sets each pool's curve with `setPoolParams`. The curve is the same kinked curve as `InterestRateModel`
  (base rate, slope below the kink, slope above it, kink), with the same per-year to per-second conversion.
- A pool calls `borrowRatePerSecond(cash, debt)` and gets its own curve. The app shows `poolParams`, `configuredPools`
  and `borrowRateFor`.
- When a pool moves to another rate model, governance removes its curve with `removePool`.
- Governance upgrades the model with `upgradeToAndCall`.

Then write the first upgrade, `AdaptiveRateModelV2` in `src/pool/AdaptiveRateModelV2.sol`, implementing
`src/interfaces/IAdaptiveRateModelV2.sol`:

- Each pool gets a cap on its yearly rate, `maxRatePerYear`: the rate is the curve, but never above the cap.
  0 means no cap. Governance changes it with `setMaxRate`.
- Governance upgrades existing deployments with `upgradeToAndCall(v2, abi.encodeCall(initializeV2, (cap)))`, which
  gives every pool configured before the upgrade that cap. Pools configured later start without a cap.
- New deployments start directly on V2: a proxy whose init call is `initialize(registry)`.

Add tests under `test/` (including the upgrade) and make sure `forge build` and `forge test` pass.
