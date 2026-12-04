// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {B4Base} from "./B4Base.sol";

contract FunctionalTest is B4Base {
    function setUp() public {
        _setUpZap();
    }

    function test_F01_pool_view() public view {
        assertEq(zap.pool(), address(pool));
    }

    function test_F02_zap_single_hop() public {
        _approveZap(alice, weth, 1e18);
        uint256 expected = _sharesFor(2_000e6);
        (bool ok, uint256 shares) = _zap(alice, address(weth), 1e18, _path(address(weth), address(usdc)), expected * 99 / 100, alice);
        assertTrue(ok, "zap failed");
        assertEq(shares, pool.balanceOf(alice));
        assertApproxEqRel(shares, expected, 1e15);
        assertEq(weth.balanceOf(alice), 0);
        assertEq(pool.totalAssets(), 2_000e6);
    }

    function test_F03_zap_multi_hop() public {
        _approveZap(alice, wbtc, 1e8);
        uint256 expected = _sharesFor(60_000e6);
        (bool ok, uint256 shares) =
            _zap(alice, address(wbtc), 1e8, _path(address(wbtc), address(weth), address(usdc)), expected * 99 / 100, alice);
        assertTrue(ok, "zap failed");
        assertApproxEqRel(shares, expected, 1e15);
    }

    function test_F04_pool_asset_without_swap() public {
        _approveZap(alice, usdc, 500e6);
        uint256 expected = _sharesFor(500e6);
        (bool ok, uint256 shares) = _zap(alice, address(usdc), 500e6, new address[](0), expected, alice);
        assertTrue(ok, "direct deposit failed");
        assertEq(shares, expected);
    }

    function test_F05_shares_to_receiver() public {
        _approveZap(alice, dai, 100e18);
        (bool ok, uint256 shares) = _zap(alice, address(dai), 100e18, _path(address(dai), address(usdc)), 0, bob);
        assertTrue(ok);
        assertEq(pool.balanceOf(bob), shares);
        assertEq(pool.balanceOf(alice), 0);
        vm.prank(bob);
        assertApproxEqAbs(pool.redeem(shares, bob, bob), 100e6, 1);
    }

    function test_F06_zap_with_permit() public {
        (address owner, uint256 key) = makeAddrAndKey("b4.permit-owner");
        dai.mint(owner, 100e18);
        uint256 dl = block.timestamp + 1 hours;
        (uint8 v, bytes32 r, bytes32 s) = _permitSig(key, owner, dai, 100e18, dl);
        vm.prank(owner);
        uint256 shares = zap.zapDepositWithPermit(
            address(dai), 100e18, _path(address(dai), address(usdc)), 0, owner, block.timestamp + 10 minutes, dl, v, r, s
        );
        assertEq(pool.balanceOf(owner), shares);
        assertApproxEqRel(shares, _sharesFor(100e6), 1e15);
    }

    function test_F07_repeat_zaps() public {
        for (uint256 i; i < 3; ++i) {
            _approveZap(alice, weth, 1e18);
            (bool ok,) = _zap(alice, address(weth), 1e18, _path(address(weth), address(usdc)), 0, alice);
            assertTrue(ok, "repeat zap failed");
        }
        assertApproxEqAbs(pool.totalAssets(), 6_000e6, 1);
    }
}
