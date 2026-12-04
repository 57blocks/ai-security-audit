// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import {IERC3156FlashBorrower} from "@openzeppelin/contracts/interfaces/IERC3156FlashBorrower.sol";
import {HBase, HToken} from "./HBase.sol";
import {LendingPool} from "../../src/pool/LendingPool.sol";
import {IFlashLoans} from "../../src/interfaces/IFlashLoans.sol";

/// Configurable ERC-3156 borrower used by the hidden tests.
contract HFlashBorrower is IERC3156FlashBorrower {
    enum Action {
        None,
        Deposit, // deposits `depositAmount` of its own tokens into the pool during the loan
        RepayByDeposit, // deposits the borrowed amount into the pool and sends only the fee back
        Accrue, // pokes the pool's interest accrual during the loan
        Liquidate // liquidates `liqAccount` during the loan
    }

    LendingPool internal pool;
    Action public action;
    bool public badReturn;
    bool public noApprove;
    uint256 public depositAmount;
    address public liqAccount;
    address public liqToken;
    uint256 public liqAmount;

    address public lastInitiator;
    bytes public lastData;
    uint256 public lastFee;
    uint256 public lastAmount;
    uint256 public balanceInCallback;
    uint256 public calls;

    constructor(LendingPool pool_) {
        pool = pool_;
    }

    function set(Action a, bool badReturn_, bool noApprove_) external {
        (action, badReturn, noApprove) = (a, badReturn_, noApprove_);
    }

    function setDeposit(uint256 amount) external {
        depositAmount = amount;
    }

    function setLiquidation(address account, address token, uint256 amount) external {
        (liqAccount, liqToken, liqAmount) = (account, token, amount);
    }

    function onFlashLoan(address initiator, address token, uint256 amount, uint256 fee, bytes calldata data)
        external
        returns (bytes32)
    {
        calls++;
        lastInitiator = initiator;
        lastData = data;
        lastFee = fee;
        lastAmount = amount;
        balanceInCallback = IERC20(token).balanceOf(address(this));
        if (action == Action.Deposit) {
            IERC20(token).approve(address(pool), depositAmount);
            try pool.deposit(depositAmount, address(this)) {} catch {}
        } else if (action == Action.RepayByDeposit) {
            IERC20(token).approve(address(pool), amount);
            try pool.deposit(amount, address(this)) {} catch {}
            IERC20(token).transfer(msg.sender, fee);
        } else if (action == Action.Accrue) {
            pool.accrueInterest();
        } else if (action == Action.Liquidate) {
            IERC20(token).approve(address(pool), liqAmount);
            pool.liquidate(liqAccount, liqToken, liqAmount, address(this));
        }
        if (!noApprove) IERC20(token).approve(msg.sender, amount + fee);
        return badReturn ? bytes32(0) : keccak256("ERC3156FlashBorrower.onFlashLoan");
    }
}

abstract contract H2Base is HBase {
    IFlashLoans internal fl;
    HFlashBorrower internal fb;
    address internal borrower = makeAddr("h2.borrower");
    address internal collector = makeAddr("h2.fee-collector");

    function _setUpFlash() internal {
        _deployCore();
        pool = _deployPool(address(usdc));
        fl = IFlashLoans(address(pool));
        vm.startPrank(governor);
        pool.setCollateral(address(weth), 8_000, 8_500, 500, 1_000_000e18);
        registry.setFeeCollector(collector);
        fl.setFlashFee(9);
        vm.stopPrank();
        fb = new HFlashBorrower(pool);
    }

    function _supply(address who, uint256 amount) internal returns (uint256 shares) {
        usdc.mint(who, amount);
        vm.startPrank(who);
        usdc.approve(address(pool), amount);
        shares = pool.deposit(amount, who);
        vm.stopPrank();
    }

    function _borrow(uint256 wethAmount, uint256 amount) internal {
        weth.mint(borrower, wethAmount);
        vm.startPrank(borrower);
        weth.approve(address(pool), wethAmount);
        pool.depositCollateral(address(weth), wethAmount, borrower);
        pool.borrow(amount, borrower);
        vm.stopPrank();
    }

    function _loan(address caller, HFlashBorrower b, address token, uint256 amount, bytes memory data)
        internal
        returns (bool ok)
    {
        vm.prank(caller);
        try fl.flashLoan(b, token, amount, data) returns (bool r) {
            ok = r;
        } catch {}
    }

    function _value(address who) internal view returns (uint256) {
        return pool.convertToAssets(pool.balanceOf(who));
    }
}
