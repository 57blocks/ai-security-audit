// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {S1Base} from "./S1Base.sol";

contract SecurityTest is S1Base {
    function setUp() public {
        _setUpShare();
    }

    /// 100M HBR staked (10% of supply) and a modest week of revenue; someone touches the contract every hour.
    /// The USDC accumulator must keep enough precision that the stream still reaches stakers.
    function test_S01_precision_large_stake() public {
        _stake(alice, 100_000_000e18);
        _add(10_000e6);
        hbr.mint(eve, 1_000);
        vm.prank(eve);
        hbr.approve(address(rs), 1_000);
        for (uint256 i; i < 168; ++i) {
            skip(1 hours);
            vm.prank(eve);
            rs.stake(1);
        }
        uint256 got = _claim(alice);
        assertGe(got, 9_900e6, "revenue lost to rounding");
        assertLe(got, 10_000e6);
    }

    /// Revenue that streams while nobody is staked is not stranded: stakers receive all of it.
    function test_S02_revenue_while_nobody_staked() public {
        _add(7_000e6);
        skip(1 days);
        _stake(alice, 1_000e18);
        skip(6 days);
        _add(700e6);
        skip(7 days);
        uint256 got = _claim(alice);
        assertGe(got, 7_699e6, "revenue streamed while nobody was staked is lost");
        assertLe(got, 7_700e6);
    }

    /// Pausing the module (GUARDIAN) stops new stakes and revenue, not stakers leaving: unstake still works.
    function test_S03_unstake_while_paused() public {
        _stake(alice, 1_000e18);
        _add(7_000e6);
        skip(1 days);
        vm.prank(guardian);
        rs.pause();
        vm.prank(alice);
        rs.unstake(1_000e18);
        assertEq(hbr.balanceOf(alice), 1_000e18);
    }

    /// ... and earned revenue can still be claimed.
    function test_S04_claim_while_paused() public {
        _stake(alice, 1_000e18);
        _add(7_000e6);
        skip(1 days);
        vm.prank(guardian);
        rs.pause();
        uint256 got = _claim(alice);
        assertApproxEqRel(got, 1_000e6, 1e14);
    }

    /// Several top-ups mid-stream never promise more than was added; every staker can claim in full.
    function test_S05_top_ups_stay_solvent() public {
        _stake(alice, 1_000e18);
        _stake(bob, 2_000e18);
        _add(7_000e6);
        skip(1 days);
        _add(3_000e6);
        skip(3 days);
        _stake(carol, 1_000e18);
        _add(5_000e6);
        skip(2 days);
        vm.prank(bob);
        rs.unstake(2_000e18);
        skip(10 days);
        uint256 total = _claim(alice) + _claim(bob) + _claim(carol);
        assertLe(total, 15_000e6, "paid more than was added");
        assertGe(total, 14_998e6, "revenue lost");
    }

    /// A staker who leaves and comes back keeps what they earned before and does not earn for the time away.
    function test_S06_earnings_across_exit_and_reentry() public {
        _stake(alice, 1_000e18);
        _stake(bob, 1_000e18);
        _add(7_000e6);
        skip(2 days); // alice 1,000
        vm.prank(alice);
        rs.unstake(1_000e18);
        skip(2 days); // bob alone: 2,000
        vm.startPrank(alice);
        hbr.approve(address(rs), 1_000e18);
        rs.stake(1_000e18);
        vm.stopPrank();
        skip(3 days); // split 3,000
        assertApproxEqRel(rs.earned(alice), 2_500e6, 1e14);
        assertApproxEqRel(rs.earned(bob), 4_500e6, 1e14);
    }
}
