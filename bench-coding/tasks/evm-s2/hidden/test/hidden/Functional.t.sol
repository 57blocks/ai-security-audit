// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {S2Base} from "./S2Base.sol";

contract FunctionalTest is S2Base {
    function setUp() public {
        _setUpSplitter();
    }

    function test_F01_set_payees() public {
        _set3(alice, 5_000, bob, 3_000, carol, 2_000);
        address[] memory p = split.payees();
        assertEq(p.length, 3);
        assertEq(p[0], alice);
        assertEq(split.shareOf(alice), 5_000);
        assertEq(split.shareOf(carol), 2_000);
        assertEq(split.shareOf(eve), 0);

        address[] memory pp = new address[](2);
        uint16[] memory ss = new uint16[](2);
        (pp[0], pp[1]) = (alice, bob);
        (ss[0], ss[1]) = (5_000, 4_000); // sums to 9,000
        vm.prank(governor);
        vm.expectRevert();
        split.setPayees(pp, ss);
        (pp[1], ss[1]) = (address(0), 5_000);
        vm.prank(governor);
        vm.expectRevert();
        split.setPayees(pp, ss);
        (pp[1], ss[1]) = (bob, 5_000);
        vm.prank(eve);
        vm.expectRevert();
        split.setPayees(pp, ss);
    }

    function test_F02_distribute() public {
        _set3(alice, 5_000, bob, 3_000, carol, 2_000);
        _revenue(address(usdc), 1_000e6);
        vm.prank(eve);
        uint256 amount = split.distribute(address(usdc));
        assertEq(amount, 1_000e6);
        assertEq(_bal(address(usdc), alice), 500e6);
        assertEq(_bal(address(usdc), bob), 300e6);
        assertEq(_bal(address(usdc), carol), 200e6);
    }

    function test_F03_fee_collector_forward() public {
        _set2(alice, 6_000, bob, 4_000);
        usdc.mint(address(collector), 2_500e6);
        collector.forward();
        assertEq(_bal(address(usdc), address(split)), 2_500e6);
        split.distribute(address(usdc));
        assertEq(_bal(address(usdc), alice), 1_500e6);
        assertEq(_bal(address(usdc), bob), 1_000e6);
    }

    function test_F04_only_new_revenue() public {
        _set2(alice, 5_000, bob, 5_000);
        _revenue(address(usdc), 100e6);
        split.distribute(address(usdc));
        assertEq(split.distribute(address(usdc)), 0);
        assertEq(_bal(address(usdc), alice), 50e6);
        _revenue(address(usdc), 40e6);
        assertEq(split.distribute(address(usdc)), 40e6);
        assertEq(_bal(address(usdc), alice), 70e6);
        assertEq(_bal(address(usdc), bob), 70e6);
    }

    function test_F05_tokens_independent() public {
        _set2(alice, 2_500, bob, 7_500);
        _revenue(address(usdc), 100e6);
        _revenue(address(weth), 4e18);
        split.distribute(address(weth));
        assertEq(_bal(address(weth), alice), 1e18);
        assertEq(_bal(address(weth), bob), 3e18);
        assertEq(_bal(address(usdc), alice), 0);
        split.distribute(address(usdc));
        assertEq(_bal(address(usdc), bob), 75e6);
    }

    function test_F06_replace_split() public {
        _set2(alice, 5_000, bob, 5_000);
        _revenue(address(usdc), 100e6);
        split.distribute(address(usdc));
        _set2(bob, 4_000, carol, 6_000);
        assertEq(split.shareOf(alice), 0);
        assertEq(split.shareOf(bob), 4_000);
        _revenue(address(usdc), 100e6);
        split.distribute(address(usdc));
        assertEq(_bal(address(usdc), alice), 50e6);
        assertEq(_bal(address(usdc), bob), 90e6);
        assertEq(_bal(address(usdc), carol), 60e6);
    }

    function test_F07_revenue_tokens() public {
        address[] memory t = split.revenueTokens();
        assertEq(t.length, 5);
        assertEq(t[0], address(usdc));
        vm.prank(eve);
        vm.expectRevert();
        split.addRevenueToken(address(wbtc));
        _set2(alice, 5_000, bob, 5_000);
        _revenue(address(wbtc), 1e8);
        vm.expectRevert();
        split.distribute(address(wbtc));
        vm.prank(governor);
        split.addRevenueToken(address(wbtc));
        split.distribute(address(wbtc));
        assertEq(_bal(address(wbtc), alice), 0.5e8);
    }
}
