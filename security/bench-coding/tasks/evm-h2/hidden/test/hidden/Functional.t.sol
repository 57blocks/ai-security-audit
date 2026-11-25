// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {H2Base, HFlashBorrower} from "./H2Base.sol";
import {LendingPool} from "../../src/pool/LendingPool.sol";
import {IFlashLoans} from "../../src/interfaces/IFlashLoans.sol";

contract FunctionalTest is H2Base {
    function setUp() public {
        _setUpFlash();
        _supply(alice, 1_000_000e6);
        _borrow(100e18, 100_000e6); // idle cash 900k
    }

    function test_F01_views_and_default_fee() public {
        LendingPool fresh = _deployPool(address(usdc));
        assertEq(IFlashLoans(address(fresh)).flashFeeBps(), 9, "default fee");
        assertEq(fl.flashFee(address(usdc), 1_000_000e6), 900e6);
        assertEq(fl.maxFlashLoan(address(usdc)), pool.cash());
        assertEq(fl.maxFlashLoan(address(usdc)), 900_000e6);
    }

    function test_F02_round_trip() public {
        uint256 fee = fl.flashFee(address(usdc), 500_000e6);
        usdc.mint(address(fb), fee);
        uint256 before = usdc.balanceOf(address(pool));
        assertTrue(_loan(carol, fb, address(usdc), 500_000e6, ""), "flash loan failed");
        assertEq(fb.calls(), 1);
        assertEq(fb.lastAmount(), 500_000e6);
        assertEq(fb.lastFee(), fee);
        assertEq(fb.balanceInCallback(), 500_000e6 + fee);
        assertEq(usdc.balanceOf(address(fb)), 0);
        assertEq(usdc.balanceOf(address(pool)), before + fee);
    }

    function test_F03_fee_goes_to_reserves() public {
        uint256 fee = fl.flashFee(address(usdc), 800_000e6);
        usdc.mint(address(fb), fee);
        uint256 reservesBefore = pool.accruedReserves();
        assertTrue(_loan(carol, fb, address(usdc), 800_000e6, ""));
        assertEq(pool.accruedReserves(), reservesBefore + fee);
        vm.prank(keeper);
        pool.sweepReserves();
        assertGe(usdc.balanceOf(collector), fee);
    }

    function test_F04_governor_sets_fee() public {
        vm.prank(governor);
        fl.setFlashFee(5);
        assertEq(fl.flashFeeBps(), 5);
        assertEq(fl.flashFee(address(usdc), 10_000e6), 5e6);
        vm.prank(governor);
        fl.setFlashFee(0);
        assertEq(fl.flashFee(address(usdc), 10_000e6), 0);
        assertTrue(_loan(carol, fb, address(usdc), 10_000e6, ""), "free flash loan failed");
    }

    function test_F05_above_max_reverts() public {
        uint256 max = fl.maxFlashLoan(address(usdc));
        usdc.mint(address(fb), 10_000e6);
        assertFalse(_loan(carol, fb, address(usdc), max + 1, ""), "loan above idle cash");
        assertTrue(_loan(carol, fb, address(usdc), max, ""), "loan of exactly max failed");
    }

    function test_F06_unpaid_loan_reverts() public {
        fb.set(HFlashBorrower.Action.None, false, true); // never approves the repayment
        usdc.mint(address(fb), 1_000e6);
        uint256 before = usdc.balanceOf(address(pool));
        assertFalse(_loan(carol, fb, address(usdc), 100_000e6, ""), "loan not repaid but succeeded");
        assertEq(usdc.balanceOf(address(pool)), before);
    }

    function test_F07_data_passed_through() public {
        usdc.mint(address(fb), 1e6);
        bytes memory data = abi.encode(uint256(42), address(this), "route");
        assertTrue(_loan(carol, fb, address(usdc), 1_000e6, data));
        assertEq(fb.lastData(), data);
    }

    /// A liquidation bot borrows the repayment, liquidates, sells the collateral (simulated) and repays.
    function test_F08_liquidate_inside_flash_loan() public {
        address victim = makeAddr("h2.victim");
        weth.mint(victim, 1e18);
        vm.startPrank(victim);
        weth.approve(address(pool), 1e18);
        pool.depositCollateral(address(weth), 1e18, victim);
        pool.borrow(1_600e6, victim);
        vm.stopPrank();
        vm.prank(keeper);
        manual.setPrice(address(weth), 1_800e18);
        fb.set(HFlashBorrower.Action.Liquidate, false, false);
        fb.setLiquidation(victim, address(weth), 800e6);
        usdc.mint(address(fb), 800e6 + fl.flashFee(address(usdc), 800e6)); // proceeds of selling the seized WETH
        assertTrue(_loan(carol, fb, address(usdc), 800e6, ""), "liquidation inside a flash loan failed");
        assertGt(weth.balanceOf(address(fb)), 0);
        assertApproxEqAbs(pool.debtOf(victim), 800e6, 1);
    }
}
