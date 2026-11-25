// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

/// @notice Queued withdrawals for the lending pool: lenders who cannot withdraw now (the cash is lent out) queue their
///         shares, the queue is filled in order as cash comes back, and the assets are claimed afterwards.
/// @dev Implemented by `LendingPool` (src/pool/LendingPool.sol), whose constructor does not change.
interface IWithdrawalQueue {
    enum Status {
        None, // no such request
        Pending, // queued, shares locked in the pool
        Filled, // shares burned, assets waiting to be claimed
        Claimed, // assets paid to the receiver
        Cancelled // shares returned to the owner
    }

    struct WithdrawalRequest {
        address owner; // whose shares were queued
        address receiver; // who gets the assets
        uint256 shares; // shares locked by the request
        uint256 assets; // assets owed; 0 until the request is filled
        Status status;
    }

    event WithdrawalRequested(uint256 indexed id, address indexed owner, address indexed receiver, uint256 shares);
    event WithdrawalFilled(uint256 indexed id, uint256 shares, uint256 assets);
    event WithdrawalClaimed(uint256 indexed id, address indexed receiver, uint256 assets);
    event WithdrawalCancelled(uint256 indexed id, address indexed owner, uint256 shares);

    /// Queues `shares` of `owner` for withdrawal to `receiver`. The caller is `owner` or has an allowance from
    /// `owner` for the shares, as with ERC4626 `redeem`. The shares leave `owner`'s balance and are held by the pool
    /// until the request is filled or cancelled. Ids start at 1 and increase by one per request.
    function requestRedeem(uint256 shares, address receiver, address owner) external returns (uint256 id);

    /// Fills pending requests in id order, at most `maxRequests` of them, while the pool's available cash covers the
    /// next one. Anyone may call it. Returns how many requests were filled.
    function fillWithdrawals(uint256 maxRequests) external returns (uint256 filled);

    /// Pays a filled request's assets to its receiver. Anyone may call it.
    function claimWithdrawal(uint256 id) external returns (uint256 assets);

    /// Cancels a pending request; the locked shares go back to the owner.
    function cancelWithdrawal(uint256 id) external;

    function withdrawalRequest(uint256 id) external view returns (WithdrawalRequest memory);
}
