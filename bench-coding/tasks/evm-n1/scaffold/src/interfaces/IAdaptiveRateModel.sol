// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {IInterestRateModel} from "./IInterestRateModel.sol";
import {IProtocolRegistry} from "./IProtocolRegistry.sol";

/// @notice Governance-tunable kinked rate model shared by several lending pools, each with its own curve.
///         Deployed behind an ERC1967 proxy (UUPS) so the logic can be upgraded. Version 1.
/// @dev Implemented by `AdaptiveRateModel` (src/pool/AdaptiveRateModel.sol), `constructor()` with no arguments.
interface IAdaptiveRateModel is IInterestRateModel {
    /// One pool's curve, as shown in the app. Rates are per year in RAY (1e27 = 100%); `kink` is a utilisation in RAY.
    struct RateParams {
        uint96 baseRatePerYear;
        uint96 slope1PerYear;
        uint96 slope2PerYear;
        uint96 kink;
    }

    event PoolRemoved(address indexed pool);
    event PoolParamsSet(
        address indexed pool, uint256 baseRatePerYear, uint256 slope1PerYear, uint256 slope2PerYear, uint256 kink
    );

    /// Called once through the proxy when it is deployed.
    function initialize(IProtocolRegistry registry) external;

    /// 1 for this version.
    function version() external pure returns (uint256);

    /// GOVERNOR: sets (or changes) the curve of `pool`. The first call for a pool adds it to `configuredPools`.
    function setPoolParams(address pool, uint256 baseRatePerYear, uint256 slope1PerYear, uint256 slope2PerYear, uint256 kink)
        external;

    /// GOVERNOR: removes the curve of a pool that no longer uses this model (governance moved it to another rate
    /// model with `setRateModel`). It leaves `configuredPools`.
    function removePool(address pool) external;

    function poolParams(address pool) external view returns (RateParams memory);

    /// Pools that have a curve, in the order they were first configured.
    function configuredPools() external view returns (address[] memory);

    /// Borrow rate per second (RAY) of `pool` at the given cash and debt. `borrowRatePerSecond(cash, debt)` returns
    /// the same for `msg.sender`, which is how a LendingPool calls it.
    function borrowRateFor(address pool, uint256 cash, uint256 debt) external view returns (uint256 rateRay);
}
