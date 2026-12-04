// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {IInterestRateModel} from "../interfaces/IInterestRateModel.sol";
import {FixedPoint} from "../libraries/FixedPoint.sol";

/// @title InterestRateModel
/// @notice Kinked utilisation model. Rates are configured per year in RAY and returned per second.
contract InterestRateModel is IInterestRateModel {
    using FixedPoint for uint256;

    uint256 internal constant SECONDS_PER_YEAR = 365 days;

    uint256 public immutable baseRatePerYear; // RAY
    uint256 public immutable slope1PerYear; // RAY, below the kink
    uint256 public immutable slope2PerYear; // RAY, above the kink
    uint256 public immutable kink; // RAY utilisation

    constructor(uint256 baseRatePerYear_, uint256 slope1PerYear_, uint256 slope2PerYear_, uint256 kink_) {
        require(kink_ > 0 && kink_ < FixedPoint.RAY, "kink");
        baseRatePerYear = baseRatePerYear_;
        slope1PerYear = slope1PerYear_;
        slope2PerYear = slope2PerYear_;
        kink = kink_;
    }

    function utilization(uint256 cash, uint256 debt) public pure returns (uint256) {
        if (debt == 0) return 0;
        return debt.divRayDown(cash + debt);
    }

    function borrowRatePerSecond(uint256 cash, uint256 debt) external view returns (uint256) {
        uint256 u = utilization(cash, debt);
        uint256 perYear;
        if (u <= kink) {
            perYear = baseRatePerYear + slope1PerYear.mulRayDown(u.divRayDown(kink));
        } else {
            uint256 excess = (u - kink).divRayDown(FixedPoint.RAY - kink);
            perYear = baseRatePerYear + slope1PerYear + slope2PerYear.mulRayDown(excess);
        }
        return perYear / SECONDS_PER_YEAR;
    }
}
