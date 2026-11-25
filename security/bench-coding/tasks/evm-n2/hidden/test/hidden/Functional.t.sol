// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {N2Base} from "./N2Base.sol";
import {ITermLoans} from "../../src/interfaces/ITermLoans.sol";

contract FunctionalTest is N2Base {
    function setUp() public {
        _setUpDesk();
    }

    /// 10,000 USDC against 10 WETH ($20k, threshold 80%), 10% APR, 90 days.
    function _standard() internal returns (uint256 id) {
        id = _offer(address(usdc), 10_000e6, address(weth), 10e18, 1_000, 90 days);
    }

    function test_F01_list_and_offer() public {
        assertEq(desk.liquidationThresholdBps(address(weth)), 8_000);
        assertEq(desk.liquidationThresholdBps(address(eve)), 0);
        vm.prank(governor);
        desk.listToken(address(weth), 7_500);
        assertEq(desk.liquidationThresholdBps(address(weth)), 7_500);
        uint256 id = _standard();
        assertEq(id, 1);
        ITermLoans.Loan memory l = desk.loan(id);
        assertEq(l.lender, lender);
        assertEq(l.principal, 10_000e6);
        assertEq(l.loanToken, address(usdc));
        assertEq(l.collateralToken, address(weth));
        assertEq(l.collateralAmount, 10e18);
        assertEq(l.aprBps, 1_000);
        assertEq(l.duration, 90 days);
        assertEq(l.borrower, address(0));
        assertEq(uint8(l.status), uint8(ITermLoans.Status.Open));
        assertEq(_bal(address(usdc), address(desk)), 10_000e6);
        assertEq(_bal(address(usdc), lender), 0);
        assertEq(_standard(), 2);
    }

    function test_F02_accept() public {
        uint256 id = _standard();
        _accept(id);
        ITermLoans.Loan memory l = desk.loan(id);
        assertEq(uint8(l.status), uint8(ITermLoans.Status.Active));
        assertEq(l.borrower, borrower);
        assertEq(l.startedAt, block.timestamp);
        assertEq(_bal(address(usdc), borrower), 10_000e6);
        assertEq(_bal(address(weth), address(desk)), 10e18);
        assertEq(_bal(address(weth), borrower), 0);
        assertFalse(desk.isLiquidatable(id));
    }

    function test_F03_repay() public {
        uint256 id = _standard();
        _accept(id);
        skip(60 days);
        uint256 want = 10_000e6 + _interest(10_000e6, 1_000, 60 days);
        assertApproxEqAbs(desk.owed(id), want, 1);
        uint256 lenderBefore = _bal(address(usdc), lender);
        uint256 deskBefore = _bal(address(usdc), address(desk));
        uint256 owed = desk.owed(id);
        assertTrue(_pay(borrower, id, false), "repay failed");
        // the payment reached the lender (or is held here for them)
        assertEq(_bal(address(usdc), lender) - lenderBefore + _bal(address(usdc), address(desk)) - deskBefore, owed);
        assertEq(_bal(address(weth), borrower), 10e18, "collateral not returned");
        assertEq(uint8(desk.loan(id).status), uint8(ITermLoans.Status.Repaid));
        assertFalse(_pay(borrower, id, false), "repaid twice");
    }

    function test_F04_repay_on_behalf() public {
        uint256 id = _standard();
        _accept(id);
        skip(10 days);
        assertTrue(_pay(carol, id, false), "repay by a third party failed");
        assertEq(_bal(address(weth), borrower), 10e18, "collateral must go to the borrower");
        assertEq(_bal(address(weth), carol), 0);
        assertEq(uint8(desk.loan(id).status), uint8(ITermLoans.Status.Repaid));
    }

    function test_F05_cancel_offer() public {
        uint256 id = _standard();
        vm.prank(lender);
        desk.cancelOffer(id);
        assertEq(_bal(address(usdc), lender), 10_000e6);
        assertEq(uint8(desk.loan(id).status), uint8(ITermLoans.Status.Cancelled));
        _fund(address(weth), borrower, 10e18);
        vm.prank(borrower);
        vm.expectRevert();
        desk.accept(id);
    }

    function test_F06_liquidate_overdue() public {
        uint256 id = _standard();
        _accept(id);
        skip(89 days);
        assertFalse(desk.isLiquidatable(id));
        assertFalse(_pay(liquidator, id, true), "liquidated before due date");
        skip(2 days);
        assertTrue(desk.isLiquidatable(id));
        uint256 lenderBefore = _bal(address(usdc), lender);
        uint256 deskBefore = _bal(address(usdc), address(desk));
        uint256 owed = desk.owed(id);
        assertApproxEqAbs(owed, 10_000e6 + _interest(10_000e6, 1_000, 91 days), 1);
        uint256 seize = _seize(id, owed);
        assertTrue(_pay(liquidator, id, true), "liquidation failed");
        assertApproxEqRel(_bal(address(weth), liquidator), seize, 1e12, "liquidator share");
        // the rest of the collateral went back to the borrower (or is held here for them)
        assertEq(_bal(address(weth), borrower) + _bal(address(weth), address(desk)), 10e18 - _bal(address(weth), liquidator));
        assertGt(10e18 - _bal(address(weth), liquidator), 4e18);
        assertEq(_bal(address(usdc), lender) - lenderBefore + _bal(address(usdc), address(desk)) - deskBefore, owed);
        assertEq(uint8(desk.loan(id).status), uint8(ITermLoans.Status.Liquidated));
    }

    function test_F07_liquidate_unhealthy() public {
        uint256 id = _standard();
        _accept(id);
        skip(1 days);
        assertFalse(desk.isLiquidatable(id));
        vm.prank(keeper);
        manual.setPrice(address(weth), 1_300e18); // $13k * 80% = $10.4k > owed
        assertFalse(desk.isLiquidatable(id));
        vm.prank(keeper);
        manual.setPrice(address(weth), 1_200e18); // $12k * 80% = $9.6k < owed
        assertTrue(desk.isLiquidatable(id));
        uint256 seize = _seize(id, desk.owed(id));
        assertTrue(_pay(liquidator, id, true), "liquidation failed");
        assertApproxEqRel(_bal(address(weth), liquidator), seize, 1e12, "liquidator share");
        assertEq(_bal(address(weth), borrower) + _bal(address(weth), address(desk)), 10e18 - _bal(address(weth), liquidator));
        assertEq(uint8(desk.loan(id).status), uint8(ITermLoans.Status.Liquidated));
    }

    function test_F08_usdt_loans_and_collateral() public {
        uint256 id = _offer(address(usdt), 5_000e6, address(wbtc), 1e8, 800, 30 days);
        _accept(id);
        assertEq(usdt.balanceOf(borrower), 5_000e6);
        skip(15 days);
        assertTrue(_pay(borrower, id, false), "USDT repay failed");
        assertEq(wbtc.balanceOf(borrower), 1e8);
        uint256 id2 = _offer(address(usdc), 1_000e6, address(usdt), 2_000e6, 500, 30 days);
        uint256 held = usdt.balanceOf(address(desk));
        _accept(id2);
        assertEq(usdt.balanceOf(address(desk)) - held, 2_000e6);
        skip(31 days);
        uint256 seize = _seize(id2, desk.owed(id2));
        uint256 before = usdt.balanceOf(borrower) + held;
        assertTrue(_pay(liquidator, id2, true), "liquidation with USDT collateral failed");
        assertApproxEqAbs(usdt.balanceOf(liquidator), seize, 2);
        assertApproxEqAbs(usdt.balanceOf(borrower) + usdt.balanceOf(address(desk)) - before, 2_000e6 - seize, 2);
    }

    function test_F09_accept_unhealthy_reverts() public {
        uint256 id = _offer(address(usdc), 10_000e6, address(weth), 5e18, 1_000, 90 days); // $10k * 80% < $10k
        _fund(address(weth), borrower, 5e18);
        vm.prank(borrower);
        vm.expectRevert();
        desk.accept(id);
        assertEq(uint8(desk.loan(id).status), uint8(ITermLoans.Status.Open));
    }
}
