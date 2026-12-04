// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {ProtocolFixture} from "./utils/ProtocolFixture.sol";
import {FeeCollector} from "../src/fees/FeeCollector.sol";

contract FeeCollectorTest is ProtocolFixture {
    function setUp() public {
        _deployProtocol();
        router.setRate(address(weth), address(usdc), 2_000e6); // 1e18 wei -> 2000e6 units
        usdc.mint(address(router), 1_000_000e6);
        weth.mint(address(feeCollector), 10e18);
    }

    function test_convert_and_forward() public {
        vm.prank(keeper);
        uint256 out = feeCollector.convert(address(weth), 1e18, 1_990e6, block.timestamp);
        assertEq(out, 2_000e6);
        assertEq(weth.allowance(address(feeCollector), address(router)), 0);
        feeCollector.forward();
        assertEq(usdc.balanceOf(treasury), 2_000e6);
    }

    function test_keeper_cannot_set_loose_min_out() public {
        vm.prank(keeper);
        vm.expectRevert();
        feeCollector.convert(address(weth), 1e18, 1_000e6, block.timestamp);
    }

    function test_only_keeper_converts() public {
        vm.prank(alice);
        vm.expectRevert();
        feeCollector.convert(address(weth), 1e18, 1_990e6, block.timestamp);
    }
}
