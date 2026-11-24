// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {IInterestRateModel} from "./IInterestRateModel.sol";
import {IProtocolRegistry} from "./IProtocolRegistry.sol";

/// @notice Version 2 of the adaptive rate model: the same per-pool curves, plus a per-pool cap on the yearly rate.
/// @dev Implemented by `AdaptiveRateModelV2` (src/pool/AdaptiveRateModelV2.sol), `constructor()` with no arguments.
///      Existing deployments are upgraded to it; new deployments start on it directly.
interface IAdaptiveRateModelV2 is IInterestRateModel {
    /// One pool's curve, as shown in the app. Rates are per year in RAY (1e27 = 100%); `kink` is a utilisation in RAY.
    /// `maxRatePerYear` caps the curve; 0 means no cap.
    struct RateParams {
        uint96 baseRatePerYear;
        uint96 slope1PerYear;
        uint96 slope2PerYear;
        uint96 maxRatePerYear;
        uint96 kink;
    }

    event PoolRemoved(address indexed pool);
    event PoolParamsSet(
        address indexed pool, uint256 baseRatePerYear, uint256 slope1PerYear, uint256 slope2PerYear, uint256 kink
    );
    event MaxRateSet(address indexed pool, uint256 maxRatePerYear);

    /// Called once through the proxy when a new deployment starts directly on version 2.
    function initialize(IProtocolRegistry registry) external;

    /// Called through `upgradeToAndCall` when an existing version-1 deployment is upgraded: every pool configured
    /// before the upgrade gets `maxRatePerYear` as its cap.
    function initializeV2(uint256 maxRatePerYear) external;

    /// 2 for this version.
    function version() external pure returns (uint256);

    /// GOVERNOR. Same as version 1; a pool configured for the first time has no cap.
    function setPoolParams(address pool, uint256 baseRatePerYear, uint256 slope1PerYear, uint256 slope2PerYear, uint256 kink)
        external;

    /// GOVERNOR: sets the cap of a configured pool (0 removes it).
    function setMaxRate(address pool, uint256 maxRatePerYear) external;

    /// GOVERNOR: removes the curve of a pool that no longer uses this model (governance moved it to another rate
    /// model with `setRateModel`). It leaves `configuredPools`.
    function removePool(address pool) external;

    function poolParams(address pool) external view returns (RateParams memory);

    function configuredPools() external view returns (address[] memory);

    function borrowRateFor(address pool, uint256 cash, uint256 debt) external view returns (uint256 rateRay);
}
