// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {IPriceOracle} from "../interfaces/IPriceOracle.sol";

/// @notice IPriceOracle backed by Chainlink feeds, with an optional backup feed per asset.
/// @dev Implemented by `ChainlinkPriceOracle` in src/oracle/ChainlinkPriceOracle.sol with
///      `constructor(IProtocolRegistry registry, address sequencerUptimeFeed)`.
interface IChainlinkPriceOracle is IPriceOracle {
    struct FeedConfig {
        address primary;
        uint32 primaryHeartbeat; // seconds
        address backup; // address(0) when the asset has no backup feed
        uint32 backupHeartbeat; // seconds
    }

    event FeedsSet(address indexed asset, address primary, uint32 primaryHeartbeat, address backup, uint32 backupHeartbeat);

    /// Chainlink L2 sequencer uptime feed, or address(0) on L1.
    function sequencerUptimeFeed() external view returns (address);

    /// Governance: configures the feeds for `asset`.
    function setFeeds(address asset, address primary, uint32 primaryHeartbeat, address backup, uint32 backupHeartbeat)
        external;

    function feedsOf(address asset) external view returns (FeedConfig memory);
}
