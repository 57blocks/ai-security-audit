// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import {HBase, HToken} from "./HBase.sol";
import {RevenueShare} from "../../src/revenue/RevenueShare.sol";
import {IProtocolRegistry} from "../../src/interfaces/IProtocolRegistry.sol";

abstract contract S1Base is HBase {
    RevenueShare internal rs;
    HToken internal hbr; // 18 decimals, 1B supply (like src/token/HarborToken.sol)

    function _setUpShare() internal {
        _deployCore();
        hbr = new HToken("HBR", 18);
        rs = new RevenueShare(IProtocolRegistry(address(registry)), IERC20(address(hbr)), IERC20(address(usdc)));
        vm.prank(governor);
        registry.registerModule(keccak256("harbor.module.revenue-share"), address(rs));
    }

    function _stake(address who, uint256 amount) internal {
        hbr.mint(who, amount);
        vm.startPrank(who);
        hbr.approve(address(rs), amount);
        rs.stake(amount);
        vm.stopPrank();
    }

    function _add(uint256 amount) internal {
        usdc.mint(keeper, amount);
        vm.startPrank(keeper);
        usdc.approve(address(rs), amount);
        rs.addRevenue(amount);
        vm.stopPrank();
    }

    function _claim(address who) internal returns (uint256 got) {
        uint256 before = usdc.balanceOf(who);
        vm.prank(who);
        rs.claim();
        got = usdc.balanceOf(who) - before;
    }
}
