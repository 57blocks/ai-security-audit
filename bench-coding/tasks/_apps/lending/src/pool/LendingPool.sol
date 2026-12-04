// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import {IERC20Metadata} from "@openzeppelin/contracts/token/ERC20/extensions/IERC20Metadata.sol";
import {ERC20} from "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import {ERC4626} from "@openzeppelin/contracts/token/ERC20/extensions/ERC4626.sol";
import {SafeERC20} from "@openzeppelin/contracts/token/ERC20/utils/SafeERC20.sol";
import {ReentrancyGuard} from "@openzeppelin/contracts/utils/ReentrancyGuard.sol";
import {Math} from "@openzeppelin/contracts/utils/math/Math.sol";

import {IERC4626} from "@openzeppelin/contracts/interfaces/IERC4626.sol";
import {ILendingPool} from "../interfaces/ILendingPool.sol";
import {IInterestRateModel} from "../interfaces/IInterestRateModel.sol";
import {IPriceOracle} from "../interfaces/IPriceOracle.sol";
import {IProtocolRegistry} from "../interfaces/IProtocolRegistry.sol";
import {ProtocolModule} from "../core/ProtocolModule.sol";
import {Roles} from "../access/Roles.sol";
import {FixedPoint} from "../libraries/FixedPoint.sol";
import {TokenTransfers} from "../libraries/TokenTransfers.sol";

/// @title LendingPool
/// @notice One-asset lending market. Lenders deposit the asset and receive ERC4626 shares (hUSDC); borrowers post
///         listed collateral and borrow the asset. Debt grows with a RAY borrow index; a reserve factor of the
///         interest accrues to the protocol and is swept to the FeeCollector.
contract LendingPool is ERC4626, ProtocolModule, ReentrancyGuard, ILendingPool {
    using SafeERC20 for IERC20;
    using TokenTransfers for IERC20;
    using FixedPoint for uint256;

    error NotListed(address token);
    error InvalidConfig();
    error SupplyCapExceeded(address token);
    error InsufficientCollateral();
    error InsufficientCash();
    error NotLiquidatable();
    error NothingToRepay();

    uint256 public constant CLOSE_FACTOR_BPS = 5_000;
    uint256 public constant MAX_RESERVE_FACTOR_BPS = 5_000;
    uint256 public constant MAX_COLLATERAL_TOKENS = 16;

    IInterestRateModel public rateModel;
    uint16 public reserveFactorBps;

    uint256 public borrowIndex = FixedPoint.RAY;
    uint256 public accruedReserves;
    uint256 public totalScaledDebt;
    uint256 public cash;
    uint40 public lastAccrual;

    mapping(address => uint256) public scaledDebtOf;
    mapping(address => CollateralConfig) internal _collateral;
    mapping(address => mapping(address => uint256)) public collateralOf;
    mapping(address => uint256) public totalCollateral;
    address[] internal _collateralTokens;

    event RateModelSet(address indexed model);
    event ReserveFactorSet(uint16 bps);

    constructor(
        IProtocolRegistry registry_,
        IERC20 asset_,
        IInterestRateModel rateModel_,
        string memory name_,
        string memory symbol_
    ) ERC20(name_, symbol_) ERC4626(asset_) ProtocolModule(registry_) {
        if (address(rateModel_) == address(0)) revert ZeroAddress();
        rateModel = rateModel_;
        lastAccrual = uint40(block.timestamp);
    }

    // ------------------------------------------------------------------
    // Governance
    // ------------------------------------------------------------------

    /// Lists or updates a collateral token. Lowering parameters can make accounts liquidatable; that is intended.
    function setCollateral(
        address token,
        uint16 ltvBps,
        uint16 liquidationThresholdBps,
        uint16 liquidationBonusBps,
        uint256 supplyCap
    ) external onlyRole(Roles.GOVERNOR) {
        if (token == address(0)) revert ZeroAddress();
        if (token == asset()) revert InvalidConfig();
        if (ltvBps > liquidationThresholdBps || liquidationThresholdBps >= FixedPoint.BPS) revert InvalidConfig();
        if (liquidationBonusBps > 2_000) revert InvalidConfig();
        // The bonus must still leave the liquidator's seizure covered by the collateral at the threshold.
        if (uint256(liquidationThresholdBps) * (FixedPoint.BPS + liquidationBonusBps) > FixedPoint.BPS * FixedPoint.BPS) {
            revert InvalidConfig();
        }
        CollateralConfig storage c = _collateral[token];
        if (!c.listed) {
            if (_collateralTokens.length >= MAX_COLLATERAL_TOKENS) revert InvalidConfig();
            c.listed = true;
            c.decimals = IERC20Metadata(token).decimals();
            _collateralTokens.push(token);
        }
        c.ltvBps = ltvBps;
        c.liquidationThresholdBps = liquidationThresholdBps;
        c.liquidationBonusBps = liquidationBonusBps;
        c.supplyCap = supplyCap;
        emit CollateralListed(token, ltvBps, liquidationThresholdBps, liquidationBonusBps, supplyCap);
    }

    function setRateModel(IInterestRateModel model) external onlyRole(Roles.GOVERNOR) {
        if (address(model) == address(0)) revert ZeroAddress();
        _accrue();
        rateModel = model;
        emit RateModelSet(address(model));
    }

    function setReserveFactor(uint16 bps) external onlyRole(Roles.GOVERNOR) {
        if (bps > MAX_RESERVE_FACTOR_BPS) revert InvalidConfig();
        _accrue();
        reserveFactorBps = bps;
        emit ReserveFactorSet(bps);
    }

    /// Sends accrued reserves (as far as cash allows) to the FeeCollector. KEEPER job.
    function sweepReserves() external nonReentrant onlyRole(Roles.KEEPER) returns (uint256 amount) {
        _accrue();
        address to = registry.feeCollector();
        if (to == address(0)) revert ZeroAddress();
        amount = Math.min(accruedReserves, cash);
        accruedReserves -= amount;
        cash -= amount;
        IERC20(asset()).push(to, amount);
        emit ReservesSwept(to, amount);
    }

    // ------------------------------------------------------------------
    // Lender side (ERC4626)
    // ------------------------------------------------------------------

    function totalAssets() public view override(ERC4626, IERC4626) returns (uint256) {
        (uint256 index, uint256 reserves) = _previewAccrual();
        return cash + totalScaledDebt.mulRayUp(index) - reserves;
    }

    function deposit(uint256 assets, address receiver)
        public
        override(ERC4626, IERC4626)
        nonReentrant
        whenNotPaused
        returns (uint256)
    {
        _accrue();
        return super.deposit(assets, receiver);
    }

    function mint(uint256 shares, address receiver)
        public
        override(ERC4626, IERC4626)
        nonReentrant
        whenNotPaused
        returns (uint256)
    {
        _accrue();
        return super.mint(shares, receiver);
    }

    function withdraw(uint256 assets, address receiver, address owner)
        public
        override(ERC4626, IERC4626)
        nonReentrant
        returns (uint256)
    {
        _accrue();
        return super.withdraw(assets, receiver, owner);
    }

    function redeem(uint256 shares, address receiver, address owner)
        public
        override(ERC4626, IERC4626)
        nonReentrant
        returns (uint256)
    {
        _accrue();
        return super.redeem(shares, receiver, owner);
    }

    function maxWithdraw(address owner) public view override(ERC4626, IERC4626) returns (uint256) {
        return Math.min(super.maxWithdraw(owner), cash);
    }

    function maxRedeem(address owner) public view override(ERC4626, IERC4626) returns (uint256) {
        return Math.min(super.maxRedeem(owner), _convertToShares(cash, Math.Rounding.Floor));
    }

    function _deposit(address caller, address receiver, uint256 assets, uint256 shares) internal override {
        super._deposit(caller, receiver, assets, shares);
        cash += assets;
    }

    function _withdraw(address caller, address receiver, address owner, uint256 assets, uint256 shares)
        internal
        override
    {
        if (assets > cash) revert InsufficientCash();
        cash -= assets;
        super._withdraw(caller, receiver, owner, assets, shares);
    }

    /// Virtual shares against first-depositor inflation.
    function _decimalsOffset() internal pure override returns (uint8) {
        return 6;
    }

    // ------------------------------------------------------------------
    // Borrower side
    // ------------------------------------------------------------------

    function depositCollateral(address token, uint256 amount, address account)
        external
        nonReentrant
        whenNotPaused
        returns (uint256 credited)
    {
        CollateralConfig storage c = _collateral[token];
        if (!c.listed) revert NotListed(token);
        if (account == address(0)) revert ZeroAddress();
        if (amount == 0) revert ZeroAmount();
        credited = IERC20(token).pullMeasured(msg.sender, amount);
        if (totalCollateral[token] + credited > c.supplyCap) revert SupplyCapExceeded(token);
        collateralOf[account][token] += credited;
        totalCollateral[token] += credited;
        emit CollateralDeposited(msg.sender, account, token, credited);
    }

    function withdrawCollateral(address token, uint256 amount, address to) external nonReentrant {
        if (to == address(0)) revert ZeroAddress();
        if (amount == 0) revert ZeroAmount();
        _accrue();
        collateralOf[msg.sender][token] -= amount;
        totalCollateral[token] -= amount;
        if (scaledDebtOf[msg.sender] != 0) {
            AccountValues memory v = _accountValues(msg.sender);
            if (v.debtValue > v.borrowLimit) revert InsufficientCollateral();
        }
        IERC20(token).push(to, amount);
        emit CollateralWithdrawn(msg.sender, token, to, amount);
    }

    function borrow(uint256 amount, address receiver) external nonReentrant whenNotPaused {
        if (receiver == address(0)) revert ZeroAddress();
        if (amount == 0) revert ZeroAmount();
        _accrue();
        if (amount > cash) revert InsufficientCash();
        uint256 scaled = amount.divRayUp(borrowIndex);
        scaledDebtOf[msg.sender] += scaled;
        totalScaledDebt += scaled;
        AccountValues memory v = _accountValues(msg.sender);
        if (v.debtValue > v.borrowLimit) revert InsufficientCollateral();
        cash -= amount;
        IERC20(asset()).safeTransfer(receiver, amount);
        emit Borrowed(msg.sender, receiver, amount);
    }

    /// Repays up to `amount` of `account`'s debt; type(uint256).max repays everything.
    function repay(uint256 amount, address account) external nonReentrant returns (uint256 repaid) {
        _accrue();
        uint256 debt = _debtOf(account);
        if (debt == 0) revert NothingToRepay();
        repaid = Math.min(amount, debt);
        _reduceDebt(account, repaid, debt);
        IERC20(asset()).safeTransferFrom(msg.sender, address(this), repaid);
        cash += repaid;
        emit Repaid(msg.sender, account, repaid);
    }

    /// Repays part of an unhealthy account's debt and seizes collateral worth the repayment plus the bonus.
    function liquidate(address account, address token, uint256 repayAmount, address receiver)
        external
        nonReentrant
        returns (uint256 seized)
    {
        if (receiver == address(0)) revert ZeroAddress();
        CollateralConfig storage c = _collateral[token];
        if (!c.listed) revert NotListed(token);
        _accrue();
        AccountValues memory v = _accountValues(account);
        if (v.debtValue <= v.liquidationLimit) revert NotLiquidatable();

        uint256 debt = _debtOf(account);
        uint256 maxRepay = debt.bpsUp(CLOSE_FACTOR_BPS);
        if (repayAmount > maxRepay) repayAmount = maxRepay;
        uint256 available = collateralOf[account][token];
        (repayAmount, seized) = _seizeAmounts(token, c, repayAmount, available, debt);
        if (repayAmount == 0 || seized == 0) revert ZeroAmount();

        _reduceDebt(account, repayAmount, debt);
        collateralOf[account][token] = available - seized;
        totalCollateral[token] -= seized;

        IERC20(asset()).safeTransferFrom(msg.sender, address(this), repayAmount);
        cash += repayAmount;
        IERC20(token).push(receiver, seized);
        emit Liquidated(msg.sender, account, token, repayAmount, seized);
    }

    function accrueInterest() external {
        _accrue();
    }

    // ------------------------------------------------------------------
    // Views
    // ------------------------------------------------------------------

    function debtOf(address account) external view returns (uint256) {
        (uint256 index,) = _previewAccrual();
        return scaledDebtOf[account].mulRayUp(index);
    }

    function totalDebt() external view returns (uint256) {
        (uint256 index,) = _previewAccrual();
        return totalScaledDebt.mulRayUp(index);
    }

    function accountValues(address account) external view returns (AccountValues memory) {
        return _accountValues(account);
    }

    function healthFactor(address account) external view returns (uint256) {
        AccountValues memory v = _accountValues(account);
        if (v.debtValue == 0) return type(uint256).max;
        return v.liquidationLimit.divWadDown(v.debtValue);
    }

    function collateralTokens() external view returns (address[] memory) {
        return _collateralTokens;
    }

    function getCollateralConfig(address token) external view returns (CollateralConfig memory) {
        return _collateral[token];
    }

    // ------------------------------------------------------------------
    // Internals
    // ------------------------------------------------------------------

    /// Collateral seized for `repayAmount`, capped at what the account holds (then the repayment shrinks to match).
    function _seizeAmounts(
        address token,
        CollateralConfig storage c,
        uint256 repayAmount,
        uint256 available,
        uint256 debt
    ) internal view returns (uint256 repaid, uint256 seized) {
        IPriceOracle oracle = _oracle();
        uint8 assetDecimals = IERC20Metadata(asset()).decimals();
        uint256 assetPrice = oracle.getPrice(asset());
        uint256 tokenPrice = oracle.getPrice(token);
        uint256 bonus = FixedPoint.BPS + c.liquidationBonusBps;
        repaid = repayAmount;
        seized = repaid.toValueDown(assetDecimals, assetPrice).bpsDown(bonus).toAmountDown(c.decimals, tokenPrice);
        if (seized > available) {
            seized = available;
            uint256 cappedValue = Math.mulDiv(seized.toValueDown(c.decimals, tokenPrice), FixedPoint.BPS, bonus);
            repaid = Math.mulDiv(cappedValue, 10 ** assetDecimals, assetPrice, Math.Rounding.Ceil);
            if (repaid > debt) repaid = debt;
        }
    }

    function _debtOf(address account) internal view returns (uint256) {
        return scaledDebtOf[account].mulRayUp(borrowIndex);
    }

    function _reduceDebt(address account, uint256 amount, uint256 debt) internal {
        uint256 scaled = amount == debt ? scaledDebtOf[account] : amount.divRayDown(borrowIndex);
        scaledDebtOf[account] -= scaled;
        totalScaledDebt -= scaled;
    }

    /// Values an account at current oracle prices. Tokens the account does not hold are not priced, so one
    /// broken feed only affects the accounts that use that collateral.
    function _accountValues(address account) internal view returns (AccountValues memory v) {
        IPriceOracle oracle = _oracle();
        uint256 n = _collateralTokens.length;
        for (uint256 i; i < n; ++i) {
            address token = _collateralTokens[i];
            uint256 amount = collateralOf[account][token];
            if (amount == 0) continue;
            CollateralConfig storage c = _collateral[token];
            uint256 value = amount.toValueDown(c.decimals, oracle.getPrice(token));
            v.collateralValue += value;
            v.borrowLimit += value.bpsDown(c.ltvBps);
            v.liquidationLimit += value.bpsDown(c.liquidationThresholdBps);
        }
        uint256 scaled = scaledDebtOf[account];
        if (scaled != 0) {
            (uint256 index,) = _previewAccrual();
            v.debtValue = scaled.mulRayUp(index).toValueUp(IERC20Metadata(asset()).decimals(), oracle.getPrice(asset()));
        }
    }

    function _previewAccrual() internal view returns (uint256 index, uint256 reserves) {
        index = borrowIndex;
        reserves = accruedReserves;
        uint256 dt = block.timestamp - lastAccrual;
        if (dt == 0 || totalScaledDebt == 0) return (index, reserves);
        uint256 debt = totalScaledDebt.mulRayUp(index);
        uint256 factor = rateModel.borrowRatePerSecond(cash, debt) * dt; // RAY
        uint256 interest = debt.mulRayDown(factor);
        index += index.mulRayDown(factor);
        reserves += interest.bpsDown(reserveFactorBps);
    }

    function _accrue() internal {
        if (block.timestamp == lastAccrual) return;
        (uint256 index, uint256 reserves) = _previewAccrual();
        uint256 interest = totalScaledDebt.mulRayUp(index) - totalScaledDebt.mulRayUp(borrowIndex);
        borrowIndex = index;
        accruedReserves = reserves;
        lastAccrual = uint40(block.timestamp);
        if (interest != 0) emit InterestAccrued(interest, reserves, index);
    }
}
