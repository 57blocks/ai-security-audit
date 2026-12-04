// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

/// @notice Shares protocol revenue (USDC) with HBR stakers.
/// @dev Implemented by `RevenueShare` (src/revenue/RevenueShare.sol),
///      `constructor(IProtocolRegistry registry, IERC20 hbr, IERC20 usdc)`.
interface IRevenueShare {
    event Staked(address indexed account, uint256 amount);
    event Unstaked(address indexed account, uint256 amount);
    event Claimed(address indexed account, uint256 amount);
    event RevenueAdded(uint256 amount, uint256 streamEnd);

    /// 7 days: revenue added now (plus whatever has not streamed yet) streams to stakers over this period.
    function STREAM_DURATION() external view returns (uint256);

    /// Stakes `amount` HBR from the caller.
    function stake(uint256 amount) external;

    /// Returns `amount` of the caller's staked HBR to the caller.
    function unstake(uint256 amount) external;

    /// Pays the caller's earned USDC. Returns the amount paid.
    function claim() external returns (uint256 paid);

    /// KEEPER: pulls `amount` USDC from the caller and starts streaming it (with what is left of the current stream).
    function addRevenue(uint256 amount) external;

    /// USDC the account can claim now.
    function earned(address account) external view returns (uint256);

    function stakedOf(address account) external view returns (uint256);
    function totalStaked() external view returns (uint256);
}
