// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {IERC721} from "@openzeppelin/contracts/token/ERC721/IERC721.sol";

/// @notice Harbor loyalty badges: ERC-721 tokens ("Harbor Badges", "HBADGE") earned in campaigns and claimed with a
///         voucher signed by the campaign backend. Each badge pays its holder an HBR perk every epoch.
/// @dev Implemented by `HarborBadges` (src/badges/HarborBadges.sol), `constructor(IProtocolRegistry registry, IERC20 hbr)`.
interface IHarborBadges is IERC721 {
    event CampaignCreated(uint256 indexed campaignId, uint256 maxSupply);
    event PerkSet(uint8 indexed tier, uint256 amountPerEpoch);
    event PerksFunded(uint256 amount);
    event BadgeClaimed(address indexed account, uint256 indexed campaignId, uint8 tier, uint256 tokenId);
    event PerksClaimed(address indexed account, uint256 epoch, uint256 amount);

    /// 7 days.
    function EPOCH_LENGTH() external view returns (uint256);

    /// GOVERNOR: opens a campaign with at most `maxSupply` badges. Ids are 1, 2, 3, ...
    function createCampaign(uint256 maxSupply) external returns (uint256 campaignId);

    /// GOVERNOR: HBR paid per epoch for each badge of `tier` (1, 2 or 3).
    function setPerk(uint8 tier, uint256 amountPerEpoch) external;

    /// KEEPER: pulls `amount` HBR from the caller to pay perks with.
    function fundPerks(uint256 amount) external;

    /// The exact 32-byte hash the backend signs for a voucher letting `account` claim a badge of `tier` in
    /// `campaignId`. `claimBadge` checks the signature against this hash as is (no further prefixing).
    function voucherDigest(address account, uint256 campaignId, uint8 tier) external view returns (bytes32);

    /// Mints the caller a badge of `tier` in `campaignId`. `signature` (65 bytes, r || s || v) must be by an address
    /// holding KEEPER over `voucherDigest(msg.sender, campaignId, tier)`. Returns the new token id.
    function claimBadge(uint256 campaignId, uint8 tier, bytes calldata signature) external returns (uint256 tokenId);

    /// Pays the caller this epoch's perks for the badges they hold. Returns the HBR paid.
    function claimPerks() external returns (uint256 paid);

    /// Number of the current epoch (increases by one every EPOCH_LENGTH).
    function currentEpoch() external view returns (uint256);

    function tierOf(uint256 tokenId) external view returns (uint8);
    function campaignOf(uint256 tokenId) external view returns (uint256);
    function minted(uint256 campaignId) external view returns (uint256);
    function hasClaimed(address account, uint256 campaignId) external view returns (bool);
    function perkPerEpoch(uint8 tier) external view returns (uint256);
}
