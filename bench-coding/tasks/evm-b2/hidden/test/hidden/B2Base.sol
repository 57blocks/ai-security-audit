// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {HBase, HAggregator} from "./HBase.sol";
import {LendingPool} from "../../src/pool/LendingPool.sol";
import {IChainlinkPriceOracle} from "../../src/oracle/IChainlinkPriceOracle.sol";
import {ChainlinkPriceOracle} from "../../src/oracle/ChainlinkPriceOracle.sol";

abstract contract B2Base is HBase {
    uint32 internal constant HB = 1 hours; // heartbeat used for every primary feed
    uint32 internal constant HB_BACKUP = 1 days;

    IChainlinkPriceOracle internal cl;
    HAggregator internal usdcFeed;
    HAggregator internal wethFeed;
    HAggregator internal wethBackup;
    HAggregator internal seq;

    /// Pool on USDC with WETH collateral (LTV 80%), 1M USDC of liquidity, priced by a fresh ChainlinkPriceOracle.
    function _setUpMarket(bool l2) internal {
        _deployCore();
        seq = new HAggregator(0);
        seq.setRound(1, 0, block.timestamp - 30 days, block.timestamp - 30 days, 1); // up for a month
        cl = IChainlinkPriceOracle(address(new ChainlinkPriceOracle(registry, l2 ? address(seq) : address(0))));
        usdcFeed = new HAggregator(8);
        usdcFeed.set(1e8);
        wethFeed = new HAggregator(8);
        wethFeed.set(2_000e8);
        wethBackup = new HAggregator(8);
        wethBackup.set(1_990e8);

        pool = _deployPool(address(usdc));
        vm.startPrank(governor);
        cl.setFeeds(address(usdc), address(usdcFeed), HB, address(0), 0);
        cl.setFeeds(address(weth), address(wethFeed), HB, address(wethBackup), HB_BACKUP);
        registry.setOracle(address(cl));
        pool.setCollateral(address(weth), 8_000, 8_500, 500, 1_000_000e18);
        vm.stopPrank();

        usdc.mint(carol, 1_000_000e6);
        vm.startPrank(carol);
        usdc.approve(address(pool), type(uint256).max);
        pool.deposit(1_000_000e6, carol);
        vm.stopPrank();
    }

    function _post(address who, uint256 wethAmount) internal {
        weth.mint(who, wethAmount);
        vm.startPrank(who);
        weth.approve(address(pool), wethAmount);
        pool.depositCollateral(address(weth), wethAmount, who);
        vm.stopPrank();
    }

    /// True if `who` managed to borrow `amount` (any revert counts as refused).
    function _tryBorrow(address who, uint256 amount) internal returns (bool ok) {
        vm.prank(who);
        try pool.borrow(amount, who) {
            ok = true;
        } catch {}
    }

    function _stale(HAggregator f, uint256 age) internal {
        f.setRound(f.roundId(), f.answer(), block.timestamp - age, block.timestamp - age, f.roundId());
    }
}
