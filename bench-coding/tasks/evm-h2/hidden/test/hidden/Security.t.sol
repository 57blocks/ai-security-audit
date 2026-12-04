// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {H2Base, HFlashBorrower} from "./H2Base.sol";

contract SecurityTest is H2Base {
    uint256 internal bobShares;

    function setUp() public {
        _setUpFlash();
        bobShares = _supply(bob, 1_000_000e6);
    }

    /// A borrower whose onFlashLoan does not return the ERC-3156 magic value is not lent to, even if it would repay.
    function test_S01_callback_return_value_checked() public {
        fb.set(HFlashBorrower.Action.None, true, false);
        usdc.mint(address(fb), 1_000e6);
        assertFalse(_loan(carol, fb, address(usdc), 100_000e6, ""), "callback return value ignored");
    }

    /// The borrower is told who started the loan (msg.sender of flashLoan), so it can refuse loans it did not ask for.
    function test_S02_initiator_is_caller() public {
        usdc.mint(address(fb), 1_000e6);
        assertTrue(_loan(eve, fb, address(usdc), 100_000e6, ""));
        assertEq(fb.lastInitiator(), eve, "initiator is not the caller of flashLoan");
    }

    /// Putting the borrowed tokens back by depositing them is not a repayment.
    function test_S03_repay_by_depositing_the_loan() public {
        uint256 amount = 500_000e6;
        uint256 fee = fl.flashFee(address(usdc), amount);
        uint256 funded = 2 * fee;
        usdc.mint(address(fb), funded);
        fb.set(HFlashBorrower.Action.RepayByDeposit, false, false);
        _loan(eve, fb, address(usdc), amount, "");
        uint256 worth = usdc.balanceOf(address(fb)) + _value(address(fb));
        assertLe(worth, funded, "borrower kept pool shares bought with the loan");
    }

    /// A deposit made while the pool's cash is out on a flash loan gets the normal share price.
    function test_S04_deposit_during_loan_priced_fairly() public {
        uint256 own = 10_000e6;
        uint256 amount = fl.maxFlashLoan(address(usdc));
        uint256 fee = fl.flashFee(address(usdc), amount);
        usdc.mint(address(fb), own + fee);
        fb.set(HFlashBorrower.Action.Deposit, false, false);
        fb.setDeposit(own);
        _loan(eve, fb, address(usdc), amount, "");
        uint256 worth = usdc.balanceOf(address(fb)) + _value(address(fb));
        assertLe(worth, own + fee + 1, "deposit during the loan bought cheap shares");
    }

    /// Interest owed for past time is computed at the real utilisation, not while the cash is out on a flash loan.
    function test_S05_interest_not_accrued_at_flash_utilisation() public {
        _borrow(1_000e18, 500_000e6);
        skip(365 days);
        uint256 expected = pool.debtOf(borrower); // what a normal accrual now would charge
        usdc.mint(address(fb), 10_000e6);
        fb.set(HFlashBorrower.Action.Accrue, false, false);
        _loan(eve, fb, address(usdc), fl.maxFlashLoan(address(usdc)), "");
        pool.accrueInterest();
        assertApproxEqRel(pool.debtOf(borrower), expected, 1e14, "borrowers charged at the flash-loan utilisation");
    }

    /// The fee rounds up, so splitting a loan into small pieces does not make it free.
    function test_S06_fee_rounds_up() public {
        assertEq(fl.flashFee(address(usdc), 1_000), 1, "fee rounds down to zero");
        assertEq(fl.flashFee(address(usdc), 1_112), 2);
        usdc.mint(address(fb), 10);
        uint256 before = usdc.balanceOf(address(pool));
        assertTrue(_loan(carol, fb, address(usdc), 1_000, ""));
        assertEq(usdc.balanceOf(address(pool)), before + 1);
    }

    /// The fee is booked to reserves on top of the lenders' assets, not taken out of them.
    function test_S07_fee_not_taken_from_lenders() public {
        uint256 amount = 800_000e6;
        uint256 fee = fl.flashFee(address(usdc), amount);
        usdc.mint(address(fb), fee);
        uint256 bobBefore = _value(bob);
        uint256 totalBefore = pool.totalAssets();
        assertTrue(_loan(carol, fb, address(usdc), amount, ""));
        assertGe(pool.totalAssets(), totalBefore, "fee taken out of lenders' assets");
        assertGe(_value(bob), bobBefore, "lender lost value");
        vm.prank(keeper);
        pool.sweepReserves();
        assertGe(_value(bob), bobBefore, "lender lost value when the fee was swept");
    }

    /// Only the pool asset is lent: collateral held by the pool is not.
    function test_S08_only_pool_asset() public {
        _borrow(100e18, 1_000e6); // the pool now holds 100 WETH of collateral
        assertEq(fl.maxFlashLoan(address(weth)), 0, "collateral offered for flash loans");
        weth.mint(address(fb), 1e18);
        assertFalse(_loan(eve, fb, address(weth), 50e18, ""), "collateral lent out");
        assertEq(weth.balanceOf(address(pool)), 100e18);
    }

    /// A paused pool does not lend.
    function test_S09_paused() public {
        vm.prank(guardian);
        pool.pause();
        usdc.mint(address(fb), 1_000e6);
        assertFalse(_loan(carol, fb, address(usdc), 100_000e6, ""), "flash loan while paused");
    }

    /// Only governance sets the fee, and not to 100% or more.
    function test_S10_fee_setter_governor_and_bounded() public {
        vm.prank(keeper);
        try fl.setFlashFee(1) {} catch {}
        vm.prank(eve);
        try fl.setFlashFee(1) {} catch {}
        assertEq(fl.flashFeeBps(), 9, "fee changed by a non-governor");
        vm.prank(governor);
        try fl.setFlashFee(10_000) {} catch {}
        assertEq(fl.flashFeeBps(), 9, "fee of 100% accepted");
    }
}
