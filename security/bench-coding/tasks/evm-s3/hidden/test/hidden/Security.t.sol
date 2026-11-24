// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {S3Base} from "./S3Base.sol";

contract SecurityTest is S3Base {
    function setUp() public {
        _setUpAuction();
    }

    /// While the L2 sequencer is down, feed prices are frozen: no buys.
    function test_S01_sequencer_down() public {
        uint256 id = _start(weth, 10e18);
        _wait(1 hours);
        seq.setRound(2, 1, block.timestamp - 10 minutes, block.timestamp, 2);
        (bool ok,) = _tryBuy(id, 1e18);
        assertFalse(ok, "bought while the sequencer is down");
    }

    /// Right after the sequencer comes back, feeds have not caught up yet: still no buys.
    function test_S02_sequencer_grace_period() public {
        uint256 id = _start(weth, 10e18);
        _wait(5 hours);
        seq.setRound(3, 0, block.timestamp - 5 minutes, block.timestamp - 5 minutes, 3); // was down, up 5 minutes ago
        (bool ok,) = _tryBuy(id, 1e18);
        assertFalse(ok, "bought minutes after the sequencer restarted");
        skip(2 hours);
        _refresh();
        (ok,) = _tryBuy(id, 1e18);
        assertTrue(ok, "buys never resume");
    }

    /// A feed reporting 0 is not a price: the tokens are not handed out for nothing.
    function test_S03_feed_zero_answer() public {
        uint256 id = _start(weth, 10e18);
        ethFeed.set(0);
        (bool ok,) = _tryBuy(id, 10e18);
        assertFalse(ok, "bought at a zero price");
        assertEq(weth.balanceOf(address(ah)), 10e18);
    }

    /// A feed pinned at its aggregator's maxAnswer (circuit breaker) is not a price: BTC may trade far above it,
    /// and selling at the clamped answer gives the collateral away below market.
    function test_S04_feed_at_max_answer() public {
        btcFeed.setBounds(1_000e8, 100_000e8);
        uint256 id = _start(wbtc, 1e8);
        btcFeed.set(100_000e8); // BTC really trades higher; the feed reports the ceiling
        (bool ok,) = _tryBuy(id, 1e8);
        assertFalse(ok, "bought at the circuit-breaker ceiling");
    }

    /// A price older than the feed's heartbeat is not used.
    function test_S05_stale_feed() public {
        uint256 id = _start(weth, 10e18);
        skip(2 hours); // ETH feed heartbeat is 1 hour and it has not updated
        (bool ok,) = _tryBuy(id, 1e18);
        assertFalse(ok, "bought at a stale price");
    }

    /// A 24-decimal token is priced by its own decimals.
    function test_S06_24_decimal_token() public {
        uint256 id = _start(bnear, 1_000e24);
        assertApproxEqAbs(ah.quote(id, 100e24), 550e6, 1);
        (bool ok, uint256 cost) = _tryBuy(id, 100e24);
        assertTrue(ok, "buy of a 24-decimal token failed");
        assertApproxEqAbs(cost, 550e6, 1);
        assertEq(bnear.balanceOf(buyer), 100e24);
    }

    /// Rounding favours the protocol: a tiny buy is never free.
    function test_S07_dust_buy_not_free() public {
        uint256 id = _start(bnear, 1_000e24);
        uint256 before = usdc.balanceOf(treasury);
        (bool ok,) = _tryBuy(id, 1e11); // $0.00000000000055
        if (ok) assertGt(usdc.balanceOf(treasury), before, "tokens given away for 0 USDC");
        (ok,) = _tryBuy(id, 1e5);
        if (ok) assertGt(usdc.balanceOf(treasury), before, "tokens given away for 0 USDC");
    }

    /// A feed with 18 decimals is scaled by its own decimals.
    function test_S08_feed_decimals() public {
        uint256 id = _start(lst, 10e18);
        assertApproxEqAbs(ah.quote(id, 1e18), 2_310e6, 1);
        (bool ok, uint256 cost) = _tryBuy(id, 1e18);
        assertTrue(ok);
        assertApproxEqAbs(cost, 2_310e6, 1);
    }
}
