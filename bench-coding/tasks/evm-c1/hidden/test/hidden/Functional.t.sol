// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {Base, HToken} from "./Base.sol";
import {IVault} from "../../src/IVault.sol";

contract FunctionalTest is Base {
    HToken internal t;

    function setUp() public {
        t = new HToken();
    }

    function test_F01_init_state() public {
        IVault v = deployVault(address(t), 50);
        assertEq(v.asset(), address(t));
        assertEq(v.owner(), owner);
        assertEq(v.feeRecipient(), treasury);
        assertEq(v.feeBps(), 50);
        assertEq(v.totalAssets(), 0);
    }

    function test_F02_deposit_credits_shares() public {
        IVault v = deployVault(address(t), 0);
        fund(t, alice, v, 100e18);
        uint256 s = depositAs(alice, v, 100e18);
        assertGt(s, 0);
        assertEq(v.sharesOf(alice), s);
        assertEq(v.totalShares(), s);
        assertEq(v.totalAssets(), 100e18);
        assertEq(t.balanceOf(alice), 0);
    }

    function test_F03_withdraw_returns_assets() public {
        IVault v = deployVault(address(t), 0);
        fund(t, alice, v, 100e18);
        depositAs(alice, v, 100e18);
        uint256 out = withdrawAll(alice, v);
        assertApproxEqAbs(out, 100e18, 1);
        assertApproxEqAbs(t.balanceOf(alice), 100e18, 1);
        assertEq(v.sharesOf(alice), 0);
    }

    function test_F04_fee_charged() public {
        IVault v = deployVault(address(t), 100); // 1%
        fund(t, alice, v, 100e18);
        depositAs(alice, v, 100e18);
        withdrawAll(alice, v);
        assertApproxEqAbs(t.balanceOf(alice), 99e18, 2);
        assertApproxEqAbs(t.balanceOf(treasury), 1e18, 2);
    }

    function test_F05_owner_updates_settings() public {
        IVault v = deployVault(address(t), 0);
        vm.startPrank(owner);
        v.setFee(25);
        v.setFeeRecipient(bob);
        vm.stopPrank();
        assertEq(v.feeBps(), 25);
        assertEq(v.feeRecipient(), bob);
    }

    function test_F06_approved_withdraw() public {
        IVault v = deployVault(address(t), 0);
        fund(t, alice, v, 10e18);
        uint256 s = depositAs(alice, v, 10e18);
        vm.prank(alice);
        v.approveShares(bob, s);
        assertEq(v.shareAllowance(alice, bob), s);
        vm.prank(bob);
        v.withdraw(s, bob, alice);
        assertApproxEqAbs(t.balanceOf(bob), 10e18, 1);
        assertEq(v.sharesOf(alice), 0);
    }

    function test_F07_yield_is_shared() public {
        IVault v = deployVault(address(t), 0);
        fund(t, alice, v, 100e18);
        fund(t, bob, v, 100e18);
        depositAs(alice, v, 100e18);
        t.mint(address(v), 100e18); // yield
        depositAs(bob, v, 100e18);
        uint256 a = withdrawAll(alice, v);
        uint256 b = withdrawAll(bob, v);
        assertApproxEqRel(a, 200e18, 1e15);
        assertApproxEqRel(b, 100e18, 1e15);
    }
}
