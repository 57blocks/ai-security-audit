// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {B2Base} from "./B2Base.sol";
import {HAggregator} from "./HBase.sol";
import {IChainlinkPriceOracle} from "../../src/oracle/IChainlinkPriceOracle.sol";

contract FunctionalTest is B2Base {
    function setUp() public {
        _setUpMarket(false);
    }

    function test_F01_config_views() public view {
        assertEq(cl.sequencerUptimeFeed(), address(0));
        IChainlinkPriceOracle.FeedConfig memory c = cl.feedsOf(address(weth));
        assertEq(c.primary, address(wethFeed));
        assertEq(c.primaryHeartbeat, HB);
        assertEq(c.backup, address(wethBackup));
        assertEq(c.backupHeartbeat, HB_BACKUP);
    }

    function test_F02_price_in_wad() public view {
        assertEq(cl.getPrice(address(weth)), 2_000e18);
        assertEq(cl.getPrice(address(usdc)), 1e18);
    }

    function test_F03_pool_borrows_against_feed_prices() public {
        _post(alice, 1e18); // $2,000 at 80% LTV
        assertTrue(_tryBorrow(alice, 1_600e6), "borrow within limit refused");
        assertFalse(_tryBorrow(alice, 1e6), "borrow above limit allowed");
    }

    function test_F04_backup_when_primary_is_old() public {
        skip(2 hours);
        wethBackup.set(1_990e8);
        _stale(wethFeed, HB + 1);
        usdcFeed.set(1e8);
        assertEq(cl.getPrice(address(weth)), 1_990e18);
    }

    function test_F05_primary_preferred_when_fresh() public {
        skip(10 minutes);
        wethFeed.set(2_100e8);
        wethBackup.set(1_900e8);
        assertEq(cl.getPrice(address(weth)), 2_100e18);
    }

    function test_F06_update_within_heartbeat_is_fine() public {
        skip(2 hours);
        _stale(wethFeed, HB - 60);
        _stale(wethBackup, 3 days); // backup unusable, so the answer must come from the primary
        assertEq(cl.getPrice(address(weth)), 2_000e18);
    }

    function test_F07_l2_with_sequencer_up() public {
        _setUpMarket(true);
        assertEq(cl.sequencerUptimeFeed(), address(seq));
        assertEq(cl.getPrice(address(weth)), 2_000e18);
        _post(alice, 1e18);
        assertTrue(_tryBorrow(alice, 1_500e6));
    }

    function test_F08_price_updates_flow_through() public {
        skip(5 minutes);
        wethFeed.set(3_000e8);
        assertEq(cl.getPrice(address(weth)), 3_000e18);
        _post(alice, 1e18);
        assertTrue(_tryBorrow(alice, 2_400e6));
    }
}
