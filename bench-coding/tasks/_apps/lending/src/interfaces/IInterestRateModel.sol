// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

interface IInterestRateModel {
    /// Borrow rate per second, RAY (1e27) scaled, for the given cash and outstanding debt (both in asset units).
    function borrowRatePerSecond(uint256 cash, uint256 debt) external view returns (uint256 rateRay);
}
