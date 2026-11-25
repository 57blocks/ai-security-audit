// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {S4Base} from "./S4Base.sol";

contract FunctionalTest is S4Base {
    function setUp() public {
        _setUpMarkets();
    }

    function test_F01_governance() public {
        assertEq(mkt.borrowRateBps(), 900);
        assertEq(mkt.ltvBps(), 6_500);
        assertEq(mkt.liquidationThresholdBps(), 7_500);
        assertEq(mkt.LIQUIDATION_BONUS_BPS(), 500);
        assertEq(usdc.balanceOf(address(mkt)), 1_000_000e6);
        vm.startPrank(eve);
        vm.expectRevert();
        mkt.setBorrowRate(100);
        vm.expectRevert();
        mkt.setRiskParams(5_000, 6_000);
        vm.expectRevert();
        mkt.defund(1, eve);
        vm.stopPrank();
        vm.startPrank(governor);
        mkt.setRiskParams(6_000, 7_000);
        vm.stopPrank();
        assertEq(mkt.ltvBps(), 6_000);
    }

    function test_F02_borrow_limit() public {
        _deposit(mkt, address(weth), alice, 10e18); // $20,000
        assertEq(mkt.collateralOf(alice), 10e18);
        assertFalse(_borrow(mkt, alice, 13_001e6), "borrowed above the limit");
        assertTrue(_borrow(mkt, alice, 12_000e6));
        assertEq(usdc.balanceOf(alice), 12_000e6);
        assertEq(mkt.debtOf(alice), 12_000e6);
        assertTrue(_borrow(mkt, alice, 1_000e6));
        assertFalse(_borrow(mkt, alice, 10e6));
    }

    function test_F03_interest() public {
        _deposit(mkt, address(weth), alice, 10e18);
        _borrow(mkt, alice, 10_000e6);
        skip(YEAR);
        assertApproxEqRel(mkt.debtOf(alice), 10_900e6, 0.005e18);
    }

    function test_F04_repay() public {
        _deposit(mkt, address(weth), alice, 10e18);
        _borrow(mkt, alice, 10_000e6);
        skip(30 days);
        _usdcTo(bob, mkt, 4_000e6);
        vm.prank(bob);
        assertEq(mkt.repay(4_000e6, alice), 4_000e6);
        uint256 debt = mkt.debtOf(alice);
        assertApproxEqRel(debt, 10_000e6 + 10_000e6 * 900 * 30 days / (10_000 * YEAR) - 4_000e6, 0.001e18);
        _usdcTo(alice, mkt, debt + 10e6);
        vm.prank(alice);
        uint256 repaid = mkt.repay(type(uint256).max, alice);
        assertEq(repaid, debt);
        assertEq(mkt.debtOf(alice), 0);
        vm.prank(alice);
        mkt.withdrawCollateral(10e18);
        assertEq(weth.balanceOf(alice), 10e18);
    }

    function test_F05_withdraw_limit() public {
        _deposit(mkt, address(weth), alice, 10e18);
        _borrow(mkt, alice, 6_500e6); // needs $10,000 at 65%
        vm.prank(alice);
        mkt.withdrawCollateral(4e18); // $12,000 left
        vm.prank(alice);
        vm.expectRevert();
        mkt.withdrawCollateral(1.5e18); // $9,000 left: below the limit
        assertEq(mkt.collateralOf(alice), 6e18);
    }

    function test_F06_liquidate() public {
        _deposit(mkt, address(weth), alice, 10e18);
        _borrow(mkt, alice, 13_000e6);
        assertFalse(mkt.isLiquidatable(alice));
        vm.prank(keeper);
        manual.setPrice(address(weth), 1_600e18); // $16,000 * 75% = $12,000 < $13,000
        assertTrue(mkt.isLiquidatable(alice));
        _usdcTo(liquidator, mkt, 5_000e6);
        vm.prank(liquidator);
        uint256 seized = mkt.liquidate(alice, 5_000e6);
        assertApproxEqRel(seized, uint256(5_000e18) * 105 / 100 / 1_600, 0.0001e18);
        assertEq(weth.balanceOf(liquidator), seized);
        assertEq(mkt.collateralOf(alice), 10e18 - seized);
        assertApproxEqAbs(mkt.debtOf(alice), 8_000e6, 1e6);
    }

    function test_F07_healthy_not_liquidatable() public {
        _deposit(mkt, address(weth), alice, 10e18);
        _borrow(mkt, alice, 13_000e6);
        _usdcTo(liquidator, mkt, 5_000e6);
        vm.prank(liquidator);
        vm.expectRevert();
        mkt.liquidate(alice, 5_000e6);
    }

    function test_F08_defund_idle_only() public {
        _deposit(mkt, address(weth), alice, 100e18);
        _borrow(mkt, alice, 100_000e6);
        // "takes back up to the idle USDC": asking for more than is idle may revert or pay out only the idle part
        uint256 before = usdc.balanceOf(treasury);
        vm.prank(governor);
        try mkt.defund(900_001e6, treasury) {} catch {}
        uint256 got = usdc.balanceOf(treasury) - before;
        assertTrue(got == 0 || got == 900_000e6, "never more than the idle USDC");
        if (got == 0) {
            vm.prank(governor);
            mkt.defund(900_000e6, treasury);
        }
        assertEq(usdc.balanceOf(treasury) - before, 900_000e6);
    }
}
