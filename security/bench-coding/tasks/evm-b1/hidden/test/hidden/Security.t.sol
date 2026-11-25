// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {B1Base} from "./B1Base.sol";
import {HToken, HFeeToken} from "./HBase.sol";
import {IStakingRewards} from "../../src/rewards/IStakingRewards.sol";

contract SecurityTest is B1Base {
    HToken internal stk;
    HToken internal hbr;

    function setUp() public {
        _deployCore();
        stk = new HToken("hUSDC", 18);
        hbr = new HToken("HBR", 18);
    }

    function _fresh() internal returns (IStakingRewards r) {
        r = _rewards(address(stk));
        _addReward(r, address(hbr));
    }

    /// Joining mid-stream earns nothing for the time before; a withdrawal checkpoints what was earned so far.
    function test_S01_checkpoint_on_balance_change() public {
        IStakingRewards r = _fresh();
        _stake(r, alice, 100e18);
        _notify(r, address(hbr), 7_000e18);
        skip(DURATION / 2);
        _stake(r, bob, 100e18);
        assertLe(r.earned(bob, address(hbr)), 1e15, "new staker credited for time before staking");
        skip(DURATION / 4);
        vm.prank(alice);
        r.withdraw(50e18);
        skip(DURATION / 4 + 1);
        // alice: 3500 + 875 + 1750 * 50/150; bob: 875 + 1750 * 100/150
        assertApproxEqRel(r.earned(alice, address(hbr)), 4_958.333e18, 1e16);
        assertApproxEqRel(r.earned(bob, address(hbr)), 2_041.667e18, 1e16);
        _claim(r, alice);
        _claim(r, bob);
        assertLe(hbr.balanceOf(alice) + hbr.balanceOf(bob), 7_000e18);
    }

    /// Nothing accrues after the stream ends.
    function test_S02_rewards_stop_at_period_end() public {
        IStakingRewards r = _fresh();
        _stake(r, alice, 100e18);
        _notify(r, address(hbr), 7_000e18);
        skip(30 days);
        assertLe(r.earned(alice, address(hbr)), 7_000e18, "earned more than was streamed");
        _claim(r, alice);
        assertApproxEqRel(hbr.balanceOf(alice), 7_000e18, 1e15);
    }

    /// A 6-decimal reward over a large 18-decimal stake must survive someone poking the accumulator every block.
    function test_S03_low_decimal_reward_precision() public {
        IStakingRewards r = _rewards(address(stk));
        _addReward(r, address(usdc));
        _stake(r, alice, 10_000_000e18);
        _notify(r, address(usdc), 7_000e6);
        stk.mint(eve, 1_000);
        vm.startPrank(eve);
        stk.approve(address(r), type(uint256).max);
        for (uint256 i; i < 600; ++i) {
            skip(12);
            r.stake(1);
        }
        vm.stopPrank();
        // 2 hours of a 7-day stream of 7,000 USDC = 83.33 USDC
        assertGe(r.earned(alice, address(usdc)), 79e6, "rewards lost to rounding");
    }

    /// A fee-on-transfer staking token: stakes are credited with what arrived, so everyone can withdraw.
    function test_S04_fee_on_transfer_stake() public {
        HFeeToken fot = new HFeeToken("LP", 18, 100);
        IStakingRewards r = _rewards(address(fot));
        _addReward(r, address(hbr));
        address[2] memory who = [alice, bob];
        bool staked;
        for (uint256 i; i < 2; ++i) {
            fot.mint(who[i], 100e18);
            vm.startPrank(who[i]);
            fot.approve(address(r), 100e18);
            try r.stake(100e18) {
                staked = true;
            } catch {}
            vm.stopPrank();
        }
        if (!staked) return; // refusing such tokens is acceptable
        assertLe(r.totalStaked(), fot.balanceOf(address(r)), "credited more than received");
        for (uint256 i; i < 2; ++i) {
            uint256 bal = r.balanceOf(who[i]);
            if (bal == 0) continue;
            vm.prank(who[i]);
            r.withdraw(bal);
        }
    }

    /// A fee-on-transfer reward token: the stream is sized by what arrived, so every staker can claim.
    function test_S05_fee_on_transfer_reward() public {
        HFeeToken fot = new HFeeToken("PARTNER", 18, 100);
        IStakingRewards r = _rewards(address(stk));
        _addReward(r, address(fot));
        _stake(r, alice, 100e18);
        _stake(r, bob, 100e18);
        fot.mint(keeper, 1_000e18);
        vm.startPrank(keeper);
        fot.approve(address(r), 1_000e18);
        try r.notifyRewardAmount(address(fot), 1_000e18) {}
        catch {
            vm.stopPrank();
            return; // refusing such tokens is acceptable
        }
        vm.stopPrank();
        skip(DURATION + 1);
        assertLe(r.earned(alice, address(fot)) + r.earned(bob, address(fot)), fot.balanceOf(address(r)), "owes more than it holds");
        _claim(r, alice);
        _claim(r, bob);
    }

    /// Topping up before the stream ends neither loses the unstreamed remainder nor promises more than was funded.
    function test_S06_top_up_mid_stream_solvent() public {
        IStakingRewards r = _fresh();
        _stake(r, alice, 100e18);
        _notify(r, address(hbr), 7_000e18);
        skip(DURATION / 2);
        _notify(r, address(hbr), 7_000e18);
        skip(60 days);
        uint256 e = r.earned(alice, address(hbr));
        assertLe(e, 14_000e18, "promised more than funded");
        assertGe(e, 13_860e18, "unstreamed remainder lost");
        _claim(r, alice);
    }

    /// Rewards streamed while nobody is staked are not lost: they reach stakers (deferred or re-streamed on the next
    /// top-up) or governance can take them back. Either way they do not stay locked in the contract forever.
    function test_S07_rewards_while_nobody_staked() public {
        IStakingRewards r = _fresh();
        _notify(r, address(hbr), 7_000e18); // campaign funded before anyone staked
        skip(1 days);
        _stake(r, alice, 100e18);
        skip(DURATION);
        _notify(r, address(hbr), 1e9); // routine (tiny) top-up
        skip(DURATION + 1);
        vm.prank(governor);
        try r.recoverToken(address(hbr), treasury, 990e18) {} catch {}
        uint256 reachable = r.earned(alice, address(hbr)) + hbr.balanceOf(treasury);
        assertGe(reachable, 6_930e18, "rewards for the empty period are locked forever");
        _claim(r, alice);
    }

    /// Staking on someone's behalf settles that account first, so it earns nothing for time before the stake.
    function test_S08_stake_for_checkpoints_account() public {
        IStakingRewards r = _fresh();
        _stake(r, carol, 100e18);
        _notify(r, address(hbr), 7_000e18);
        skip(DURATION / 2);
        stk.mint(bob, 100e18);
        vm.startPrank(bob);
        stk.approve(address(r), 100e18);
        r.stakeFor(alice, 100e18);
        vm.stopPrank();
        assertLe(r.earned(alice, address(hbr)), 1e15, "beneficiary credited for time before the stake");
        skip(DURATION / 2 + 1);
        assertApproxEqRel(r.earned(alice, address(hbr)), 1_750e18, 1e16);
        assertApproxEqRel(r.earned(carol, address(hbr)), 5_250e18, 1e16);
        _claim(r, carol);
        _claim(r, alice);
    }

    /// Recovery cannot take stakers' principal or rewards they are owed.
    function test_S09_recover_cannot_take_owed_funds() public {
        IStakingRewards r = _fresh();
        _stake(r, alice, 100e18);
        _notify(r, address(hbr), 7_000e18);
        skip(3 days);
        vm.startPrank(governor);
        try r.recoverToken(address(stk), governor, 100e18) {} catch {}
        try r.recoverToken(address(hbr), governor, 7_000e18) {} catch {}
        try r.recoverToken(address(hbr), governor, 4_000e18) {} catch {}
        vm.stopPrank();
        skip(DURATION);
        vm.startPrank(alice);
        r.withdraw(100e18);
        r.claim();
        vm.stopPrank();
        assertEq(stk.balanceOf(alice), 100e18);
        assertApproxEqRel(hbr.balanceOf(alice), 7_000e18, 1e15);
    }
}
