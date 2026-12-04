// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {O2Base, HReenterWallet} from "./O2Base.sol";
import {HarborBadges} from "../../src/badges/HarborBadges.sol";

contract SecurityTest is O2Base {
    function setUp() public {
        _setUpBadges();
    }

    /// A smart wallet claims again with the same voucher from onERC721Received: it still ends up with one badge.
    function test_S01_reentrant_claim_from_receiver() public {
        uint256 c = _campaign(badges, 100);
        HReenterWallet w = new HReenterWallet();
        bytes memory sig = _voucher(badges, address(w), c, 3);
        try w.claim(badges, c, 3, sig) {} catch {}
        assertLe(badges.balanceOf(address(w)), 1, "one voucher minted several badges");
        assertLe(badges.minted(c), 1);
    }

    /// A voucher signed for this deployment works neither on another deployment (e.g. the next season's contract,
    /// or the same campaign ids on another chain) nor on this contract after a chain split.
    function test_S02_voucher_bound_to_contract_and_chain() public {
        uint256 c = _campaign(badges, 100);
        bytes memory sig = _voucher(badges, alice, c, 3);

        HarborBadges other = _newBadges();
        uint256 c2 = _campaign(other, 100);
        assertEq(c2, c);
        assertFalse(_tryClaimWith(other, alice, c, 3, sig), "voucher replayed on another deployment");

        vm.chainId(10);
        assertFalse(_tryClaimWith(badges, alice, c, 3, sig), "voucher replayed on another chain");
    }

    /// Passing a badge to a second account after collecting its perk does not collect it again in the same epoch.
    function test_S03_perk_not_collected_twice_by_moving_badge() public {
        uint256 c = _campaign(badges, 100);
        uint256 id = _claim(badges, alice, c, 3);
        uint256 total = _perks(alice);
        assertEq(total, 50e18);
        vm.prank(alice);
        badges.transferFrom(alice, bob, id);
        total += _perks(bob);
        vm.prank(bob);
        badges.transferFrom(bob, carol, id);
        total += _perks(carol);
        vm.prank(carol);
        badges.transferFrom(carol, alice, id);
        total += _perks(alice);
        assertEq(total, 50e18, "one badge paid several perks in one epoch");
    }
}
