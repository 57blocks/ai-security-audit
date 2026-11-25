// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import {ERC1967Proxy} from "@openzeppelin/contracts/proxy/ERC1967/ERC1967Proxy.sol";
import {HBase, HToken} from "./HBase.sol";
import {LendingPool} from "../../src/pool/LendingPool.sol";
import {IInterestRateModel} from "../../src/interfaces/IInterestRateModel.sol";
import {IProtocolRegistry} from "../../src/interfaces/IProtocolRegistry.sol";
import {AdaptiveRateModel} from "../../src/pool/AdaptiveRateModel.sol";
import {AdaptiveRateModelV2} from "../../src/pool/AdaptiveRateModelV2.sol";
import {IAdaptiveRateModel} from "../../src/interfaces/IAdaptiveRateModel.sol";
import {IAdaptiveRateModelV2} from "../../src/interfaces/IAdaptiveRateModelV2.sol";

interface IUUPS {
    function upgradeToAndCall(address newImplementation, bytes calldata data) external payable;
}

abstract contract N1Base is HBase {
    bytes32 internal constant IMPL_SLOT = 0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc;
    uint256 internal constant RAY = 1e27;

    address internal borrower = makeAddr("n1.borrower");
    address internal proxy;
    IAdaptiveRateModel internal m1;
    IAdaptiveRateModelV2 internal m2;
    LendingPool internal poolA;
    LendingPool internal poolB;

    function _setUpModel() internal {
        _deployCore();
        proxy = _deployProxyV1();
        m1 = IAdaptiveRateModel(proxy);
        poolA = _poolOn(proxy, "A");
        poolB = _poolOn(proxy, "B");
    }

    function _deployProxyV1() internal returns (address p) {
        AdaptiveRateModel impl = new AdaptiveRateModel();
        p = address(new ERC1967Proxy(address(impl), abi.encodeCall(IAdaptiveRateModel.initialize, (IProtocolRegistry(address(registry))))));
    }

    function _deployProxyV2() internal returns (address p) {
        AdaptiveRateModelV2 impl = new AdaptiveRateModelV2();
        p = address(new ERC1967Proxy(address(impl), abi.encodeCall(IAdaptiveRateModelV2.initialize, (IProtocolRegistry(address(registry))))));
    }

    function _poolOn(address model, string memory tag) internal returns (LendingPool p) {
        p = new LendingPool(registry, IERC20(address(usdc)), IInterestRateModel(model), string.concat("Harbor ", tag), tag);
        vm.prank(governor);
        p.setCollateral(address(weth), 8_000, 8_500, 500, 1_000_000e18);
    }

    function _set(address pool, uint256 base, uint256 s1, uint256 s2, uint256 kink) internal {
        vm.prank(governor);
        m1.setPoolParams(pool, base, s1, s2, kink);
    }

    /// Default curve: 2% base, 10% slope1, 100% slope2, kink 80%.
    function _setDefault(address pool) internal {
        _set(pool, 0.02e27, 0.1e27, 1e27, 0.8e27);
    }

    function _upgrade(uint256 cap) internal {
        AdaptiveRateModelV2 impl = new AdaptiveRateModelV2();
        vm.prank(governor);
        IUUPS(proxy).upgradeToAndCall(address(impl), abi.encodeCall(IAdaptiveRateModelV2.initializeV2, (cap)));
        m2 = IAdaptiveRateModelV2(proxy);
    }

    function _tryUpgrade(address who, address impl, bytes memory data) internal returns (bool ok) {
        vm.prank(who);
        try IUUPS(proxy).upgradeToAndCall(impl, data) {
            ok = true;
        } catch {}
    }

    function _impl() internal view returns (address) {
        return address(uint160(uint256(vm.load(proxy, IMPL_SLOT))));
    }

    /// Reference curve (same as InterestRateModel), per year.
    function _curveYear(uint256 base, uint256 s1, uint256 s2, uint256 kink, uint256 cash, uint256 debt)
        internal
        pure
        returns (uint256)
    {
        if (debt == 0) return base;
        uint256 u = debt * RAY / (cash + debt);
        if (u <= kink) return base + s1 * (u * RAY / kink) / RAY;
        uint256 excess = (u - kink) * RAY / (RAY - kink);
        return base + s1 + s2 * excess / RAY;
    }

    function _supply(LendingPool p, address who, uint256 amount) internal {
        usdc.mint(who, amount);
        vm.startPrank(who);
        usdc.approve(address(p), amount);
        p.deposit(amount, who);
        vm.stopPrank();
    }

    /// `borrower` posts plenty of WETH and borrows `amount` from `p`.
    function _borrow(LendingPool p, uint256 amount) internal {
        weth.mint(borrower, 1_000e18);
        vm.startPrank(borrower);
        weth.approve(address(p), 1_000e18);
        p.depositCollateral(address(weth), 1_000e18, borrower);
        p.borrow(amount, borrower);
        vm.stopPrank();
    }
}
