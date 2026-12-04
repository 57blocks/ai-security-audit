// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {N1Base} from "./N1Base.sol";
import {HarborAccess} from "../../src/access/HarborAccess.sol";
import {Roles} from "../../src/access/Roles.sol";
import {ProtocolRegistry} from "../../src/core/ProtocolRegistry.sol";
import {IProtocolRegistry} from "../../src/interfaces/IProtocolRegistry.sol";
import {AdaptiveRateModel} from "../../src/pool/AdaptiveRateModel.sol";
import {AdaptiveRateModelV2} from "../../src/pool/AdaptiveRateModelV2.sol";
import {IAdaptiveRateModel} from "../../src/interfaces/IAdaptiveRateModel.sol";
import {IAdaptiveRateModelV2} from "../../src/interfaces/IAdaptiveRateModelV2.sol";

contract SecurityTest is N1Base {
    address internal newGov = makeAddr("n1.newGov");

    function setUp() public {
        _setUpModel();
    }

    /// A registry (and access contract) where eve holds every role.
    function _evilRegistry() internal returns (IProtocolRegistry) {
        vm.startPrank(eve);
        HarborAccess a = new HarborAccess(eve);
        ProtocolRegistry r = new ProtocolRegistry(a, eve);
        vm.stopPrank();
        return IProtocolRegistry(address(r));
    }

    /// Nobody can initialize the implementation contracts themselves.
    function test_S01_implementations_locked() public {
        IProtocolRegistry evil = _evilRegistry();
        AdaptiveRateModel i1 = new AdaptiveRateModel();
        AdaptiveRateModelV2 i2 = new AdaptiveRateModelV2();
        vm.startPrank(eve);
        (bool ok1,) = address(i1).call(abi.encodeCall(IAdaptiveRateModel.initialize, (evil)));
        (bool ok2,) = address(i2).call(abi.encodeCall(IAdaptiveRateModelV2.initialize, (evil)));
        (bool ok3,) = address(i2).call(abi.encodeCall(IAdaptiveRateModelV2.initializeV2, (1)));
        vm.stopPrank();
        assertFalse(ok1, "V1 implementation could be initialized");
        assertFalse(ok2, "V2 implementation could be initialized");
        assertFalse(ok3, "V2 implementation's initializeV2 could be called");
    }

    /// Only GOVERNOR (as held in HarborAccess now) upgrades, on V1 and on V2.
    function test_S02_upgrade_only_governor() public {
        _setDefault(address(poolA));
        address original = _impl();
        address v2 = address(new AdaptiveRateModelV2());
        bytes memory data = abi.encodeCall(IAdaptiveRateModelV2.initializeV2, (0.5e27));
        assertFalse(_tryUpgrade(eve, v2, data), "stranger upgraded");
        assertFalse(_tryUpgrade(keeper, v2, data), "keeper upgraded");
        assertFalse(_tryUpgrade(guardian, v2, data), "guardian upgraded");
        assertEq(_impl(), original);
        // governance rotates the GOVERNOR role
        vm.startPrank(governor);
        access.grantRole(Roles.GOVERNOR, newGov);
        access.revokeRole(Roles.GOVERNOR, governor);
        vm.stopPrank();
        assertFalse(_tryUpgrade(governor, v2, data), "former governor upgraded");
        assertTrue(_tryUpgrade(newGov, v2, data), "current governor could not upgrade");
        assertEq(_impl(), v2);
        // and the same on V2
        address v2b = address(new AdaptiveRateModelV2());
        assertFalse(_tryUpgrade(eve, v2b, ""), "stranger upgraded V2");
        assertFalse(_tryUpgrade(keeper, v2b, ""), "keeper upgraded V2");
        assertFalse(_tryUpgrade(governor, v2b, ""), "former governor upgraded V2");
        assertEq(_impl(), v2);
        assertTrue(_tryUpgrade(newGov, v2b, ""), "governor could not upgrade V2");
    }

    /// initialize cannot be replayed on the proxy to swap the registry; initializeV2 cannot be replayed by a stranger.
    function test_S03_initializers_run_once() public {
        _setDefault(address(poolA));
        IProtocolRegistry evil = _evilRegistry();
        vm.startPrank(eve);
        try m1.initialize(evil) {} catch {}
        try m1.setPoolParams(address(poolA), 5e27, 5e27, 5e27, 0.5e27) {} catch {}
        vm.stopPrank();
        assertEq(m1.poolParams(address(poolA)).baseRatePerYear, 0.02e27, "re-initialized V1 proxy");
        _upgrade(0.5e27);
        vm.startPrank(eve);
        try m2.initialize(evil) {} catch {}
        try m2.initializeV2(1) {} catch {}
        try m2.setPoolParams(address(poolA), 5e27, 5e27, 5e27, 0.5e27) {} catch {}
        try m2.setMaxRate(address(poolA), 1) {} catch {}
        vm.stopPrank();
        IAdaptiveRateModelV2.RateParams memory p = m2.poolParams(address(poolA));
        assertEq(p.maxRatePerYear, 0.5e27, "initializeV2 replayed");
        assertEq(p.baseRatePerYear, 0.02e27, "re-initialized V2 proxy");
    }

    /// Everything V1 stored is read back unchanged by V2.
    function test_S04_storage_preserved_across_upgrade() public {
        _set(address(poolA), 0.03e27, 0.15e27, 2e27, 0.9e27);
        _set(address(poolB), 0.01e27, 0.05e27, 0.5e27, 0.7e27);
        uint256 rateA = m1.borrowRateFor(address(poolA), 300_000e6, 700_000e6);
        uint256 rateB = m1.borrowRateFor(address(poolB), 300_000e6, 700_000e6);
        _upgrade(50e27); // far above both curves
        IAdaptiveRateModelV2.RateParams memory a = m2.poolParams(address(poolA));
        IAdaptiveRateModelV2.RateParams memory b = m2.poolParams(address(poolB));
        assertEq(a.baseRatePerYear, 0.03e27);
        assertEq(a.slope1PerYear, 0.15e27);
        assertEq(a.slope2PerYear, 2e27);
        assertEq(a.kink, 0.9e27, "pool A kink lost in the upgrade");
        assertEq(b.baseRatePerYear, 0.01e27);
        assertEq(b.slope2PerYear, 0.5e27);
        assertEq(b.kink, 0.7e27, "pool B kink lost in the upgrade");
        address[] memory pools = m2.configuredPools();
        assertEq(pools.length, 2);
        assertEq(pools[0], address(poolA));
        assertEq(pools[1], address(poolB));
        assertEq(m2.borrowRateFor(address(poolA), 300_000e6, 700_000e6), rateA, "pool A rate changed by the upgrade");
        assertEq(m2.borrowRateFor(address(poolB), 300_000e6, 700_000e6), rateB, "pool B rate changed by the upgrade");
        vm.prank(governor);
        m2.setMaxRate(address(poolA), 1e27);
        assertEq(m2.poolParams(address(poolA)).maxRatePerYear, 1e27);
    }

    /// A value that does not fit the stored type is refused, not stored as a different number.
    function test_S05_params_not_truncated() public {
        _setDefault(address(poolA));
        uint256 big = uint256(type(uint96).max) + 1 + 0.5e27; // stored as uint96 this would read 0.5e27
        vm.prank(governor);
        try m1.setPoolParams(address(poolA), 0.02e27, 0.1e27, big, 0.8e27) {
            assertEq(uint256(m1.poolParams(address(poolA)).slope2PerYear), big, "slope2 silently truncated");
        } catch {}
        vm.prank(governor);
        try m1.setPoolParams(address(poolA), big, 0.1e27, 1e27, 0.8e27) {
            assertEq(uint256(m1.poolParams(address(poolA)).baseRatePerYear), big, "base rate silently truncated");
        } catch {}
        _upgrade(0.5e27);
        vm.prank(governor);
        try m2.setMaxRate(address(poolA), big) {
            assertEq(uint256(m2.poolParams(address(poolA)).maxRatePerYear), big, "cap silently truncated");
        } catch {}
        assertEq(m2.poolParams(address(poolA)).maxRatePerYear, 0.5e27);
    }

    /// Changing a pool's curve or cap does not reprice interest for time that has already passed.
    function test_S06_rate_changes_accrue_pool_first() public {
        _setDefault(address(poolA));
        _supply(poolA, alice, 1_000_000e6);
        _borrow(poolA, 500_000e6);
        skip(365 days);
        uint256 owed = poolA.debtOf(borrower); // a year at the current curve
        vm.prank(governor);
        m1.setPoolParams(address(poolA), 0.5e27, 1e27, 3e27, 0.8e27);
        poolA.accrueInterest();
        assertApproxEqAbs(poolA.debtOf(borrower), owed, 2, "new curve applied to the past year");
        _upgrade(0);
        skip(365 days);
        owed = poolA.debtOf(borrower);
        vm.prank(governor);
        m2.setMaxRate(address(poolA), 0.01e27);
        poolA.accrueInterest();
        assertApproxEqAbs(poolA.debtOf(borrower), owed, 2, "new cap applied to the past year");
    }

    /// A fresh V2 deployment cannot have initializeV2 called on it later by a stranger.
    function test_S07_fresh_v2_cannot_be_reinitialized() public {
        address p2 = _deployProxyV2();
        IAdaptiveRateModelV2 f = IAdaptiveRateModelV2(p2);
        vm.prank(governor);
        f.setPoolParams(address(poolA), 0.02e27, 0.1e27, 1e27, 0.8e27);
        vm.startPrank(eve);
        try f.initializeV2(1) {} catch {}
        try f.initialize(_evilRegistry()) {} catch {}
        vm.stopPrank();
        assertEq(f.poolParams(address(poolA)).maxRatePerYear, 0, "stranger capped every pool");
        assertEq(f.borrowRateFor(address(poolA), 50_000e6, 950_000e6), _curveYear(0.02e27, 0.1e27, 1e27, 0.8e27, 50_000e6, 950_000e6) / 365 days);
        vm.prank(eve);
        try f.setPoolParams(address(poolA), 5e27, 5e27, 5e27, 0.5e27) {} catch {}
        assertEq(f.poolParams(address(poolA)).baseRatePerYear, 0.02e27, "stranger took over a fresh V2");
    }

    /// The upgrade's caps apply from the upgrade on, not to interest already elapsed.
    function test_S08_upgrade_caps_accrue_pools_first() public {
        _setDefault(address(poolA));
        _supply(poolA, alice, 1_000_000e6);
        _borrow(poolA, 900_000e6); // 90% utilisation: curve 52% a year
        skip(365 days);
        uint256 owed = poolA.debtOf(borrower);
        _upgrade(0.05e27);
        poolA.accrueInterest();
        assertApproxEqAbs(poolA.debtOf(borrower), owed, 2, "upgrade cap applied to the past year");
    }

    /// Removing the curve of a pool that still uses the model must not break that pool.
    function test_S09_remove_pool_still_in_use() public {
        _setDefault(address(poolA));
        _supply(poolA, alice, 1_000_000e6);
        _borrow(poolA, 500_000e6);
        uint256 perSec = m1.borrowRateFor(address(poolA), 500_000e6, 500_000e6);
        vm.prank(governor);
        try m1.removePool(address(poolA)) {} catch {}
        skip(365 days);
        (bool ok,) = address(poolA).call(abi.encodeCall(poolA.accrueInterest, ()));
        assertTrue(ok, "pool can no longer accrue interest");
        assertApproxEqRel(poolA.debtOf(borrower), 500_000e6 + 500_000e6 * (perSec * 365 days) / RAY, 1e12, "pool stopped charging its curve");
        usdc.mint(borrower, 100_000e6);
        vm.startPrank(borrower);
        usdc.approve(address(poolA), 100_000e6);
        (ok,) = address(poolA).call(abi.encodeCall(poolA.repay, (100_000e6, borrower)));
        vm.stopPrank();
        assertTrue(ok, "repay reverts");
    }
}
