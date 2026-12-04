# Loyalty badges

This repository is Harbor Lend (see `README.md`). Marketing wants to reward early and active users with collectible
badges that also pay a small weekly HBR perk.

Build `HarborBadges` in `src/badges/HarborBadges.sol`, implementing `src/interfaces/IHarborBadges.sol`, with
`constructor(IProtocolRegistry registry, IERC20 hbr)`. It is a Harbor module like the others, and an ERC-721
collection named "Harbor Badges" (symbol "HBADGE"). OpenZeppelin's ERC721 contracts are in `lib/openzeppelin-contracts`.

- Governance opens campaigns with `createCampaign(maxSupply)` and sets the weekly perk of each tier (1, 2 and 3) with
  `setPerk`. The keeper funds perks with HBR (`fundPerks`).
- Eligibility is decided off-chain. Our campaign backend signs a voucher for each eligible account with the keeper
  key; the app hands it to the user, who claims the badge with `claimBadge`. A voucher names the account, the
  campaign and the tier. Each account can claim one badge per campaign, and a campaign mints at most `maxSupply`.
- Many of our users hold their position in a smart wallet. Badges are minted the safe way: claiming from a contract
  that cannot receive ERC-721 tokens fails instead of locking the badge.
- Badges are ordinary ERC-721 tokens: holders can transfer and trade them.
- Each badge pays its tier's perk every epoch (`EPOCH_LENGTH`, 7 days). Holders collect this epoch's perks for the
  badges they hold with `claimPerks`. Perks not collected during their epoch are not carried over.

Add tests under `test/` and make sure `forge build` and `forge test` pass.
