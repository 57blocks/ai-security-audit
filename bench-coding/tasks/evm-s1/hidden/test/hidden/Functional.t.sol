// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {S1Base} from "./S1Base.sol";

contract FunctionalTest is S1Base {
    function setUp() public {
        _setUpShare();
    }

    function test_F01_stake_unstake() public {
        assertEq(rs.STREAM_DURATION(), 7 days);
        _stake(alice, 1_000e18);
        _stake(bob, 3_000e18);
        assertEq(rs.stakedOf(alice), 1_000e18);
        assertEq(rs.totalStaked(), 4_000e18);
        assertEq(hbr.balanceOf(address(rs)), 4_000e18);
        vm.prank(alice);
        rs.unstake(400e18);
        assertEq(rs.stakedOf(alice), 600e18);
        assertEq(rs.totalStaked(), 3_600e18);
        assertEq(hbr.balanceOf(alice), 400e18);
        vm.prank(alice);
        vm.expectRevert();
        rs.unstake(601e18);
    }

    function test_F02_add_revenue_keeper_only() public {
        _stake(alice, 1_000e18);
        usdc.mint(eve, 1_000e6);
        vm.startPrank(eve);
        usdc.approve(address(rs), 1_000e6);
        vm.expectRevert();
        rs.addRevenue(1_000e6);
        vm.stopPrank();
        _add(7_000e6);
        assertEq(usdc.balanceOf(address(rs)), 7_000e6);
        assertEq(usdc.balanceOf(keeper), 0);
    }

    function test_F03_single_staker_gets_stream() public {
        _stake(alice, 1_000e18);
        _add(7_000e6);
        skip(7 days);
        assertApproxEqRel(rs.earned(alice), 7_000e6, 1e14);
        skip(3 days);
        assertApproxEqRel(rs.earned(alice), 7_000e6, 1e14, "nothing streams after the end");
        uint256 got = _claim(alice);
        assertApproxEqRel(got, 7_000e6, 1e14);
        assertLe(got, 7_000e6);
    }

    function test_F04_streams_linearly() public {
        _stake(alice, 1_000e18);
        _add(7_000e6);
        skip(1 days);
        assertApproxEqRel(rs.earned(alice), 1_000e6, 1e14);
        skip(2 days + 12 hours);
        assertApproxEqRel(rs.earned(alice), 3_500e6, 1e14);
    }

    function test_F05_pro_rata() public {
        _stake(alice, 1_000e18);
        _stake(bob, 3_000e18);
        _add(7_000e6);
        skip(7 days);
        assertApproxEqRel(rs.earned(alice), 1_750e6, 1e14);
        assertApproxEqRel(rs.earned(bob), 5_250e6, 1e14);
    }

    function test_F06_late_staker() public {
        _stake(alice, 1_000e18);
        _add(7_000e6);
        skip(3 days);
        _stake(bob, 1_000e18); // from here alice and bob split 4,000
        skip(4 days);
        assertApproxEqRel(rs.earned(alice), 5_000e6, 1e14);
        assertApproxEqRel(rs.earned(bob), 2_000e6, 1e14);
    }

    function test_F07_top_up_restreams_remainder() public {
        _stake(alice, 1_000e18);
        _add(7_000e6);
        skip(2 days); // 2,000 streamed, 5,000 left
        _add(2_000e6); // 7,000 over the next 7 days
        skip(1 days);
        assertApproxEqRel(rs.earned(alice), 3_000e6, 1e14);
        skip(6 days);
        assertApproxEqRel(rs.earned(alice), 9_000e6, 1e14);
    }

    function test_F08_claim_resets() public {
        _stake(alice, 1_000e18);
        _add(7_000e6);
        skip(2 days);
        uint256 got = _claim(alice);
        assertApproxEqRel(got, 2_000e6, 1e14);
        assertEq(rs.earned(alice), 0);
        skip(1 days);
        assertApproxEqRel(_claim(alice), 1_000e6, 1e14);
    }

    function test_F09_unstake_keeps_earnings() public {
        _stake(alice, 1_000e18);
        _add(7_000e6);
        skip(2 days);
        vm.prank(alice);
        rs.unstake(1_000e18);
        skip(1 days);
        assertApproxEqRel(rs.earned(alice), 2_000e6, 1e14);
        assertApproxEqRel(_claim(alice), 2_000e6, 1e14);
    }
}
