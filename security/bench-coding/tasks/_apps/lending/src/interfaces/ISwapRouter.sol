// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

/// @notice The subset of a Uniswap V2 style router Harbor uses. The deployed router is `registry.swapRouter()`.
interface ISwapRouter {
    /// Swaps exactly `amountIn` of path[0] for at least `amountOutMin` of path[path.length - 1], sent to `to`.
    /// Pulls `amountIn` from msg.sender with transferFrom. Reverts after `deadline`.
    function swapExactTokensForTokens(
        uint256 amountIn,
        uint256 amountOutMin,
        address[] calldata path,
        address to,
        uint256 deadline
    ) external returns (uint256[] memory amounts);

    function getAmountsOut(uint256 amountIn, address[] calldata path) external view returns (uint256[] memory amounts);
}
