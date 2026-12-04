// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

/// @notice One-click deposits into the lending pool from any token.
/// @dev Implemented by `Zapper` in src/zap/Zapper.sol with `constructor(IProtocolRegistry registry, ILendingPool pool)`.
interface IZapper {
    event Zapped(
        address indexed caller, address indexed receiver, address indexed tokenIn, uint256 amountIn, uint256 assets, uint256 shares
    );

    function pool() external view returns (address);

    /// Takes `amountIn` of `tokenIn` from the caller, swaps it into the pool's asset along `path` (a router path as in
    /// ISwapRouter) and deposits the result into the pool for `receiver`. When `tokenIn` is the pool asset, `path` is
    /// empty and nothing is swapped. Returns the pool shares `receiver` got.
    function zapDeposit(
        address tokenIn,
        uint256 amountIn,
        address[] calldata path,
        uint256 minShares,
        address receiver,
        uint256 deadline
    ) external returns (uint256 shares);

    /// Same as zapDeposit, for tokens with EIP-2612 permit: (v, r, s) is the caller's permit for this contract to
    /// spend `amountIn`, valid until `permitDeadline`.
    function zapDepositWithPermit(
        address tokenIn,
        uint256 amountIn,
        address[] calldata path,
        uint256 minShares,
        address receiver,
        uint256 deadline,
        uint256 permitDeadline,
        uint8 v,
        bytes32 r,
        bytes32 s
    ) external returns (uint256 shares);
}
