// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {ProtocolFixture} from "./utils/ProtocolFixture.sol";
import {ManualPriceOracle} from "../src/oracle/ManualPriceOracle.sol";
import {IPriceOracle} from "../src/interfaces/IPriceOracle.sol";

contract RegistryTest is ProtocolFixture {
    function setUp() public {
        _deployProtocol();
    }

    function test_modules_registered() public view {
        assertEq(registry.moduleOf(keccak256("harbor.module.lending-pool")), address(pool));
        assertTrue(registry.isModule(address(feeCollector)));
        assertEq(registry.moduleKeys().length, 2);
    }

    function test_only_governor_sets_addresses() public {
        vm.prank(alice);
        vm.expectRevert();
        registry.setOracle(alice);
        vm.prank(alice);
        vm.expectRevert();
        registry.registerModule(keccak256("x"), alice);
    }

    function test_manual_oracle_goes_stale() public {
        skip(1 days + 1);
        vm.expectRevert(abi.encodeWithSelector(IPriceOracle.PriceUnavailable.selector, address(weth)));
        oracle.getPrice(address(weth));
    }

    function test_manual_oracle_only_keeper() public {
        vm.prank(alice);
        vm.expectRevert();
        oracle.setPrice(address(weth), 1);
    }
}
