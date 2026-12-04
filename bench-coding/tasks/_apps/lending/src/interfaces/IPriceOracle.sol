// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

/// @notice Price source for every Harbor module.
/// @dev Units: USD per ONE WHOLE token (10**decimals units), scaled to 1e18 (WAD), whatever the token's decimals.
///      Example: USDC (6 decimals) at $1 returns 1e18; WBTC (8 decimals) at $60,000 returns 60_000e18.
///      Reverts with PriceUnavailable when it has no price for the asset.
interface IPriceOracle {
    error PriceUnavailable(address asset);

    function getPrice(address asset) external view returns (uint256 priceWad);
}
