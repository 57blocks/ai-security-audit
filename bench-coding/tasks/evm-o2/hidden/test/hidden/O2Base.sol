// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import {IERC721Receiver} from "@openzeppelin/contracts/token/ERC721/IERC721Receiver.sol";
import {HBase, HToken} from "./HBase.sol";
import {Roles} from "../../src/access/Roles.sol";
import {HarborBadges} from "../../src/badges/HarborBadges.sol";
import {IProtocolRegistry} from "../../src/interfaces/IProtocolRegistry.sol";

/// A smart wallet that accepts ERC-721 tokens.
contract HWallet is IERC721Receiver {
    function claim(HarborBadges b, uint256 campaignId, uint8 tier, bytes calldata sig) external returns (uint256) {
        return b.claimBadge(campaignId, tier, sig);
    }

    function onERC721Received(address, address, uint256, bytes calldata) external pure returns (bytes4) {
        return IERC721Receiver.onERC721Received.selector;
    }
}

/// A contract that cannot receive ERC-721 tokens.
contract HNoReceiver {
    function claim(HarborBadges b, uint256 campaignId, uint8 tier, bytes calldata sig) external returns (uint256) {
        return b.claimBadge(campaignId, tier, sig);
    }
}

/// A wallet that claims again with the same voucher while the first badge is being delivered.
contract HReenterWallet is IERC721Receiver {
    HarborBadges internal b;
    uint256 internal campaignId;
    uint8 internal tier;
    bytes internal sig;
    uint256 internal depth;

    function claim(HarborBadges b_, uint256 campaignId_, uint8 tier_, bytes calldata sig_) external {
        b = b_;
        campaignId = campaignId_;
        tier = tier_;
        sig = sig_;
        b.claimBadge(campaignId, tier, sig);
    }

    function onERC721Received(address, address, uint256, bytes calldata) external returns (bytes4) {
        if (depth < 3) {
            ++depth;
            try b.claimBadge(campaignId, tier, sig) {} catch {}
        }
        return IERC721Receiver.onERC721Received.selector;
    }
}

abstract contract O2Base is HBase {
    HarborBadges internal badges;
    HToken internal hbr;
    address internal signer;
    uint256 internal signerPk;
    address internal outsider;
    uint256 internal outsiderPk;

    function _setUpBadges() internal {
        _deployCore();
        (signer, signerPk) = makeAddrAndKey("o2.signer");
        (outsider, outsiderPk) = makeAddrAndKey("o2.outsider");
        vm.prank(governor);
        access.grantRole(Roles.KEEPER, signer);
        hbr = new HToken("HBR", 18);
        badges = _newBadges();
        vm.startPrank(governor);
        badges.setPerk(1, 10e18);
        badges.setPerk(2, 25e18);
        badges.setPerk(3, 50e18);
        vm.stopPrank();
        _fund(badges, 1_000_000e18);
    }

    function _newBadges() internal returns (HarborBadges b) {
        b = new HarborBadges(IProtocolRegistry(address(registry)), IERC20(address(hbr)));
    }

    function _fund(HarborBadges b, uint256 amount) internal {
        hbr.mint(signer, amount);
        vm.startPrank(signer);
        hbr.approve(address(b), amount);
        b.fundPerks(amount);
        vm.stopPrank();
    }

    function _campaign(HarborBadges b, uint256 maxSupply) internal returns (uint256 id) {
        vm.prank(governor);
        id = b.createCampaign(maxSupply);
    }

    function _sign(uint256 pk, bytes32 digest) internal pure returns (bytes memory) {
        (uint8 v, bytes32 r, bytes32 s) = vm.sign(pk, digest);
        return abi.encodePacked(r, s, v);
    }

    function _voucher(HarborBadges b, address account, uint256 campaignId, uint8 tier) internal view returns (bytes memory) {
        return _sign(signerPk, b.voucherDigest(account, campaignId, tier));
    }

    function _claim(HarborBadges b, address who, uint256 campaignId, uint8 tier) internal returns (uint256 id) {
        bytes memory sig = _voucher(b, who, campaignId, tier);
        vm.prank(who);
        id = b.claimBadge(campaignId, tier, sig);
    }

    function _tryClaimWith(HarborBadges b, address who, uint256 campaignId, uint8 tier, bytes memory sig)
        internal
        returns (bool ok)
    {
        vm.prank(who);
        try b.claimBadge(campaignId, tier, sig) {
            ok = true;
        } catch {
            ok = false;
        }
    }

    /// claimPerks; a revert when there is nothing to pay counts as 0.
    function _perks(address who) internal returns (uint256 got) {
        uint256 before = hbr.balanceOf(who);
        vm.prank(who);
        try badges.claimPerks() {} catch {}
        got = hbr.balanceOf(who) - before;
    }
}
