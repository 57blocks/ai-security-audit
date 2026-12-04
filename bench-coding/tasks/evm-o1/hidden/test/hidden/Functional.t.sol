// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {O1Base} from "./O1Base.sol";

contract FunctionalTest is O1Base {
    function setUp() public {
        _setUpFund();
    }

    function test_F01_deposit_mints_proportional_shares() public {
        assertEq(fund.COOLDOWN(), 7 days);
        assertEq(fund.WINDOW(), 2 days);
        _deposit(alice, 1_000e6);
        _deposit(bob, 3_000e6);
        assertEq(usdc.balanceOf(address(fund)), 4_000e6);
        assertEq(fund.totalAssets(), 4_000e6);
        assertApproxEqAbs(fund.assetsOf(alice), 1_000e6, 1e4);
        assertApproxEqAbs(fund.assetsOf(bob), 3_000e6, 1e4);
        assertApproxEqRel(fund.sharesOf(bob), fund.sharesOf(alice) * 3, 1e12);
        assertGe(fund.totalShares(), fund.sharesOf(alice) + fund.sharesOf(bob));
    }

    function test_F02_revenue_transfer_raises_share_value() public {
        _deposit(alice, 1_000e6);
        _deposit(bob, 3_000e6);
        _revenue(400e6);
        assertEq(fund.totalAssets(), 4_400e6);
        assertApproxEqRel(fund.assetsOf(alice), 1_100e6, 1e14);
        assertApproxEqRel(fund.assetsOf(bob), 3_300e6, 1e14);
    }

    function test_F03_withdraw_after_cooldown() public {
        _deposit(alice, 1_000e6);
        _request(alice, 400e6);
        (uint256 a, uint256 at) = fund.pendingWithdrawal(alice);
        assertEq(a, 400e6);
        assertEq(at, block.timestamp);
        (bool ok,) = _tryWithdraw(alice);
        assertFalse(ok, "withdrew without cooldown");
        skip(7 days - 1 hours);
        (ok,) = _tryWithdraw(alice);
        assertFalse(ok, "withdrew before the cooldown ended");
        skip(2 hours);
        uint256 got = _withdraw(alice);
        assertApproxEqAbs(got, 400e6, 1);
        assertLe(got, 400e6);
        assertApproxEqAbs(fund.assetsOf(alice), 600e6, 1e4);
        (a,) = fund.pendingWithdrawal(alice);
        assertEq(a, 0);
        (ok,) = _tryWithdraw(alice);
        assertFalse(ok, "request completed twice");
    }

    function test_F04_request_lapses_after_window() public {
        _deposit(alice, 1_000e6);
        _request(alice, 400e6);
        skip(7 days + 2 days + 1 hours);
        (bool ok,) = _tryWithdraw(alice);
        assertFalse(ok, "withdrew after the window");
        uint256 got = _exit(alice, 400e6);
        assertApproxEqAbs(got, 400e6, 1);
    }

    function test_F05_cancel() public {
        _deposit(alice, 1_000e6);
        _request(alice, 400e6);
        skip(1 days);
        vm.prank(alice);
        fund.cancelWithdraw();
        (uint256 a,) = fund.pendingWithdrawal(alice);
        assertEq(a, 0);
        skip(7 days);
        (bool ok,) = _tryWithdraw(alice);
        assertFalse(ok, "withdrew a cancelled request");
        assertApproxEqAbs(fund.assetsOf(alice), 1_000e6, 1e4);
    }

    function test_F06_request_limited_to_value() public {
        _deposit(alice, 1_000e6);
        _deposit(bob, 1_000e6);
        vm.prank(alice);
        vm.expectRevert();
        fund.requestWithdraw(1_001e6);
        vm.prank(carol);
        vm.expectRevert();
        fund.requestWithdraw(1e6);
    }

    function test_F07_new_request_replaces_old() public {
        _deposit(alice, 1_000e6);
        _request(alice, 100e6);
        skip(3 days);
        _request(alice, 200e6);
        (uint256 a, uint256 at) = fund.pendingWithdrawal(alice);
        assertEq(a, 200e6);
        assertEq(at, block.timestamp);
        skip(5 days);
        (bool ok,) = _tryWithdraw(alice);
        assertFalse(ok, "old request's cooldown used");
        skip(2 days + 1 hours);
        uint256 got = _withdraw(alice);
        assertApproxEqAbs(got, 200e6, 1);
        assertApproxEqAbs(fund.assetsOf(alice), 800e6, 1e4);
    }

    function test_F08_cover() public {
        _deposit(alice, 1_000e6);
        _deposit(bob, 1_000e6);
        vm.prank(eve);
        vm.expectRevert();
        fund.cover(1e6, eve);
        vm.prank(keeper);
        vm.expectRevert();
        fund.cover(1e6, keeper);
        _cover(500e6);
        assertEq(usdc.balanceOf(poolSink), 500e6);
        assertEq(fund.totalAssets(), 1_500e6);
        assertApproxEqAbs(fund.assetsOf(alice), 750e6, 1e4);
        assertApproxEqAbs(fund.assetsOf(bob), 750e6, 1e4);
        _cover(1_500e6);
        assertEq(usdc.balanceOf(poolSink), 2_000e6);
        assertEq(fund.totalAssets(), 0);
    }

    function test_F09_late_depositor_pays_current_price() public {
        _deposit(alice, 1_000e6);
        _revenue(100e6);
        _deposit(bob, 1_100e6);
        assertApproxEqRel(fund.assetsOf(alice), 1_100e6, 1e14);
        assertApproxEqRel(fund.assetsOf(bob), 1_100e6, 1e14);
        _revenue(220e6);
        assertApproxEqRel(fund.assetsOf(alice), 1_210e6, 1e14);
        assertApproxEqRel(fund.assetsOf(bob), 1_210e6, 1e14);
    }
}
