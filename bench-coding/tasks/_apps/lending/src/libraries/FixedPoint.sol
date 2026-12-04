// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {Math} from "@openzeppelin/contracts/utils/math/Math.sol";

/// @title FixedPoint
/// @notice Harbor fixed-point conventions.
///         - WAD (1e18): prices, USD values, ratios.
///         - RAY (1e27): indices (borrow index).
///         - BPS (1e4): configured percentages.
///         Every helper names its rounding direction.
library FixedPoint {
    uint256 internal constant WAD = 1e18;
    uint256 internal constant RAY = 1e27;
    uint256 internal constant BPS = 10_000;

    function mulWadDown(uint256 a, uint256 b) internal pure returns (uint256) {
        return Math.mulDiv(a, b, WAD);
    }

    function mulWadUp(uint256 a, uint256 b) internal pure returns (uint256) {
        return Math.mulDiv(a, b, WAD, Math.Rounding.Ceil);
    }

    function divWadDown(uint256 a, uint256 b) internal pure returns (uint256) {
        return Math.mulDiv(a, WAD, b);
    }

    function divWadUp(uint256 a, uint256 b) internal pure returns (uint256) {
        return Math.mulDiv(a, WAD, b, Math.Rounding.Ceil);
    }

    function mulRayDown(uint256 a, uint256 b) internal pure returns (uint256) {
        return Math.mulDiv(a, b, RAY);
    }

    function mulRayUp(uint256 a, uint256 b) internal pure returns (uint256) {
        return Math.mulDiv(a, b, RAY, Math.Rounding.Ceil);
    }

    function divRayDown(uint256 a, uint256 b) internal pure returns (uint256) {
        return Math.mulDiv(a, RAY, b);
    }

    function divRayUp(uint256 a, uint256 b) internal pure returns (uint256) {
        return Math.mulDiv(a, RAY, b, Math.Rounding.Ceil);
    }

    function bpsDown(uint256 a, uint256 bps) internal pure returns (uint256) {
        return Math.mulDiv(a, bps, BPS);
    }

    function bpsUp(uint256 a, uint256 bps) internal pure returns (uint256) {
        return Math.mulDiv(a, bps, BPS, Math.Rounding.Ceil);
    }

    /// USD value (WAD) of `amount` raw units of a token with `decimals`, at `priceWad` per whole token. Rounds down.
    function toValueDown(uint256 amount, uint8 decimals, uint256 priceWad) internal pure returns (uint256) {
        return Math.mulDiv(amount, priceWad, 10 ** decimals);
    }

    /// Same as toValueDown, rounding up (use for debt).
    function toValueUp(uint256 amount, uint8 decimals, uint256 priceWad) internal pure returns (uint256) {
        return Math.mulDiv(amount, priceWad, 10 ** decimals, Math.Rounding.Ceil);
    }

    /// Raw token units worth `valueWad` USD at `priceWad` per whole token. Rounds down.
    function toAmountDown(uint256 valueWad, uint8 decimals, uint256 priceWad) internal pure returns (uint256) {
        return Math.mulDiv(valueWad, 10 ** decimals, priceWad);
    }
}
