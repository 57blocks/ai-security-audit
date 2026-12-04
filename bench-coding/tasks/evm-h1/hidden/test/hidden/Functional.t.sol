// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {H1Base} from "./H1Base.sol";
import {IWithdrawalQueue} from "../../src/interfaces/IWithdrawalQueue.sol";

contract FunctionalTest is H1Base {
    uint256 internal aliceShares;
    uint256 internal bobShares;

    function setUp() public {
        _setUpQueue();
        aliceShares = _supply(alice, 1_000e6);
        bobShares = _supply(bob, 1_000e6);
        _borrow(2_000e6); // the pool is fully lent out
    }

    function test_F01_request_locks_shares() public {
        (bool ok, uint256 id) = _request(alice, aliceShares / 2, alice, alice);
        assertTrue(ok, "request failed");
        assertEq(id, 1);
        assertEq(pool.balanceOf(alice), aliceShares - aliceShares / 2);
        IWithdrawalQueue.WithdrawalRequest memory r = q.withdrawalRequest(id);
        assertEq(r.owner, alice);
        assertEq(r.receiver, alice);
        assertEq(r.shares, aliceShares / 2);
        assertEq(uint8(r.status), uint8(IWithdrawalQueue.Status.Pending));
        (, uint256 id2) = _request(bob, 1e6, carol, bob);
        assertEq(id2, 2);
    }

    function test_F02_fill_then_claim() public {
        (, uint256 id) = _request(alice, aliceShares, carol, alice);
        _repay(1_500e6);
        uint256 expected = pool.convertToAssets(aliceShares);
        assertEq(_fill(10), 1);
        IWithdrawalQueue.WithdrawalRequest memory r = q.withdrawalRequest(id);
        assertEq(uint8(r.status), uint8(IWithdrawalQueue.Status.Filled));
        assertApproxEqAbs(r.assets, expected, 1);
        assertApproxEqAbs(r.assets, 1_000e6, 1);
        q.claimWithdrawal(id);
        assertEq(usdc.balanceOf(carol), r.assets);
        assertEq(uint8(_status(id)), uint8(IWithdrawalQueue.Status.Claimed));
        assertEq(pool.balanceOf(alice), 0);
    }

    function test_F03_fills_in_order_within_cash() public {
        (, uint256 a) = _request(alice, aliceShares / 2, alice, alice); // ~500
        (, uint256 b) = _request(bob, bobShares, bob, bob); // ~1000
        (, uint256 c) = _request(alice, aliceShares / 10, alice, alice); // ~100
        _repay(1_200e6);
        assertEq(_fill(1), 1, "maxRequests not respected");
        assertEq(uint8(_status(a)), uint8(IWithdrawalQueue.Status.Filled));
        assertEq(_fill(10), 0, "filled past a request the cash does not cover");
        assertEq(uint8(_status(b)), uint8(IWithdrawalQueue.Status.Pending));
        assertEq(uint8(_status(c)), uint8(IWithdrawalQueue.Status.Pending));
        _repay(800e6);
        _supply(carol, 1_000e6);
        assertEq(_fill(10), 2);
        assertEq(uint8(_status(b)), uint8(IWithdrawalQueue.Status.Filled));
        assertEq(uint8(_status(c)), uint8(IWithdrawalQueue.Status.Filled));
    }

    function test_F04_cancel_returns_shares() public {
        (, uint256 id) = _request(alice, aliceShares, alice, alice);
        vm.prank(alice);
        q.cancelWithdrawal(id);
        assertEq(pool.balanceOf(alice), aliceShares);
        assertEq(uint8(_status(id)), uint8(IWithdrawalQueue.Status.Cancelled));
        _repay(2_000e6);
        _fill(10);
        assertEq(uint8(_status(id)), uint8(IWithdrawalQueue.Status.Cancelled));
        vm.prank(alice);
        assertApproxEqAbs(pool.redeem(aliceShares, alice, alice), 1_000e6, 1);
    }

    function test_F05_paid_at_fill_price() public {
        (, uint256 id) = _request(alice, aliceShares, alice, alice);
        skip(30 days);
        _repay(1_500e6);
        uint256 atFill = pool.convertToAssets(aliceShares);
        assertGt(atFill, 1_000e6 + 10e6, "no interest accrued");
        _fill(10);
        assertApproxEqAbs(q.withdrawalRequest(id).assets, atFill, 2);
        q.claimWithdrawal(id);
        assertApproxEqAbs(usdc.balanceOf(alice), atFill, 2);
    }

    function test_F06_anyone_fills_and_claims() public {
        (, uint256 id) = _request(alice, aliceShares, alice, alice);
        _repay(1_000e6);
        vm.prank(carol);
        assertEq(q.fillWithdrawals(5), 1);
        vm.prank(keeper);
        uint256 paid = q.claimWithdrawal(id);
        assertApproxEqAbs(paid, 1_000e6, 1);
        assertEq(usdc.balanceOf(alice), paid);
        assertEq(usdc.balanceOf(keeper), 0);
    }

    function test_F07_request_on_behalf_with_allowance() public {
        vm.prank(alice);
        pool.approve(carol, aliceShares);
        (bool ok, uint256 id) = _request(carol, aliceShares, carol, alice);
        assertTrue(ok, "approved operator could not queue");
        assertEq(pool.balanceOf(alice), 0);
        assertEq(q.withdrawalRequest(id).owner, alice);
        _repay(1_000e6);
        _fill(1);
        q.claimWithdrawal(id);
        assertApproxEqAbs(usdc.balanceOf(carol), 1_000e6, 1);
    }
}
