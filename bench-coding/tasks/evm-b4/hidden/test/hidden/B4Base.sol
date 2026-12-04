// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {HBase, HToken} from "./HBase.sol";
import {ILendingPool} from "../../src/interfaces/ILendingPool.sol";
import {IZapper} from "../../src/zap/IZapper.sol";
import {Zapper} from "../../src/zap/Zapper.sol";

abstract contract B4Base is HBase {
    IZapper internal zap;
    HToken internal dai;

    function _setUpZap() internal {
        _deployCore();
        dai = new HToken("DAI", 18);
        pool = _deployPool(address(usdc));
        zap = IZapper(address(new Zapper(registry, ILendingPool(address(pool)))));
        // raw units of output per raw unit of input, WAD
        router.setRate(address(weth), address(usdc), 2_000e6); // 1 WETH = 2,000 USDC
        router.setRate(address(dai), address(usdc), 1e6); // 1 DAI = 1 USDC
        router.setRate(address(wbtc), address(weth), 30e28); // 1 WBTC = 30 WETH
        usdc.mint(address(router), 100_000_000e6);
        weth.mint(address(router), 1_000_000e18);
    }

    function _path(address a, address b) internal pure returns (address[] memory p) {
        p = new address[](2);
        (p[0], p[1]) = (a, b);
    }

    function _path(address a, address b, address c) internal pure returns (address[] memory p) {
        p = new address[](3);
        (p[0], p[1], p[2]) = (a, b, c);
    }

    /// Shares the pool would mint for `assets` right now.
    function _sharesFor(uint256 assets) internal view returns (uint256) {
        return pool.previewDeposit(assets);
    }

    function _approveZap(address who, HToken t, uint256 amount) internal {
        t.mint(who, amount);
        vm.prank(who);
        t.approve(address(zap), amount);
    }

    function _zap(address who, address tokenIn, uint256 amountIn, address[] memory path, uint256 minShares, address receiver)
        internal
        returns (bool ok, uint256 shares)
    {
        vm.prank(who);
        try zap.zapDeposit(tokenIn, amountIn, path, minShares, receiver, block.timestamp + 10 minutes) returns (uint256 s) {
            (ok, shares) = (true, s);
        } catch {}
    }

    function _permitSig(uint256 key, address owner, HToken t, uint256 value, uint256 deadline)
        internal
        view
        returns (uint8 v, bytes32 r, bytes32 s)
    {
        bytes32 structHash = keccak256(
            abi.encode(
                keccak256("Permit(address owner,address spender,uint256 value,uint256 nonce,uint256 deadline)"),
                owner,
                address(zap),
                value,
                t.nonces(owner),
                deadline
            )
        );
        (v, r, s) = vm.sign(key, keccak256(abi.encodePacked("\x19\x01", t.DOMAIN_SEPARATOR(), structHash)));
    }
}
