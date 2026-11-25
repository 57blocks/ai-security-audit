// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {N1Base} from "./N1Base.sol";
import {LendingPool} from "../../src/pool/LendingPool.sol";
import {IAdaptiveRateModel} from "../../src/interfaces/IAdaptiveRateModel.sol";
import {IAdaptiveRateModelV2} from "../../src/interfaces/IAdaptiveRateModelV2.sol";

contract FunctionalTest is N1Base {
    function setUp() public {
        _setUpModel();
    }

    function test_F01_initialize_and_configure() public {
        assertEq(m1.version(), 1);
        assertEq(m1.configuredPools().length, 0);
        _setDefault(address(poolA));
        IAdaptiveRateModel.RateParams memory p = m1.poolParams(address(poolA));
        assertEq(p.baseRatePerYear, 0.02e27);
        assertEq(p.slope1PerYear, 0.1e27);
        assertEq(p.slope2PerYear, 1e27);
        assertEq(p.kink, 0.8e27);
        _set(address(poolA), 0.03e27, 0.2e27, 2e27, 0.9e27);
        p = m1.poolParams(address(poolA));
        assertEq(p.baseRatePerYear, 0.03e27);
        assertEq(p.kink, 0.9e27);
        _setDefault(address(poolB));
        address[] memory pools = m1.configuredPools();
        assertEq(pools.length, 2, "a pool listed twice or missing");
        assertEq(pools[0], address(poolA));
        assertEq(pools[1], address(poolB));
    }

    function test_F02_rate_curve() public {
        _setDefault(address(poolA));
        _set(address(poolB), 0.01e27, 0.05e27, 0.5e27, 0.6e27);
        uint256[3] memory debts = [uint256(0), 500_000e6, 900_000e6];
        for (uint256 i; i < 3; ++i) {
            uint256 cash = 1_000_000e6 - debts[i];
            uint256 wantA = _curveYear(0.02e27, 0.1e27, 1e27, 0.8e27, cash, debts[i]) / 365 days;
            uint256 wantB = _curveYear(0.01e27, 0.05e27, 0.5e27, 0.6e27, cash, debts[i]) / 365 days;
            assertApproxEqRel(m1.borrowRateFor(address(poolA), cash, debts[i]), wantA, 1e12, "pool A curve");
            assertApproxEqRel(m1.borrowRateFor(address(poolB), cash, debts[i]), wantB, 1e12, "pool B curve");
            vm.prank(address(poolA));
            assertEq(m1.borrowRatePerSecond(cash, debts[i]), m1.borrowRateFor(address(poolA), cash, debts[i]));
            vm.prank(address(poolB));
            assertEq(m1.borrowRatePerSecond(cash, debts[i]), m1.borrowRateFor(address(poolB), cash, debts[i]));
        }
    }

    function test_F03_pool_accrues_with_model() public {
        _setDefault(address(poolA));
        _supply(poolA, alice, 1_000_000e6);
        _borrow(poolA, 500_000e6);
        uint256 perSec = m1.borrowRateFor(address(poolA), 500_000e6, 500_000e6);
        skip(365 days);
        poolA.accrueInterest();
        uint256 want = 500_000e6 + 500_000e6 * (perSec * 365 days) / RAY;
        assertApproxEqRel(poolA.debtOf(borrower), want, 1e12);
        assertGt(poolA.debtOf(borrower), 540_000e6);
    }

    function test_F04_upgrade_to_v2() public {
        _setDefault(address(poolA));
        _setDefault(address(poolB));
        address before = _impl();
        _upgrade(0.5e27);
        assertTrue(_impl() != before, "implementation not changed");
        assertEq(m2.version(), 2);
        assertEq(m2.poolParams(address(poolA)).maxRatePerYear, 0.5e27);
        assertEq(m2.poolParams(address(poolB)).maxRatePerYear, 0.5e27);
        assertEq(m2.configuredPools().length, 2);
    }

    function test_F05_cap_limits_rate() public {
        _setDefault(address(poolA));
        _upgrade(0.3e27);
        LendingPool poolC = _poolOn(proxy, "C");
        LendingPool poolD = _poolOn(proxy, "D");
        vm.startPrank(governor);
        m2.setPoolParams(address(poolC), 0.02e27, 0.1e27, 1e27, 0.8e27);
        m2.setPoolParams(address(poolD), 0.02e27, 0.1e27, 1e27, 0.8e27);
        m2.setMaxRate(address(poolC), 0.3e27);
        m2.setMaxRate(address(poolD), 0.3e27);
        vm.stopPrank();
        uint256 cash = 50_000e6;
        uint256 debt = 950_000e6; // curve: 87% a year
        assertEq(m2.poolParams(address(poolC)).maxRatePerYear, 0.3e27);
        assertEq(m2.borrowRateFor(address(poolC), cash, debt), uint256(0.3e27) / 365 days, "cap not applied");
        vm.prank(address(poolC));
        assertEq(m2.borrowRatePerSecond(cash, debt), uint256(0.3e27) / 365 days);
        uint256 curve = _curveYear(0.02e27, 0.1e27, 1e27, 0.8e27, cash, debt) / 365 days;
        // below the cap the curve applies
        assertApproxEqRel(m2.borrowRateFor(address(poolC), 900_000e6, 100_000e6), _curveYear(0.02e27, 0.1e27, 1e27, 0.8e27, 900_000e6, 100_000e6) / 365 days, 1e12);
        vm.prank(governor);
        m2.setMaxRate(address(poolC), 0);
        assertEq(m2.poolParams(address(poolC)).maxRatePerYear, 0);
        assertApproxEqRel(m2.borrowRateFor(address(poolC), cash, debt), curve, 1e12, "cap 0 should mean no cap");
        vm.prank(governor);
        m2.setMaxRate(address(poolC), 2e27);
        assertApproxEqRel(m2.borrowRateFor(address(poolC), cash, debt), curve, 1e12);
        assertEq(m2.borrowRateFor(address(poolD), cash, debt), uint256(0.3e27) / 365 days, "other pool's cap changed");
        assertEq(m2.poolParams(address(poolA)).maxRatePerYear, 0.3e27, "other pool's cap changed");
    }

    function test_F06_new_pool_after_upgrade_uncapped() public {
        _setDefault(address(poolA));
        _upgrade(0.3e27);
        LendingPool poolC = _poolOn(proxy, "C");
        vm.prank(governor);
        m2.setPoolParams(address(poolC), 0.02e27, 0.1e27, 1e27, 0.8e27);
        IAdaptiveRateModelV2.RateParams memory p = m2.poolParams(address(poolC));
        assertEq(p.maxRatePerYear, 0);
        assertEq(p.kink, 0.8e27);
        assertEq(p.slope2PerYear, 1e27);
        uint256 curve = _curveYear(0.02e27, 0.1e27, 1e27, 0.8e27, 50_000e6, 950_000e6) / 365 days;
        assertApproxEqRel(m2.borrowRateFor(address(poolC), 50_000e6, 950_000e6), curve, 1e12);
        vm.prank(governor);
        m2.setMaxRate(address(poolC), 0.1e27);
        assertEq(m2.borrowRateFor(address(poolC), 50_000e6, 950_000e6), uint256(0.1e27) / 365 days);
        assertEq(m2.configuredPools().length, 2);
    }

    function test_F07_fresh_v2_deployment() public {
        address p2 = _deployProxyV2();
        IAdaptiveRateModelV2 f = IAdaptiveRateModelV2(p2);
        assertEq(f.version(), 2);
        LendingPool poolC = _poolOn(p2, "C");
        vm.prank(governor);
        f.setPoolParams(address(poolC), 0.02e27, 0.1e27, 1e27, 0.8e27);
        assertEq(f.poolParams(address(poolC)).maxRatePerYear, 0);
        vm.prank(governor);
        f.setMaxRate(address(poolC), 0.05e27);
        _supply(poolC, alice, 1_000_000e6);
        _borrow(poolC, 900_000e6);
        skip(365 days);
        poolC.accrueInterest();
        assertApproxEqRel(poolC.debtOf(borrower), 900_000e6 + 900_000e6 * ((uint256(0.05e27) / 365 days) * 365 days) / RAY, 1e12);
    }

    function test_F08_remove_pool() public {
        _setDefault(address(poolA));
        _setDefault(address(poolB));
        vm.prank(governor);
        poolA.setRateModel(irm);
        vm.prank(governor);
        m1.removePool(address(poolA));
        address[] memory pools = m1.configuredPools();
        assertEq(pools.length, 1);
        assertEq(pools[0], address(poolB));
        assertEq(m1.poolParams(address(poolA)).kink, 0);
        _upgrade(0.5e27);
        LendingPool poolC = _poolOn(proxy, "C");
        vm.startPrank(governor);
        m2.setPoolParams(address(poolC), 0.02e27, 0.1e27, 1e27, 0.8e27);
        poolC.setRateModel(irm);
        m2.removePool(address(poolC));
        vm.stopPrank();
        assertEq(m2.configuredPools().length, 1);
        assertEq(m2.poolParams(address(poolC)).kink, 0);
    }
}
