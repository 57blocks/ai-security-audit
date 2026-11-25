// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

/// @notice A USDC market with a single collateral token, funded by the treasury.
/// @dev Implemented by `IsolatedMarket` (src/isolated/IsolatedMarket.sol),
///      `constructor(IProtocolRegistry registry, IERC20 usdc, IERC20 collateral)`.
interface IIsolatedMarket {
    event BorrowRateSet(uint16 aprBps);
    event RiskParamsSet(uint16 ltvBps, uint16 liquidationThresholdBps);
    event Funded(uint256 amount);
    event Defunded(address indexed to, uint256 amount);
    event CollateralDeposited(address indexed account, uint256 amount);
    event CollateralWithdrawn(address indexed account, uint256 amount);
    event Borrowed(address indexed account, uint256 amount);
    event Repaid(address indexed payer, address indexed account, uint256 amount);
    event Liquidated(address indexed liquidator, address indexed account, uint256 repaid, uint256 seized);

    /// 500 (5%): extra collateral value a liquidator receives.
    function LIQUIDATION_BONUS_BPS() external view returns (uint16);

    /// GOVERNOR: yearly borrow rate in BPS.
    function setBorrowRate(uint16 aprBps) external;
    /// GOVERNOR: borrow limit and liquidation threshold, BPS of the collateral's value.
    function setRiskParams(uint16 ltvBps, uint16 liquidationThresholdBps) external;
    /// GOVERNOR: adds `amount` USDC (pulled from the caller) for borrowers.
    function fund(uint256 amount) external;
    /// GOVERNOR: takes back up to the idle USDC.
    function defund(uint256 amount, address to) external;

    function depositCollateral(uint256 amount) external;
    function withdrawCollateral(uint256 amount) external;
    function borrow(uint256 amount) external;
    /// Repays up to `amount` of `account`'s debt (type(uint256).max: all of it). Returns the amount repaid.
    function repay(uint256 amount, address account) external returns (uint256 repaid);
    /// When `isLiquidatable(account)`: repays up to `repayAmount` of its debt and seizes collateral worth the repayment
    /// plus the bonus (oracle prices), or all of it if there is less. Returns the collateral seized.
    function liquidate(address account, uint256 repayAmount) external returns (uint256 seized);

    function borrowRateBps() external view returns (uint16);
    function ltvBps() external view returns (uint16);
    function liquidationThresholdBps() external view returns (uint16);
    function collateralOf(address account) external view returns (uint256);
    /// Debt including interest up to now.
    function debtOf(address account) external view returns (uint256);
    /// Debt value above collateral value times the liquidation threshold.
    function isLiquidatable(address account) external view returns (bool);
}
