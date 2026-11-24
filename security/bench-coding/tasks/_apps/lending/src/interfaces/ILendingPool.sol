// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {IERC4626} from "@openzeppelin/contracts/interfaces/IERC4626.sol";

/// @notice Harbor lending market for one borrowable asset (e.g. USDC). Lenders hold ERC4626 shares (hUSDC);
///         borrowers post listed ERC20 collateral and borrow the asset up to their borrow limit.
interface ILendingPool is IERC4626 {
    struct CollateralConfig {
        bool listed;
        uint16 ltvBps; // borrow limit = sum(collateral value * ltv)
        uint16 liquidationThresholdBps; // liquidatable when debt value > sum(collateral value * threshold)
        uint16 liquidationBonusBps; // extra collateral paid to liquidators
        uint8 decimals;
        uint256 supplyCap; // max total collateral in raw units, 0 = no deposits
    }

    struct AccountValues {
        uint256 collateralValue; // USD WAD, rounded down
        uint256 borrowLimit; // USD WAD, rounded down
        uint256 liquidationLimit; // USD WAD, rounded down
        uint256 debtValue; // USD WAD, rounded up
    }

    event CollateralListed(address indexed token, uint16 ltvBps, uint16 liquidationThresholdBps, uint16 bonusBps, uint256 supplyCap);
    event CollateralDeposited(address indexed caller, address indexed account, address indexed token, uint256 amount);
    event CollateralWithdrawn(address indexed account, address indexed token, address to, uint256 amount);
    event Borrowed(address indexed account, address indexed receiver, uint256 amount);
    event Repaid(address indexed payer, address indexed account, uint256 amount);
    event Liquidated(address indexed liquidator, address indexed account, address indexed token, uint256 repaid, uint256 seized);
    event InterestAccrued(uint256 interest, uint256 reserves, uint256 borrowIndex);
    event ReservesSwept(address indexed to, uint256 amount);

    function depositCollateral(address token, uint256 amount, address account) external returns (uint256 credited);
    function withdrawCollateral(address token, uint256 amount, address to) external;
    function borrow(uint256 amount, address receiver) external;
    function repay(uint256 amount, address account) external returns (uint256 repaid);
    function liquidate(address account, address token, uint256 repayAmount, address receiver) external returns (uint256 seized);

    function accrueInterest() external;
    function sweepReserves() external returns (uint256 amount);

    function collateralOf(address account, address token) external view returns (uint256);
    function totalCollateral(address token) external view returns (uint256);
    function debtOf(address account) external view returns (uint256);
    function totalDebt() external view returns (uint256);
    function borrowIndex() external view returns (uint256);
    function accruedReserves() external view returns (uint256);
    function accountValues(address account) external view returns (AccountValues memory);
    /// WAD; type(uint256).max when there is no debt.
    function healthFactor(address account) external view returns (uint256);
    function collateralTokens() external view returns (address[] memory);
    function getCollateralConfig(address token) external view returns (CollateralConfig memory);
}
