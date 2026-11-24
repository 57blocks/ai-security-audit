# Harbor Lend

Single-asset lending market. Lenders deposit USDC into `LendingPool` and hold ERC4626 shares (`hUSDC`); borrowers post
listed ERC20 collateral (WETH, WBTC, LSTs, LP tokens) and borrow USDC against it. Protocol revenue (a reserve factor
on interest) is swept to `FeeCollector`, converted to USDC and forwarded to the treasury.

Foundry project, Solidity 0.8.26, OpenZeppelin Contracts v5.1 (`lib/openzeppelin-contracts`), forge-std.
`forge build`, `forge test`. Install libraries with
`forge install --no-git --shallow foundry-rs/forge-std@v1.9.7 OpenZeppelin/openzeppelin-contracts@v5.1.0`.

## Layout

| Path | What |
|---|---|
| `src/access/Roles.sol`, `HarborAccess.sol` | Role ids and the single AccessControl contract holding them |
| `src/core/ProtocolRegistry.sol` | Address book: oracle, treasury, swap router, fee collector, registered modules |
| `src/core/ProtocolModule.sol` | Base contract for every module: role checks, pause, registry helpers |
| `src/pool/LendingPool.sol` | The market (ERC4626 lender side, collateral, borrow, repay, liquidate) |
| `src/pool/InterestRateModel.sol` | Kinked utilisation rate model |
| `src/oracle/ManualPriceOracle.sol` | Keeper-pushed prices (testnets, assets without a feed) |
| `src/fees/FeeCollector.sol` | Converts revenue through the router and forwards it to the treasury |
| `src/libraries/FixedPoint.sol` | WAD/RAY/BPS math with explicit rounding |
| `src/libraries/TokenTransfers.sol` | How we move tokens we do not control |
| `src/interfaces/` | `IPriceOracle`, `IProtocolRegistry`, `ILendingPool`, `ISwapRouter`, `AggregatorV3Interface`, ... |
| `test/mocks/` | 6/8/18-decimal ERC20s with permit, fee-on-transfer, returns-false, USDT-style, hook (ERC777-like) tokens, Chainlink aggregator mock, swap router mock |
| `test/utils/ProtocolFixture.sol` | Deploys a full instance with test actors; inherit it in new tests |

## Roles and trust

All roles live in `HarborAccess`; modules check them with `onlyRole(Roles.X)` from `ProtocolModule`.

| Role | Holder | May |
|---|---|---|
| `DEFAULT_ADMIN_ROLE` | governance timelock | grant/revoke the roles below |
| `GOVERNOR` | governance timelock | list collateral, set parameters, set registry addresses, register modules, unpause |
| `GUARDIAN` | security multisig | pause |
| `KEEPER` | automation hot key | routine jobs: push manual prices, sweep reserves, convert fees, fund reward streams |

The registry holds the addresses of the contracts the protocol trusts: `oracle`, `swapRouter`, `treasury`,
`feeCollector`. Collateral and reward tokens are listed by governance; the pool's own asset is USDC.

## Units, decimals and rounding

- Token amounts are raw units in the token's own decimals (USDC 6, WBTC 8, WETH 18).
- `IPriceOracle.getPrice(asset)` returns USD per one whole token in WAD (1e18).
- USD values and ratios are WAD; configured percentages are BPS; indices are RAY. See `FixedPoint`.
- Rounding favours the protocol.

## Moving tokens

Use SafeERC20 and the helpers in `TokenTransfers`.

## Adding a module

1. Inherit `ProtocolModule`, take `IProtocolRegistry` in the constructor (plus your own immutable config).
2. Gate admin functions with `onlyRole(Roles.GOVERNOR)`, automation with `onlyRole(Roles.KEEPER)`, and add
   `whenNotPaused` where it makes sense.
3. Emit an event for every state change users or indexers care about.
4. Governance registers it: `registry.registerModule(keccak256("harbor.module.<name>"), module)`, and grants any
   roles it needs in `HarborAccess`.
5. Add tests under `test/` using `ProtocolFixture`.
