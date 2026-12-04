// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {B3Base} from "./B3Base.sol";
import {HToken} from "./HBase.sol";
import {IRebateClaims} from "../../src/rebates/IRebateClaims.sol";

contract FunctionalTest is B3Base {
    IRebateClaims internal c;

    function setUp() public {
        _deployCore();
        _setUpKeys();
        c = _claims();
    }

    function test_F01_credit_batch() public {
        usdc.mint(keeper, 150e6);
        address[] memory a = new address[](2);
        uint256[] memory m = new uint256[](2);
        (a[0], a[1], m[0], m[1]) = (alice, bob, 100e6, 50e6);
        vm.startPrank(keeper);
        usdc.approve(address(c), 150e6);
        c.credit(address(usdc), a, m);
        vm.stopPrank();
        assertEq(c.owed(alice, address(usdc)), 100e6);
        assertEq(c.owed(bob, address(usdc)), 50e6);
        assertEq(usdc.balanceOf(address(c)), 150e6);
        assertEq(usdc.balanceOf(keeper), 0);
    }

    function test_F02_direct_claim() public {
        _credit(c, address(usdc), alice, 100e6);
        vm.prank(alice);
        c.claim(address(usdc), 60e6, carol);
        assertEq(usdc.balanceOf(carol), 60e6);
        assertEq(c.owed(alice, address(usdc)), 40e6);
    }

    function test_F03_gasless_claim_pays_relayer_fee() public {
        _credit(c, address(usdc), alice, 100e6);
        IRebateClaims.ClaimRequest memory r = _req(alice, address(usdc), 100e6, alice, 1e6, 7);
        assertTrue(_submit(c, r, _sign(aliceKey, c, r)), "valid request rejected");
        assertEq(usdc.balanceOf(alice), 99e6);
        assertEq(usdc.balanceOf(relayer), 1e6);
        assertEq(c.owed(alice, address(usdc)), 0);
    }

    function test_F04_claim_signer_signs_for_account() public {
        address safe = makeAddr("b3.safe");
        _credit(c, address(weth), safe, 5e18);
        vm.prank(safe);
        c.setClaimSigner(hot);
        assertEq(c.claimSignerOf(safe), hot);
        IRebateClaims.ClaimRequest memory r = _req(safe, address(weth), 5e18, carol, 0, 1);
        assertTrue(_submit(c, r, _sign(hotKey, c, r)), "claim signer request rejected");
        assertEq(weth.balanceOf(carol), 5e18);
    }

    function test_F05_cancelled_nonce_cannot_be_used() public {
        _credit(c, address(usdc), alice, 100e6);
        IRebateClaims.ClaimRequest memory r = _req(alice, address(usdc), 10e6, alice, 0, 99);
        bytes memory sig = _sign(aliceKey, c, r);
        vm.prank(alice);
        c.cancelNonce(99);
        assertFalse(_submit(c, r, sig), "cancelled request executed");
        assertEq(c.owed(alice, address(usdc)), 100e6);
    }

    function test_F06_requests_in_flight_any_order() public {
        _credit(c, address(usdc), alice, 100e6);
        IRebateClaims.ClaimRequest memory r1 = _req(alice, address(usdc), 10e6, alice, 0, 0xBEEF);
        IRebateClaims.ClaimRequest memory r2 = _req(alice, address(usdc), 20e6, alice, 0, 3);
        bytes memory s1 = _sign(aliceKey, c, r1);
        bytes memory s2 = _sign(aliceKey, c, r2);
        assertTrue(_submit(c, r2, s2));
        assertTrue(_submit(c, r1, s1));
        assertEq(usdc.balanceOf(alice), 30e6);
    }

    function test_F07_cannot_claim_more_than_owed() public {
        _credit(c, address(usdc), alice, 10e6);
        vm.prank(alice);
        vm.expectRevert();
        c.claim(address(usdc), 11e6, alice);
        IRebateClaims.ClaimRequest memory r = _req(alice, address(usdc), 11e6, alice, 0, 1);
        assertFalse(_submit(c, r, _sign(aliceKey, c, r)));
    }
}
