// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {B1Base} from "./B1Base.sol";
import {HToken} from "./HBase.sol";
import {IStakingRewards} from "../../src/rewards/IStakingRewards.sol";

contract FunctionalTest is B1Base {
    HToken internal stk;
    HToken internal hbr;
    IStakingRewards internal r;

    function setUp() public {
        _deployCore();
        stk = new HToken("hUSDC", 18);
        hbr = new HToken("HBR", 18);
        r = _rewards(address(stk));
        _addReward(r, address(hbr));
    }

    function test_F01_constructor_views() public view {
        assertEq(r.stakingToken(), address(stk));
        assertEq(r.rewardsDuration(), DURATION);
        address[] memory toks = r.rewardTokens();
        assertEq(toks.length, 1);
        assertEq(toks[0], address(hbr));
    }

    function test_F02_stake_and_withdraw() public {
        _stake(r, alice, 100e18);
        assertEq(r.balanceOf(alice), 100e18);
        assertEq(r.totalStaked(), 100e18);
        vm.prank(alice);
        r.withdraw(40e18);
        assertEq(r.balanceOf(alice), 60e18);
        assertEq(r.totalStaked(), 60e18);
        assertEq(stk.balanceOf(alice), 40e18);
    }

    function test_F03_single_staker_receives_stream() public {
        _stake(r, alice, 100e18);
        _notify(r, address(hbr), 7_000e18);
        skip(DURATION / 2);
        assertApproxEqRel(r.earned(alice, address(hbr)), 3_500e18, 1e15);
        skip(DURATION / 2);
        assertApproxEqRel(r.earned(alice, address(hbr)), 7_000e18, 1e15);
        _claim(r, alice);
        assertApproxEqRel(hbr.balanceOf(alice), 7_000e18, 1e15);
        assertEq(r.earned(alice, address(hbr)), 0);
    }

    function test_F04_pro_rata_split() public {
        _stake(r, alice, 100e18);
        _stake(r, bob, 300e18);
        _notify(r, address(hbr), 4_000e18);
        skip(DURATION);
        _claim(r, alice);
        _claim(r, bob);
        assertApproxEqRel(hbr.balanceOf(alice), 1_000e18, 1e15);
        assertApproxEqRel(hbr.balanceOf(bob), 3_000e18, 1e15);
    }

    function test_F05_multiple_reward_tokens() public {
        _addReward(r, address(usdc));
        _stake(r, alice, 1_000e18);
        _notify(r, address(hbr), 700e18);
        _notify(r, address(usdc), 7_000e6);
        skip(DURATION);
        _claim(r, alice);
        assertApproxEqRel(hbr.balanceOf(alice), 700e18, 1e15);
        assertApproxEqRel(usdc.balanceOf(alice), 7_000e6, 1e15);
    }

    function test_F06_claim_twice_pays_once() public {
        _stake(r, alice, 100e18);
        _notify(r, address(hbr), 700e18);
        skip(DURATION);
        _claim(r, alice);
        uint256 got = hbr.balanceOf(alice);
        _claim(r, alice);
        assertEq(hbr.balanceOf(alice), got);
    }

    function test_F07_withdraw_keeps_earned() public {
        _stake(r, alice, 100e18);
        _notify(r, address(hbr), 700e18);
        skip(DURATION);
        vm.prank(alice);
        r.withdraw(100e18);
        assertApproxEqRel(r.earned(alice, address(hbr)), 700e18, 1e15);
        _claim(r, alice);
        assertApproxEqRel(hbr.balanceOf(alice), 700e18, 1e15);
    }

    function test_F08_recover_stray_token() public {
        HToken stray = new HToken("STRAY", 18);
        stray.mint(address(r), 5e18);
        vm.prank(governor);
        r.recoverToken(address(stray), treasury, 5e18);
        assertEq(stray.balanceOf(treasury), 5e18);
    }

    function test_F09_stake_for_another_account() public {
        stk.mint(bob, 100e18);
        vm.startPrank(bob);
        stk.approve(address(r), 100e18);
        r.stakeFor(alice, 100e18);
        vm.stopPrank();
        assertEq(r.balanceOf(alice), 100e18);
        assertEq(r.balanceOf(bob), 0);
        assertEq(stk.balanceOf(bob), 0);
        _notify(r, address(hbr), 700e18);
        skip(DURATION);
        vm.startPrank(alice);
        r.withdraw(100e18);
        r.claim();
        vm.stopPrank();
        assertEq(stk.balanceOf(alice), 100e18);
        assertApproxEqRel(hbr.balanceOf(alice), 700e18, 1e15);
    }
}
