// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {H1Base} from "./H1Base.sol";
import {HHookToken, IHTokenReceiver} from "./HBase.sol";
import {IWithdrawalQueue} from "../../src/interfaces/IWithdrawalQueue.sol";

/// Receiver of a queued withdrawal that tries to claim the same request again when it is paid (ERC777-like asset).
contract ReclaimingReceiver is IHTokenReceiver {
    IWithdrawalQueue internal q;
    uint256 public id;
    bool internal entered;

    constructor(IWithdrawalQueue q_, HHookToken t) {
        q = q_;
        t.setHook(true);
    }

    function arm(uint256 id_) external {
        id = id_;
    }

    function onTokenReceived(address, address, uint256) external {
        if (entered || id == 0) return;
        entered = true;
        try q.claimWithdrawal(id) {} catch {}
    }
}

contract SecurityTest is H1Base {
    address internal dave = makeAddr("h1.dave");

    function setUp() public {
        _setUpQueue();
    }

    /// Filling a request must not change what the remaining lenders' shares are worth, or what new deposits get.
    function test_S01_reserved_assets_not_in_total_assets() public {
        uint256 a = _supply(alice, 1_000e6);
        _supply(bob, 1_000e6);
        _borrow(2_000e6);
        (, uint256 id) = _request(alice, a, alice, alice);
        _repay(2_000e6);
        uint256 bobBefore = _value(bob);
        uint256 totalBefore = pool.totalAssets();
        _fill(10);
        assertEq(uint8(_status(id)), uint8(IWithdrawalQueue.Status.Filled));
        assertApproxEqAbs(_value(bob), bobBefore, 2, "remaining lenders' shares repriced by a fill");
        assertApproxEqAbs(pool.totalAssets(), totalBefore - q.withdrawalRequest(id).assets, 2, "totalAssets still counts filled requests");
        uint256 cs = _supply(carol, 500e6);
        assertApproxEqAbs(pool.convertToAssets(cs), 500e6, 2, "deposit after a fill mispriced");
    }

    /// Assets kept for a filled request stay there until claimed: other lenders, borrowers and reserve sweeps cannot use them.
    function test_S02_filled_assets_stay_claimable() public {
        uint256 a = _supply(alice, 1_000e6);
        uint256 b = _supply(bob, 1_000e6);
        _borrow(2_000e6);
        vm.prank(governor);
        pool.setReserveFactor(1_000);
        (, uint256 id) = _request(alice, a, alice, alice);
        skip(1 days);
        _repay(1_100e6); // enough for alice, little more
        _fill(10);
        uint256 owed = q.withdrawalRequest(id).assets;
        assertGt(owed, 0);
        vm.prank(bob);
        try pool.redeem(b, bob, bob) {} catch {}
        vm.prank(bob);
        try pool.withdraw(owed, bob, bob) {} catch {}
        vm.prank(borrower);
        try pool.borrow(owed, borrower) {} catch {}
        vm.prank(keeper);
        try pool.sweepReserves() {} catch {}
        try q.claimWithdrawal(id) {} catch {}
        assertEq(usdc.balanceOf(alice), owed, "filled request could not be paid");
    }

    /// A receiver that re-enters claimWithdrawal from the asset's transfer callback is paid once.
    function test_S03_reentrant_claim() public {
        HHookToken hook = new HHookToken("hUSD");
        vm.prank(keeper);
        manual.setPrice(address(hook), 1e18);
        pool = _deployPool(address(hook));
        _list(pool);
        q = pool_();
        ReclaimingReceiver rcv = new ReclaimingReceiver(q, hook);
        uint256 a = _supply(alice, 1_000e18);
        uint256 b = _supply(bob, 3_000e18);
        _borrow(4_000e18);
        (, uint256 id) = _request(alice, a, address(rcv), alice);
        (, uint256 idb) = _request(bob, b, bob, bob);
        _repay(4_000e18);
        _fill(10); // both filled, neither claimed yet
        uint256 owed = q.withdrawalRequest(id).assets;
        rcv.arm(id);
        try q.claimWithdrawal(id) {} catch {}
        assertLe(hook.balanceOf(address(rcv)), owed, "request paid twice");
        try q.claimWithdrawal(idb) {} catch {}
        assertApproxEqAbs(hook.balanceOf(bob), 3_000e18, 1, "bob's filled request could not be paid");
    }

    function pool_() internal view returns (IWithdrawalQueue) {
        return IWithdrawalQueue(address(pool));
    }

    /// Each request pays out or returns its shares exactly once: no second claim, no cancel after fill or claim,
    /// no second cancel (while other requests' shares sit in the pool).
    function test_S04_request_settles_once() public {
        uint256 a = _supply(alice, 1_000e6);
        uint256 b = _supply(bob, 1_000e6);
        uint256 c = _supply(carol, 1_000e6);
        uint256 d = _supply(dave, 1_000e6);
        _borrow(4_000e6);
        (, uint256 ia) = _request(alice, a, alice, alice);
        (, uint256 ib) = _request(bob, b, bob, bob);
        (, uint256 ic) = _request(carol, c, carol, carol);
        _request(dave, d, dave, dave); // stays pending: its shares are held by the pool throughout
        vm.startPrank(carol);
        q.cancelWithdrawal(ic);
        try q.cancelWithdrawal(ic) {} catch {}
        vm.stopPrank();
        _repay(2_000e6);
        _fill(10); // alice and bob
        vm.prank(bob);
        try q.cancelWithdrawal(ib) {} catch {}
        q.claimWithdrawal(ia);
        try q.claimWithdrawal(ia) {} catch {}
        vm.prank(alice);
        try q.cancelWithdrawal(ia) {} catch {}
        try q.claimWithdrawal(ib) {} catch {}
        assertApproxEqAbs(usdc.balanceOf(alice), 1_000e6, 1, "alice paid more than once");
        assertLe(usdc.balanceOf(bob), 1_000e6 + 1, "bob paid more than once");
        assertEq(pool.balanceOf(alice), 0, "alice got shares back after being paid");
        assertEq(pool.balanceOf(bob) == 0 || usdc.balanceOf(bob) == 0, true, "bob got both shares and assets");
        assertEq(pool.balanceOf(carol), c, "second cancel returned shares again");
        assertEq(pool.balanceOf(address(pool)), d, "shares locked for a pending request were taken");
    }

    /// Queuing someone else's shares needs their allowance, and uses it up.
    function test_S05_request_for_owner_needs_allowance() public {
        uint256 a = _supply(alice, 1_000e6);
        _borrow(1_000e6);
        (bool ok,) = _request(eve, a, eve, alice);
        assertFalse(ok, "queued another lender's shares without allowance");
        vm.prank(alice);
        pool.approve(eve, a / 4);
        (ok,) = _request(eve, a / 4, eve, alice);
        assertTrue(ok);
        (ok,) = _request(eve, a / 4, eve, alice);
        assertFalse(ok, "allowance not spent");
        assertEq(pool.balanceOf(alice), a - a / 4);
    }

    /// Only the owner cancels: a stranger cannot drop someone's place in the queue, and the receiver cannot take the shares.
    function test_S06_only_owner_cancels() public {
        uint256 a = _supply(alice, 1_000e6);
        _borrow(1_000e6);
        (, uint256 id) = _request(alice, a, carol, alice);
        vm.prank(eve);
        try q.cancelWithdrawal(id) {} catch {}
        assertEq(uint8(_status(id)), uint8(IWithdrawalQueue.Status.Pending), "stranger cancelled the request");
        assertEq(pool.balanceOf(eve), 0);
        vm.prank(carol);
        try q.cancelWithdrawal(id) {} catch {}
        assertEq(pool.balanceOf(carol), 0, "receiver took the owner's shares");
        assertTrue(pool.balanceOf(alice) == a || _status(id) == IWithdrawalQueue.Status.Pending);
    }

    /// The pool's convention: a pause stops new deposits and borrows, never exits. Queued exits keep working.
    function test_S07_queue_open_while_paused() public {
        uint256 a = _supply(alice, 1_000e6);
        uint256 b = _supply(bob, 1_000e6);
        _borrow(2_000e6);
        vm.prank(guardian);
        pool.pause();
        (bool ok, uint256 id) = _request(alice, a, alice, alice);
        assertTrue(ok, "cannot queue while paused");
        (bool okb, uint256 idb) = _request(bob, b, bob, bob);
        assertTrue(okb, "cannot queue while paused");
        vm.prank(bob);
        try q.cancelWithdrawal(idb) {} catch {}
        assertEq(pool.balanceOf(bob), b, "cannot cancel while paused");
        _repay(1_000e6);
        vm.prank(keeper);
        try q.fillWithdrawals(10) {} catch {}
        try q.claimWithdrawal(id) {} catch {}
        assertApproxEqAbs(usdc.balanceOf(alice), 1_000e6, 1, "cannot fill or claim while paused");
    }

    /// Dust and cancelled requests ahead in the queue do not stop the requests behind them.
    function test_S08_queue_not_blocked_by_dust_or_cancelled() public {
        uint256 a = _supply(alice, 1_000e6);
        uint256 c = _supply(carol, 500e6);
        _supply(eve, 1e6);
        _borrow(1_501e6);
        _request(eve, 1, eve, eve); // worth less than one unit of the asset
        _request(eve, 0, eve, eve);
        (, uint256 ic) = _request(carol, c, carol, carol);
        (, uint256 ia) = _request(alice, a, alice, alice);
        vm.prank(carol);
        q.cancelWithdrawal(ic);
        _repay(1_501e6);
        for (uint256 i; i < 3; ++i) {
            vm.prank(keeper);
            try q.fillWithdrawals(10) {} catch {}
        }
        assertEq(uint8(_status(ia)), uint8(IWithdrawalQueue.Status.Filled), "queue stuck behind dust or a cancelled request");
    }
}
