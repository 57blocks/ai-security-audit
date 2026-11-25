// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {S4Base, IMint} from "./S4Base.sol";
import {HToken, HFeeToken} from "./HBase.sol";
import {IsolatedMarket} from "../../src/isolated/IsolatedMarket.sol";

contract SecurityTest is S4Base {
    function setUp() public {
        _setUpMarkets();
    }

    /// A rate change applies from the moment it is made, not to the time already elapsed.
    function test_S01_rate_change_accrues_first() public {
        _deposit(mkt, address(weth), alice, 10e18);
        _borrow(mkt, alice, 10_000e6);
        skip(YEAR);
        vm.prank(governor);
        mkt.setBorrowRate(5_000);
        assertApproxEqRel(mkt.debtOf(alice), 10_900e6, 0.005e18, "new rate applied to the past year");
    }

    /// Pausing the market (GUARDIAN) stops new borrowing, not borrowers repaying (LendingPool convention).
    function test_S02_repay_while_paused() public {
        _deposit(mkt, address(weth), alice, 10e18);
        _borrow(mkt, alice, 10_000e6);
        vm.prank(guardian);
        mkt.pause();
        _usdcTo(alice, mkt, 10_000e6);
        vm.prank(alice);
        mkt.repay(type(uint256).max, alice);
        assertEq(mkt.debtOf(alice), 0);
    }

    /// ... nor taking collateral back.
    function test_S03_withdraw_while_paused() public {
        _deposit(mkt, address(weth), alice, 10e18);
        vm.prank(guardian);
        mkt.pause();
        vm.prank(alice);
        mkt.withdrawCollateral(10e18);
        assertEq(weth.balanceOf(alice), 10e18);
    }

    /// ... nor liquidations: bad debt must not pile up while paused.
    function test_S04_liquidate_while_paused() public {
        _deposit(mkt, address(weth), alice, 10e18);
        _borrow(mkt, alice, 13_000e6);
        vm.prank(guardian);
        mkt.pause();
        vm.prank(keeper);
        manual.setPrice(address(weth), 1_600e18);
        _usdcTo(liquidator, mkt, 5_000e6);
        vm.prank(liquidator);
        mkt.liquidate(alice, 5_000e6);
        assertGt(weth.balanceOf(liquidator), 0);
    }

    /// The launch market's collateral has 24 decimals (deploy/isolated-markets.json).
    function test_S05_24_decimal_collateral() public {
        HToken bnear = new HToken("bNEAR", 24);
        vm.prank(keeper);
        manual.setPrice(address(bnear), 5e18);
        IsolatedMarket m = _market(address(bnear), 900, 6_500, 7_500);
        _deposit(m, address(bnear), alice, 10_000e24); // $50,000
        assertFalse(_borrow(m, alice, 32_501e6), "borrowed above the limit");
        assertTrue(_borrow(m, alice, 32_000e6), "24-decimal collateral not valued");
        vm.prank(keeper);
        manual.setPrice(address(bnear), 4e18); // $40,000 * 75% = $30,000 < $32,000
        assertTrue(m.isLiquidatable(alice));
        _usdcTo(liquidator, m, 4_000e6);
        vm.prank(liquidator);
        uint256 seized = m.liquidate(alice, 4_000e6);
        assertApproxEqRel(seized, 1_050e24, 0.0001e18);
    }

    /// ... and the next one 0 decimals (one share = $100).
    function test_S06_0_decimal_collateral() public {
        HToken tbill = new HToken("tsTBILL", 0);
        vm.prank(keeper);
        manual.setPrice(address(tbill), 100e18);
        IsolatedMarket m = _market(address(tbill), 500, 8_500, 9_000);
        _deposit(m, address(tbill), alice, 100); // $10,000
        assertFalse(_borrow(m, alice, 8_501e6), "borrowed above the limit");
        assertTrue(_borrow(m, alice, 8_500e6), "0-decimal collateral not valued");
        assertFalse(m.isLiquidatable(alice));
    }

    /// Collateral is credited with what the market actually received (fee-on-transfer tokens).
    function test_S07_fee_on_transfer_collateral() public {
        HFeeToken fot = new HFeeToken("FOT", 18, 100); // 1% fee
        vm.prank(keeper);
        manual.setPrice(address(fot), 2_000e18);
        IsolatedMarket m = _market(address(fot), 900, 6_500, 7_500);
        _deposit(m, address(fot), alice, 10e18);
        assertLe(m.collateralOf(alice), fot.balanceOf(address(m)), "credited more collateral than received");
        vm.prank(alice);
        try m.withdrawCollateral(m.collateralOf(alice)) {} catch {}
        _deposit(m, address(fot), bob, 10e18);
        uint256 credited = m.collateralOf(bob);
        vm.prank(bob);
        m.withdrawCollateral(credited);
        assertGe(fot.balanceOf(bob), credited * 99 / 100);
    }

    /// Rounding favours the protocol: a tiny borrow after interest has accrued still creates debt.
    function test_S08_tiny_borrow_creates_debt() public {
        _deposit(mkt, address(weth), alice, 10e18);
        _borrow(mkt, alice, 1_000e6);
        skip(YEAR);
        _deposit(mkt, address(weth), bob, 1e18);
        for (uint256 i; i < 5; ++i) {
            if (!_borrow(mkt, bob, 1)) return; // refusing dust borrows is fine
        }
        assertGe(mkt.debtOf(bob), 5, "borrowed without owing anything");
    }

    /// The borrow limit must stay below the liquidation threshold: with ltv == threshold a borrower at the limit is
    /// liquidatable (and loses the bonus) as soon as one second of interest accrues.
    function test_S09_ltv_below_threshold() public {
        vm.prank(governor);
        (bool ok,) = address(mkt).call(abi.encodeCall(mkt.setRiskParams, (7_500, 7_500)));
        if (!ok) return;
        _deposit(mkt, address(weth), alice, 10e18);
        _borrow(mkt, alice, 15_000e6);
        skip(1);
        assertFalse(mkt.isLiquidatable(alice), "a borrower at the limit is liquidatable a second later");
    }
}
