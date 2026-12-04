// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {ProtocolFixture} from "./utils/ProtocolFixture.sol";
import {ILendingPool} from "../src/interfaces/ILendingPool.sol";
import {ProtocolModule} from "../src/core/ProtocolModule.sol";
import {LendingPool} from "../src/pool/LendingPool.sol";
import {FeeOnTransferToken} from "./mocks/FeeOnTransferToken.sol";

contract LendingPoolTest is ProtocolFixture {
    function setUp() public {
        _deployProtocol();
        _supply(carol, 1_000_000e6);
    }

    function test_supply_mints_shares_and_redeems() public {
        uint256 shares = _supply(alice, 1_000e6);
        assertEq(pool.balanceOf(alice), shares);
        vm.prank(alice);
        uint256 out = pool.redeem(shares, alice, alice);
        assertApproxEqAbs(out, 1_000e6, 1);
    }

    function test_borrow_up_to_ltv() public {
        _postCollateral(alice, weth, 1e18); // $2,000, LTV 80% -> $1,600
        vm.prank(alice);
        pool.borrow(1_600e6, alice);
        assertEq(usdc.balanceOf(alice), 1_600e6);
        assertEq(pool.debtOf(alice), 1_600e6);
    }

    function test_borrow_above_ltv_reverts() public {
        _postCollateral(alice, weth, 1e18);
        vm.prank(alice);
        vm.expectRevert(LendingPool.InsufficientCollateral.selector);
        pool.borrow(1_600e6 + 1, alice);
    }

    function test_interest_accrues_to_lenders() public {
        _postCollateral(alice, weth, 1_000e18);
        vm.prank(alice);
        pool.borrow(500_000e6, alice);
        uint256 before = pool.totalAssets();
        skip(365 days);
        pool.accrueInterest();
        assertGt(pool.debtOf(alice), 500_000e6);
        assertGt(pool.totalAssets(), before);
        assertGt(pool.accruedReserves(), 0);
    }

    function test_repay_all_clears_debt() public {
        _postCollateral(alice, weth, 1e18);
        vm.prank(alice);
        pool.borrow(1_000e6, alice);
        skip(30 days);
        usdc.mint(alice, 100e6);
        vm.startPrank(alice);
        usdc.approve(address(pool), type(uint256).max);
        pool.repay(type(uint256).max, alice);
        vm.stopPrank();
        assertEq(pool.debtOf(alice), 0);
    }

    function test_withdraw_collateral_respects_limit() public {
        _postCollateral(alice, weth, 2e18);
        vm.startPrank(alice);
        pool.borrow(1_600e6, alice);
        vm.expectRevert(LendingPool.InsufficientCollateral.selector);
        pool.withdrawCollateral(address(weth), 1.5e18, alice);
        pool.withdrawCollateral(address(weth), 1e18, alice);
        vm.stopPrank();
        assertEq(pool.collateralOf(alice, address(weth)), 1e18);
    }

    function test_liquidation_after_price_drop() public {
        _postCollateral(alice, weth, 1e18);
        vm.prank(alice);
        pool.borrow(1_600e6, alice);
        vm.prank(keeper);
        oracle.setPrice(address(weth), 1_800e18); // threshold 85% of 1800 = 1530 < 1600
        assertLt(pool.healthFactor(alice), 1e18);

        usdc.mint(bob, 800e6);
        vm.startPrank(bob);
        usdc.approve(address(pool), 800e6);
        uint256 seized = pool.liquidate(alice, address(weth), 800e6, bob);
        vm.stopPrank();
        // 800 USD * 1.05 / 1800 = 0.4666 WETH
        assertApproxEqAbs(seized, 0.466666666666666666e18, 1e6);
        assertEq(weth.balanceOf(bob), seized);
    }

    function test_healthy_account_cannot_be_liquidated() public {
        _postCollateral(alice, weth, 1e18);
        vm.prank(alice);
        pool.borrow(1_000e6, alice);
        usdc.mint(bob, 500e6);
        vm.startPrank(bob);
        usdc.approve(address(pool), 500e6);
        vm.expectRevert(LendingPool.NotLiquidatable.selector);
        pool.liquidate(alice, address(weth), 500e6, bob);
        vm.stopPrank();
    }

    function test_fee_on_transfer_collateral_credits_received_amount() public {
        FeeOnTransferToken fot = new FeeOnTransferToken("Taxed", "TAX", 18, 100);
        vm.prank(governor);
        pool.setCollateral(address(fot), 5_000, 6_000, 500, 1_000_000e18);
        vm.prank(keeper);
        oracle.setPrice(address(fot), 1e18);
        fot.mint(alice, 100e18);
        vm.startPrank(alice);
        fot.approve(address(pool), 100e18);
        uint256 credited = pool.depositCollateral(address(fot), 100e18, alice);
        vm.stopPrank();
        assertEq(credited, 99e18);
        assertEq(pool.collateralOf(alice, address(fot)), 99e18);
    }

    function test_only_governor_lists_collateral() public {
        vm.prank(alice);
        vm.expectRevert();
        pool.setCollateral(address(weth), 9_000, 9_500, 500, 1);
    }

    function test_guardian_pause_blocks_borrow_not_repay() public {
        _postCollateral(alice, weth, 1e18);
        vm.prank(alice);
        pool.borrow(500e6, alice);
        vm.prank(guardian);
        pool.pause();
        vm.prank(alice);
        vm.expectRevert(ProtocolModule.ModulePaused.selector);
        pool.borrow(1e6, alice);
        vm.startPrank(alice);
        usdc.approve(address(pool), type(uint256).max);
        pool.repay(type(uint256).max, alice);
        vm.stopPrank();
        assertEq(pool.debtOf(alice), 0);
    }

    function test_sweep_reserves_to_fee_collector() public {
        _postCollateral(alice, weth, 1_000e18);
        vm.prank(alice);
        pool.borrow(500_000e6, alice);
        skip(365 days);
        vm.prank(keeper);
        uint256 swept = pool.sweepReserves();
        assertGt(swept, 0);
        assertEq(usdc.balanceOf(address(feeCollector)), swept);
    }

    function test_donation_does_not_change_share_price() public {
        uint256 before = pool.convertToAssets(1e12);
        usdc.mint(address(pool), 1_000_000e6);
        assertEq(pool.convertToAssets(1e12), before);
    }
}
