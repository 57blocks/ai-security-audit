// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

/// @notice USDC backstop for the lending pool's bad debt. Depositors hold fund shares (not transferable);
///         revenue sent to the fund raises the value of every share, covers lower it.
/// @dev Implemented by `BackstopFund` (src/backstop/BackstopFund.sol),
///      `constructor(IProtocolRegistry registry, IERC20 usdc)`.
interface IBackstopFund {
    event Deposited(address indexed account, uint256 assets, uint256 shares);
    event WithdrawRequested(address indexed account, uint256 assets, uint256 requestedAt);
    event WithdrawCancelled(address indexed account);
    event Withdrawn(address indexed account, uint256 assets, uint256 shares);
    event Covered(address indexed to, uint256 amount);

    /// 7 days: a withdrawal can be completed this long after it was requested ...
    function COOLDOWN() external view returns (uint256);

    /// 2 days: ... and until this much later (requestedAt + COOLDOWN + WINDOW); after that it has to be requested again.
    function WINDOW() external view returns (uint256);

    /// Pulls `assets` USDC from the caller and gives the caller fund shares for it. Returns the shares minted.
    function deposit(uint256 assets) external returns (uint256 shares);

    /// Asks to withdraw `assets` USDC (at most what the caller's shares are worth now). An account has at most one
    /// pending request: a new request replaces the previous one and restarts the cooldown.
    function requestWithdraw(uint256 assets) external;

    /// Drops the caller's pending request.
    function cancelWithdraw() external;

    /// Completes the caller's pending request inside its window and sends the USDC to the caller. Returns the amount paid.
    function withdraw() external returns (uint256 assets);

    /// GOVERNOR: sends `amount` USDC (up to everything the fund holds) to `to` to cover a shortfall.
    function cover(uint256 amount, address to) external;

    /// USDC backing the depositors' shares.
    function totalAssets() external view returns (uint256);

    /// Fund shares outstanding.
    function totalShares() external view returns (uint256);

    /// Fund shares held by `account`.
    function sharesOf(address account) external view returns (uint256);

    /// USDC that `account`'s shares are worth now.
    function assetsOf(address account) external view returns (uint256);

    /// The account's pending request (assets 0 when there is none).
    function pendingWithdrawal(address account) external view returns (uint256 assets, uint256 requestedAt);
}
