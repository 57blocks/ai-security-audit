// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import {HBase, HToken, HAggregator} from "./HBase.sol";
import {CollateralAuction} from "../../src/auction/CollateralAuction.sol";
import {ICollateralAuction} from "../../src/interfaces/ICollateralAuction.sol";
import {AggregatorV3Interface} from "../../src/interfaces/AggregatorV3Interface.sol";
import {IProtocolRegistry} from "../../src/interfaces/IProtocolRegistry.sol";

abstract contract S3Base is HBase {
    CollateralAuction internal ah;
    HAggregator internal seq; // answer 0 = up, 1 = down; startedAt = when that status began
    HAggregator internal ethFeed; // 8 decimals
    HAggregator internal btcFeed; // 8 decimals
    HAggregator internal nearFeed; // 8 decimals
    HAggregator internal lstFeed; // 18 decimals
    HToken internal bnear; // 24 decimals (bridged)
    HToken internal lst; // 18 decimals, priced by an 18-decimal feed

    address internal buyer = makeAddr("s3.buyer");

    function _setUpAuction() internal {
        _deployCore();
        bnear = new HToken("bNEAR", 24);
        lst = new HToken("LST", 18);
        seq = new HAggregator(0);
        seq.setRound(1, 0, 1, 1, 1); // up since long ago
        ethFeed = new HAggregator(8);
        btcFeed = new HAggregator(8);
        nearFeed = new HAggregator(8);
        lstFeed = new HAggregator(18);
        ethFeed.set(2_000e8);
        btcFeed.set(60_000e8);
        nearFeed.set(5e8);
        lstFeed.set(2_100e18);
        ah = new CollateralAuction(
            IProtocolRegistry(address(registry)), IERC20(address(usdc)), AggregatorV3Interface(address(seq))
        );
        vm.startPrank(governor);
        registry.registerModule(keccak256("harbor.module.collateral-auction"), address(ah));
        ah.setFeed(address(weth), AggregatorV3Interface(address(ethFeed)), 1 hours);
        ah.setFeed(address(wbtc), AggregatorV3Interface(address(btcFeed)), 1 days);
        ah.setFeed(address(bnear), AggregatorV3Interface(address(nearFeed)), 1 days);
        ah.setFeed(address(lst), AggregatorV3Interface(address(lstFeed)), 1 days);
        vm.stopPrank();
    }

    function _start(HToken token, uint256 amount) internal returns (uint256 id) {
        token.mint(keeper, amount);
        vm.startPrank(keeper);
        token.approve(address(ah), amount);
        id = ah.start(address(token), amount);
        vm.stopPrank();
    }

    /// Keeps the feeds fresh while time passes (as their deviation/heartbeat updates would).
    function _refresh() internal {
        ethFeed.set(ethFeed.answer());
        btcFeed.set(btcFeed.answer());
        nearFeed.set(nearFeed.answer());
        lstFeed.set(lstFeed.answer());
    }

    function _wait(uint256 dt) internal {
        skip(dt);
        _refresh();
    }

    function _tryBuy(uint256 id, uint256 amount) internal returns (bool ok, uint256 cost) {
        usdc.mint(buyer, 10_000_000e6);
        vm.startPrank(buyer);
        usdc.approve(address(ah), type(uint256).max);
        try ah.buy(id, amount, type(uint256).max) returns (uint256 c) {
            ok = true;
            cost = c;
        } catch {}
        vm.stopPrank();
    }
}
