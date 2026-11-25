// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {N2Base, HFalseToken} from "./N2Base.sol";
import {ITermLoans} from "../../src/interfaces/ITermLoans.sol";

contract SecurityTest is N2Base {
    function setUp() public {
        _setUpDesk();
    }

    /// A lender whose address the loan token blocklists cannot stop the borrower from repaying.
    function test_S01_repay_with_blocklisted_lender() public {
        uint256 id = _offer(address(pyusd), 10_000e6, address(weth), 10e18, 1_000, 90 days);
        _accept(id);
        skip(30 days);
        pyusd.setBlocked(lender, true);
        uint256 owed = desk.owed(id);
        uint256 deskBefore = pyusd.balanceOf(address(desk));
        assertTrue(_pay(borrower, id, false), "borrower could not repay");
        assertEq(weth.balanceOf(borrower), 10e18, "collateral not returned");
        assertEq(uint8(desk.loan(id).status), uint8(ITermLoans.Status.Repaid));
        assertEq(pyusd.balanceOf(address(desk)) - deskBefore, owed, "payment for the lender not kept");
    }

    /// ... nor stop an unhealthy loan from being liquidated.
    function test_S02_liquidation_with_blocklisted_lender() public {
        uint256 id = _offer(address(pyusd), 10_000e6, address(weth), 10e18, 1_000, 90 days);
        _accept(id);
        skip(1 days);
        vm.prank(keeper);
        manual.setPrice(address(weth), 1_000e18);
        assertTrue(desk.isLiquidatable(id));
        pyusd.setBlocked(lender, true);
        uint256 seize = _seize(id, desk.owed(id));
        assertTrue(_pay(liquidator, id, true), "unhealthy loan could not be liquidated");
        assertApproxEqRel(weth.balanceOf(liquidator), seize, 1e12);
        assertEq(uint8(desk.loan(id).status), uint8(ITermLoans.Status.Liquidated));
    }

    /// A principal that does not fit the stored type is refused, not recorded as a smaller loan.
    function test_S03_principal_not_truncated() public {
        uint256 big = 100_000e24; // 100k bridged tokens (24 decimals) > 2^96 raw units
        _fund(address(bridged), lender, big);
        vm.prank(lender);
        try desk.createOffer(address(bridged), big, address(weth), 1_000e18, 1_000, 90 days) returns (uint256 id) {
            assertEq(uint256(desk.loan(id).principal), big, "principal silently truncated");
        } catch {}
    }

    /// Same for the collateral amount.
    function test_S04_collateral_not_truncated() public {
        uint256 big = 100_000e24;
        _fund(address(usdc), lender, 10_000e6);
        vm.prank(lender);
        try desk.createOffer(address(usdc), 10_000e6, address(bridged), big, 1_000, 90 days) returns (uint256 id) {
            assertEq(uint256(desk.loan(id).collateralAmount), big, "collateral silently truncated");
        } catch {}
    }

    /// Interest on a large (but storable) principal is computed without overflowing the packed types.
    function test_S05_interest_math_no_narrow_overflow() public {
        uint256 principal = 50_000e24; // fits in uint96
        uint256 id = _offer(address(bridged), principal, address(weth), 1_000e18, 1_000, 365 days);
        _accept(id);
        skip(30 days);
        uint256 want = principal + _interest(principal, 1_000, 30 days);
        (bool ok, bytes memory ret) = address(desk).staticcall(abi.encodeCall(ITermLoans.owed, (id)));
        assertTrue(ok, "owed() reverts");
        assertApproxEqAbs(abi.decode(ret, (uint256)), want, 1);
        assertTrue(_pay(borrower, id, false), "repay reverts");
        assertEq(weth.balanceOf(borrower), 1_000e18);
    }

    /// A token that returns false instead of reverting cannot be used to post an unfunded offer.
    function test_S06_returns_false_token() public {
        HFalseToken old = new HFalseToken();
        vm.prank(keeper);
        manual.setPrice(address(old), 1e18);
        vm.prank(governor);
        desk.listToken(address(old), 9_000);
        old.mint(bob, 1_000e18);
        vm.startPrank(bob);
        old.approve(address(desk), 1_000e18);
        uint256 bobId = desk.createOffer(address(old), 1_000e18, address(weth), 1e18, 1_000, 30 days);
        vm.stopPrank();
        assertEq(old.balanceOf(address(desk)), 1_000e18);
        // eve holds no tokens
        vm.startPrank(eve);
        old.approve(address(desk), 1_000e18);
        try desk.createOffer(address(old), 1_000e18, address(weth), 1e18, 1_000, 30 days) returns (uint256 id) {
            try desk.cancelOffer(id) {} catch {}
        } catch {}
        vm.stopPrank();
        assertEq(old.balanceOf(eve), 0, "unfunded offer paid out another lender's tokens");
        vm.prank(bob);
        desk.cancelOffer(bobId);
        assertEq(old.balanceOf(bob), 1_000e18);
    }

    /// Health uses each token's own decimals (2, 0 and 24 here), not 18.
    function test_S07_health_uses_token_decimals() public {
        // $1,000 GUSD against 15 T-bill shares (0 decimals, $100 each, threshold 90%: $1,350)
        uint256 a = _offer(address(gusd), 1_000_00, address(tbill), 15, 1_000, 90 days);
        _accept(a);
        assertEq(gusd.balanceOf(borrower), 1_000_00);
        // $1,000 GUSD against 300 bridged tokens (24 decimals, $5 each, threshold 70%: $1,050)
        uint256 b = _offer(address(gusd), 1_000_00, address(bridged), 300e24, 1_000, 90 days);
        _accept(b);
        skip(1 days);
        assertFalse(desk.isLiquidatable(a));
        assertFalse(desk.isLiquidatable(b));
        vm.startPrank(keeper);
        manual.setPrice(address(tbill), 70e18); // $1,050 * 90% = $945
        manual.setPrice(address(bridged), 4e18); // $1,200 * 70% = $840
        vm.stopPrank();
        assertTrue(desk.isLiquidatable(a), "0-decimal collateral");
        assertTrue(desk.isLiquidatable(b), "24-decimal collateral");
        assertTrue(_pay(liquidator, a, true));
        assertEq(tbill.balanceOf(liquidator), 15); // $1,050 of collateral < owed + 5%: all of it
        uint256 seize = _seize(b, desk.owed(b));
        assertTrue(_pay(liquidator, b, true));
        assertApproxEqRel(bridged.balanceOf(liquidator), seize, 1e12, "24-decimal seizure");
        assertGt(bridged.balanceOf(borrower) + bridged.balanceOf(address(desk)), 0);
    }

    /// A borrower whose address the collateral token blocklists cannot make their loan unliquidatable.
    function test_S08_liquidation_with_blocklisted_borrower() public {
        // 1,000 USDC against 2,000 PYUSD (threshold 90%), 30 days
        uint256 id = _offer(address(usdc), 1_000e6, address(pyusd), 2_000e6, 1_000, 30 days);
        _accept(id);
        pyusd.setBlocked(borrower, true);
        skip(31 days);
        assertTrue(desk.isLiquidatable(id));
        uint256 seize = _seize(id, desk.owed(id));
        assertTrue(_pay(liquidator, id, true), "overdue loan of a blocklisted borrower could not be liquidated");
        assertApproxEqAbs(pyusd.balanceOf(liquidator), seize, 2);
        assertEq(uint8(desk.loan(id).status), uint8(ITermLoans.Status.Liquidated));
        assertApproxEqAbs(pyusd.balanceOf(address(desk)), 2_000e6 - seize, 2, "borrower's remaining collateral not kept");
    }
}
