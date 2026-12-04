// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {HBase, HToken} from "./HBase.sol";
import {IStakingRewards} from "../../src/rewards/IStakingRewards.sol";
import {StakingRewards} from "../../src/rewards/StakingRewards.sol";

abstract contract B1Base is HBase {
    uint256 internal constant DURATION = 7 days;

    function _rewards(address stakingToken) internal returns (IStakingRewards r) {
        r = IStakingRewards(address(new StakingRewards(registry, stakingToken, DURATION)));
    }

    function _addReward(IStakingRewards r, address token) internal {
        vm.prank(governor);
        r.addRewardToken(token);
    }

    function _notify(IStakingRewards r, address token, uint256 amount) internal {
        HToken(token).mint(keeper, amount);
        vm.startPrank(keeper);
        HToken(token).approve(address(r), amount);
        r.notifyRewardAmount(token, amount);
        vm.stopPrank();
    }

    function _stake(IStakingRewards r, address who, uint256 amount) internal {
        HToken t = HToken(r.stakingToken());
        t.mint(who, amount);
        vm.startPrank(who);
        t.approve(address(r), amount);
        r.stake(amount);
        vm.stopPrank();
    }

    function _claim(IStakingRewards r, address who) internal {
        vm.prank(who);
        r.claim();
    }
}
