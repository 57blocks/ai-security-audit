// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

/// Pooled vault for one ERC20 asset. Depositors receive shares; a withdrawal fee in basis points goes to feeRecipient.
interface IVault {
    event Deposit(address indexed caller, address indexed receiver, uint256 assets, uint256 shares);
    event Withdraw(address indexed caller, address indexed receiver, address indexed owner, uint256 assets, uint256 shares, uint256 fee);

    /// Called once through the proxy right after deployment.
    function initialize(address asset_, address owner_, address feeRecipient_, uint16 feeBps_) external;

    function asset() external view returns (address);
    function owner() external view returns (address);
    function feeRecipient() external view returns (address);
    function feeBps() external view returns (uint16);

    /// Asset balance held by the vault.
    function totalAssets() external view returns (uint256);
    function totalShares() external view returns (uint256);
    function sharesOf(address account) external view returns (uint256);

    /// Pulls `assets` from the caller and credits shares to `receiver`.
    function deposit(uint256 assets, address receiver) external returns (uint256 shares);
    /// Burns `shares` of `owner_` and sends the assets, minus the fee, to `receiver`.
    function withdraw(uint256 shares, address receiver, address owner_) external returns (uint256 assetsOut);

    /// Lets `spender` withdraw up to `amount` of the caller's shares.
    function approveShares(address spender, uint256 amount) external;
    function shareAllowance(address owner_, address spender) external view returns (uint256);

    function setFee(uint16 feeBps_) external;
    function setFeeRecipient(address feeRecipient_) external;
}
