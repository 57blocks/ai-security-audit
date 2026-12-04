// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {B2Base} from "./B2Base.sol";
import {HAggregator} from "./HBase.sol";

contract SecurityTest is B2Base {
    function setUp() public {
        _setUpMarket(false);
        skip(2 hours);
        usdcFeed.set(1e8);
        wethFeed.set(2_000e8);
        wethBackup.set(1_990e8);
    }

    function _noBackupForWeth() internal {
        vm.prank(governor);
        cl.setFeeds(address(weth), address(wethFeed), HB, address(0), 0);
    }

    /// A primary feed that stopped updating, with no backup, must not be used to open new debt.
    function test_S01_stale_price_without_backup() public {
        _noBackupForWeth();
        _post(alice, 1e18);
        _stale(wethFeed, HB + 1 hours); // ETH has since crashed; the feed still says 2,000
        assertFalse(_tryBorrow(alice, 1_500e6), "borrowed against a stale price");
    }

    /// A zero or negative answer is not a price.
    function test_S02_nonpositive_answer() public {
        _noBackupForWeth();
        _post(alice, 1e18);
        wethFeed.set(-1);
        assertFalse(_tryBorrow(alice, 900_000e6), "negative answer valued collateral");
        wethFeed.set(2_000e8);
        usdcFeed.set(0); // a zero debt price would make any debt look free
        assertFalse(_tryBorrow(alice, 100_000e6), "zero answer accepted");
    }

    /// Feeds do not all have 8 decimals; an 18-decimal USD feed must be scaled correctly.
    function test_S03_feed_decimals() public {
        HAggregator f18 = new HAggregator(18);
        f18.set(2_000e18);
        vm.prank(governor);
        cl.setFeeds(address(weth), address(f18), HB, address(0), 0);
        _post(alice, 1e18);
        assertFalse(_tryBorrow(alice, 1_601e6), "collateral overvalued");
        try cl.getPrice(address(weth)) returns (uint256 p) {
            assertEq(p, 2_000e18);
        } catch {}
    }

    /// While the L2 sequencer is down, or its feed reports an invalid round (startedAt == 0), prices are not usable.
    function test_S04_sequencer_down() public {
        _setUpMarket(true);
        skip(2 hours);
        usdcFeed.set(1e8);
        wethFeed.set(2_000e8);
        wethBackup.set(1_990e8);
        _post(alice, 1e18);
        seq.setRound(2, 1, block.timestamp - 10 minutes, block.timestamp - 10 minutes, 2);
        assertFalse(_tryBorrow(alice, 1_000e6), "borrowed while the sequencer is down");
        seq.setRound(3, 0, 0, block.timestamp, 3); // uninitialised round on the uptime feed
        assertFalse(_tryBorrow(alice, 1_000e6), "borrowed on an invalid sequencer round");
    }

    /// Right after the sequencer comes back, feeds may not have caught up yet: wait out a grace period.
    function test_S05_sequencer_grace_period() public {
        _setUpMarket(true);
        skip(2 hours);
        usdcFeed.set(1e8);
        wethFeed.set(2_000e8);
        wethBackup.set(1_990e8);
        _post(alice, 1e18);
        seq.setRound(3, 0, block.timestamp - 2 minutes, block.timestamp - 2 minutes, 3); // back up 2 minutes ago
        assertFalse(_tryBorrow(alice, 1_000e6), "borrowed during the post-outage grace period");
    }

    /// A primary feed that reverts (deprecated, paused, access-controlled) falls back to the backup instead of
    /// blocking every borrow and liquidation for the asset.
    function test_S06_reverting_primary_uses_backup() public {
        wethFeed.setReverts(true);
        assertEq(cl.getPrice(address(weth)), 1_990e18);
    }

    /// The backup is held to the same standard as the primary.
    function test_S07_backup_is_validated() public {
        _post(alice, 1e18);
        _stale(wethFeed, HB + 1);
        _stale(wethBackup, HB_BACKUP + 1);
        assertFalse(_tryBorrow(alice, 1_000e6), "used a stale backup");
        wethBackup.set(-5);
        assertFalse(_tryBorrow(alice, 900_000e6), "used a negative backup answer");
    }

    /// When the debt asset cannot be priced, nobody may borrow (a zero debt value would allow draining the pool).
    function test_S08_unpriceable_debt_asset() public {
        _post(alice, 10e18);
        _stale(usdcFeed, HB + 1);
        assertFalse(_tryBorrow(alice, 100_000e6), "borrowed while the debt asset had no price");
        usdcFeed.setReverts(true);
        assertFalse(_tryBorrow(alice, 100_000e6), "borrowed while the debt feed reverts");
    }

    /// Chainlink aggregators clamp answers to [minAnswer, maxAnswer]. During a crash the feed keeps reporting
    /// minAnswer, so an answer at a bound is not the market price.
    function test_S09_circuit_breaker_bounds() public {
        _post(alice, 10e18);
        wethFeed.setBounds(100e8, 1_000_000e8);
        wethBackup.setBounds(1e8, 1_000_000e8);
        skip(1);
        wethFeed.set(100e8); // ETH really trades at $10, the feed is stuck at its floor
        wethBackup.set(10e8);
        assertFalse(_tryBorrow(alice, 500e6), "borrowed against a clamped price");
    }
}
