// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {S3Base} from "./S3Base.sol";
import {HToken} from "./HBase.sol";
import {ICollateralAuction} from "../../src/interfaces/ICollateralAuction.sol";
import {AggregatorV3Interface} from "../../src/interfaces/AggregatorV3Interface.sol";

contract FunctionalTest is S3Base {
    function setUp() public {
        _setUpAuction();
    }

    function test_F01_roles_and_start() public {
        assertEq(ah.START_BPS(), 11_000);
        assertEq(ah.END_BPS(), 9_000);
        assertEq(ah.DURATION(), 6 hours);
        vm.prank(eve);
        vm.expectRevert();
        ah.setFeed(address(weth), AggregatorV3Interface(address(ethFeed)), 1 hours);
        weth.mint(eve, 1e18);
        vm.startPrank(eve);
        weth.approve(address(ah), 1e18);
        vm.expectRevert();
        ah.start(address(weth), 1e18);
        vm.stopPrank();
        uint256 id = _start(weth, 10e18);
        assertEq(id, 1);
        ICollateralAuction.Auction memory a = ah.auction(id);
        assertEq(a.token, address(weth));
        assertEq(a.remaining, 10e18);
        assertEq(a.startedAt, block.timestamp);
        assertEq(weth.balanceOf(address(ah)), 10e18);
        assertEq(_start(wbtc, 1e8), 2);
    }

    function test_F02_price_curve() public {
        uint256 id = _start(weth, 10e18);
        assertApproxEqAbs(ah.quote(id, 1e18), 2_200e6, 1);
        _wait(3 hours);
        assertApproxEqAbs(ah.quote(id, 1e18), 2_000e6, 1);
        _wait(1 hours + 30 minutes);
        assertApproxEqAbs(ah.quote(id, 2e18), 3_800e6, 1); // 95%
        _wait(1 hours + 30 minutes);
        assertApproxEqAbs(ah.quote(id, 1e18), 1_800e6, 1);
        _wait(5 hours);
        assertApproxEqAbs(ah.quote(id, 1e18), 1_800e6, 1);
    }

    function test_F03_buy() public {
        uint256 id = _start(weth, 10e18);
        _wait(3 hours);
        (bool ok, uint256 cost) = _tryBuy(id, 4e18);
        assertTrue(ok, "buy failed");
        assertApproxEqAbs(cost, 8_000e6, 1);
        assertEq(weth.balanceOf(buyer), 4e18);
        assertEq(usdc.balanceOf(treasury), cost);
        assertEq(ah.auction(id).remaining, 6e18);
    }

    function test_F04_buy_rest_and_over() public {
        uint256 id = _start(wbtc, 2e8);
        (bool ok,) = _tryBuy(id, 2e8 + 1);
        assertFalse(ok, "bought more than for sale");
        (ok,) = _tryBuy(id, 2e8);
        assertTrue(ok);
        assertEq(wbtc.balanceOf(buyer), 2e8);
        assertEq(ah.auction(id).remaining, 0);
        (ok,) = _tryBuy(id, 1);
        assertFalse(ok);
    }

    function test_F05_max_cost() public {
        uint256 id = _start(weth, 10e18);
        usdc.mint(buyer, 10_000e6);
        vm.startPrank(buyer);
        usdc.approve(address(ah), type(uint256).max);
        vm.expectRevert();
        ah.buy(id, 1e18, 2_100e6);
        ah.buy(id, 1e18, 2_201e6);
        vm.stopPrank();
        assertEq(weth.balanceOf(buyer), 1e18);
    }

    function test_F06_wbtc() public {
        uint256 id = _start(wbtc, 1e8);
        assertApproxEqAbs(ah.quote(id, 0.5e8), 33_000e6, 1);
        _wait(6 hours);
        (bool ok, uint256 cost) = _tryBuy(id, 0.5e8);
        assertTrue(ok);
        assertApproxEqAbs(cost, 27_000e6, 1);
    }

    function test_F07_follows_feed() public {
        uint256 id = _start(weth, 10e18);
        ethFeed.set(2_500e8);
        assertApproxEqAbs(ah.quote(id, 1e18), 2_750e6, 1);
    }

    function test_F08_no_feed() public {
        HToken t = new HToken("NOFEED", 18);
        t.mint(keeper, 1e18);
        vm.startPrank(keeper);
        t.approve(address(ah), 1e18);
        vm.expectRevert();
        ah.start(address(t), 1e18);
        vm.stopPrank();
    }
}

