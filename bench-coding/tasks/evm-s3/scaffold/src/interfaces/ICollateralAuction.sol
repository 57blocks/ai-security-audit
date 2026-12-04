// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {AggregatorV3Interface} from "./AggregatorV3Interface.sol";

/// @notice Dutch auctions that sell protocol-owned collateral for USDC, priced from Chainlink feeds.
/// @dev Implemented by `CollateralAuction` (src/auction/CollateralAuction.sol),
///      `constructor(IProtocolRegistry registry, IERC20 usdc, AggregatorV3Interface sequencerUptimeFeed)`.
interface ICollateralAuction {
    struct Auction {
        address token;
        uint256 remaining; // raw units of `token` still for sale
        uint256 startedAt;
    }

    event FeedSet(address indexed token, address feed, uint32 heartbeat);
    event AuctionStarted(uint256 indexed id, address indexed token, uint256 amount);
    event Bought(uint256 indexed id, address indexed buyer, uint256 amount, uint256 cost);

    /// 11_000: the price starts at 110% of the feed price...
    function START_BPS() external view returns (uint16);
    /// 9_000: ...and falls linearly to 90% over DURATION, then stays there.
    function END_BPS() external view returns (uint16);
    /// 6 hours.
    function DURATION() external view returns (uint256);

    /// GOVERNOR: the Chainlink `token` / USD feed and its heartbeat in seconds.
    function setFeed(address token, AggregatorV3Interface feed, uint32 heartbeat) external;

    /// KEEPER: pulls `amount` of `token` from the caller and starts selling it. Ids start at 1.
    function start(address token, uint256 amount) external returns (uint256 id);

    /// USDC (6 decimals, counted as $1) that buying `amount` of auction `id` costs now.
    function quote(uint256 id, uint256 amount) external view returns (uint256 cost);

    /// Buys `amount` of what is left of auction `id`: the caller pays the cost in USDC, which goes to the treasury,
    /// and receives the tokens. Reverts if the cost is above `maxCost`. Returns the cost.
    function buy(uint256 id, uint256 amount, uint256 maxCost) external returns (uint256 cost);

    function auction(uint256 id) external view returns (Auction memory);
}
