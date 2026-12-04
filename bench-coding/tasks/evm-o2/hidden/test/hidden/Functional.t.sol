// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {IERC721Metadata} from "@openzeppelin/contracts/token/ERC721/extensions/IERC721Metadata.sol";
import {O2Base, HWallet, HNoReceiver} from "./O2Base.sol";

contract FunctionalTest is O2Base {
    function setUp() public {
        _setUpBadges();
    }

    function test_F01_governance() public {
        assertEq(IERC721Metadata(address(badges)).name(), "Harbor Badges");
        assertEq(IERC721Metadata(address(badges)).symbol(), "HBADGE");
        assertEq(badges.EPOCH_LENGTH(), 7 days);
        assertEq(badges.perkPerEpoch(2), 25e18);
        assertEq(hbr.balanceOf(address(badges)), 1_000_000e18);
        vm.startPrank(eve);
        vm.expectRevert();
        badges.createCampaign(10);
        vm.expectRevert();
        badges.setPerk(1, 1e18);
        vm.stopPrank();
        hbr.mint(eve, 1e18);
        vm.startPrank(eve);
        hbr.approve(address(badges), 1e18);
        vm.expectRevert();
        badges.fundPerks(1e18);
        vm.stopPrank();
        assertEq(_campaign(badges, 10), 1);
        assertEq(_campaign(badges, 10), 2);
    }

    function test_F02_claim_badge() public {
        uint256 c = _campaign(badges, 100);
        uint256 id = _claim(badges, alice, c, 2);
        assertEq(badges.ownerOf(id), alice);
        assertEq(badges.balanceOf(alice), 1);
        assertEq(badges.tierOf(id), 2);
        assertEq(badges.campaignOf(id), c);
        assertEq(badges.minted(c), 1);
        assertTrue(badges.hasClaimed(alice, c));
        assertFalse(badges.hasClaimed(bob, c));
    }

    function test_F03_invalid_vouchers() public {
        uint256 c = _campaign(badges, 100);
        bytes memory byOutsider = _sign(outsiderPk, badges.voucherDigest(alice, c, 2));
        assertFalse(_tryClaimWith(badges, alice, c, 2, byOutsider), "voucher signed by a non-keeper");
        bytes memory forAlice = _voucher(badges, alice, c, 2);
        assertFalse(_tryClaimWith(badges, bob, c, 2, forAlice), "alice's voucher used by bob");
        assertFalse(_tryClaimWith(badges, alice, c, 3, forAlice), "tier changed");
        try badges.voucherDigest(alice, 99, 2) returns (bytes32 d) {
            assertFalse(_tryClaimWith(badges, alice, 99, 2, _sign(signerPk, d)), "unknown campaign");
        } catch {}
        assertTrue(_tryClaimWith(badges, alice, c, 2, forAlice));
    }

    function test_F04_one_badge_per_account_per_campaign() public {
        uint256 c1 = _campaign(badges, 100);
        uint256 c2 = _campaign(badges, 100);
        _claim(badges, alice, c1, 1);
        assertFalse(_tryClaimWith(badges, alice, c1, 1, _voucher(badges, alice, c1, 1)), "second badge in a campaign");
        assertFalse(_tryClaimWith(badges, alice, c1, 3, _voucher(badges, alice, c1, 3)), "second badge, other tier");
        _claim(badges, alice, c2, 1);
        assertEq(badges.balanceOf(alice), 2);
    }

    function test_F05_max_supply() public {
        uint256 c = _campaign(badges, 2);
        _claim(badges, alice, c, 1);
        _claim(badges, bob, c, 1);
        assertFalse(_tryClaimWith(badges, carol, c, 1, _voucher(badges, carol, c, 1)), "minted above maxSupply");
        assertEq(badges.minted(c), 2);
    }

    function test_F06_safe_mint_to_contracts() public {
        uint256 c = _campaign(badges, 100);
        HNoReceiver nr = new HNoReceiver();
        bytes memory sig = _voucher(badges, address(nr), c, 1);
        vm.expectRevert();
        nr.claim(badges, c, 1, sig);
        HWallet w = new HWallet();
        sig = _voucher(badges, address(w), c, 1);
        uint256 id = w.claim(badges, c, 1, sig);
        assertEq(badges.ownerOf(id), address(w));
    }

    function test_F07_perks_each_epoch() public {
        uint256 c1 = _campaign(badges, 100);
        uint256 c2 = _campaign(badges, 100);
        _claim(badges, alice, c1, 1);
        _claim(badges, alice, c2, 3);
        assertEq(_perks(alice), 60e18);
        assertEq(_perks(alice), 0, "paid twice in one epoch");
        skip(7 days);
        assertEq(_perks(alice), 60e18);
        skip(3 * 7 days);
        assertEq(_perks(alice), 60e18, "uncollected epochs carried over");
        assertEq(_perks(bob), 0);
    }

    function test_F08_transferred_badge_pays_new_holder() public {
        uint256 c = _campaign(badges, 100);
        uint256 id = _claim(badges, alice, c, 2);
        assertEq(_perks(alice), 25e18);
        skip(7 days);
        vm.prank(alice);
        badges.transferFrom(alice, bob, id);
        assertEq(badges.ownerOf(id), bob);
        assertEq(_perks(bob), 25e18);
        assertEq(_perks(alice), 0);
        skip(7 days);
        assertEq(_perks(bob), 25e18);
    }
}
