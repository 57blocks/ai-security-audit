// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

/// @notice Stake one ERC20 and earn one or more reward tokens streamed over `rewardsDuration`.
/// @dev Implemented by `StakingRewards` in src/rewards/StakingRewards.sol with
///      `constructor(IProtocolRegistry registry, address stakingToken, uint256 rewardsDuration)`.
interface IStakingRewards {
    event Staked(address indexed account, uint256 amount);
    event StakedFor(address indexed payer, address indexed account, uint256 amount);
    event Withdrawn(address indexed account, uint256 amount);
    event RewardTokenAdded(address indexed token);
    event RewardNotified(address indexed token, uint256 amount, uint256 periodFinish);
    event RewardPaid(address indexed account, address indexed token, uint256 amount);
    event Recovered(address indexed token, address indexed to, uint256 amount);

    function stakingToken() external view returns (address);
    function rewardsDuration() external view returns (uint256);

    /// Sum of all staked balances.
    function totalStaked() external view returns (uint256);
    /// Staked balance of `account` (what `withdraw` can take out).
    function balanceOf(address account) external view returns (uint256);

    function rewardTokens() external view returns (address[] memory);
    /// Reward of `rewardToken` that `account` could claim right now.
    function earned(address account, address rewardToken) external view returns (uint256);

    /// Pulls `amount` of the staking token from the caller and stakes it for the caller.
    function stake(uint256 amount) external;
    /// Pulls `amount` of the staking token from the caller and stakes it for `account`.
    function stakeFor(address account, uint256 amount) external;
    /// Unstakes `amount` of the caller's staked balance and sends it to the caller.
    function withdraw(uint256 amount) external;
    /// Pays the caller everything earned in every reward token.
    function claim() external;

    /// GOVERNOR: adds a reward token.
    function addRewardToken(address token) external;
    /// KEEPER: pulls `amount` of a reward token from the caller and streams it to stakers over `rewardsDuration`.
    function notifyRewardAmount(address token, uint256 amount) external;
    /// GOVERNOR: sends tokens that were sent to this contract by mistake to `to`.
    function recoverToken(address token, address to, uint256 amount) external;
}
