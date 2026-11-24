// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import {HBase, HToken} from "./HBase.sol";
import {LendingPool} from "../../src/pool/LendingPool.sol";
import {IWithdrawalQueue} from "../../src/interfaces/IWithdrawalQueue.sol";

abstract contract H1Base is HBase {
    IWithdrawalQueue internal q;
    address internal borrower = makeAddr("h1.borrower");

    function _setUpQueue() internal {
        _deployCore();
        pool = _deployPool(address(usdc));
        _list(pool);
        q = IWithdrawalQueue(address(pool));
    }

    function _list(LendingPool p) internal {
        vm.prank(governor);
        p.setCollateral(address(weth), 8_000, 8_500, 500, 1_000_000e18);
    }

    function _supply(address who, uint256 amount) internal returns (uint256 shares) {
        HToken(pool.asset()).mint(who, amount);
        vm.startPrank(who);
        IERC20(pool.asset()).approve(address(pool), amount);
        shares = pool.deposit(amount, who);
        vm.stopPrank();
    }

    /// `borrower` posts plenty of WETH and borrows `amount` of the pool asset.
    function _borrow(uint256 amount) internal {
        weth.mint(borrower, 1_000e18);
        vm.startPrank(borrower);
        weth.approve(address(pool), 1_000e18);
        pool.depositCollateral(address(weth), 1_000e18, borrower);
        pool.borrow(amount, borrower);
        vm.stopPrank();
    }

    function _repay(uint256 amount) internal {
        HToken(pool.asset()).mint(borrower, amount);
        vm.startPrank(borrower);
        IERC20(pool.asset()).approve(address(pool), amount);
        pool.repay(amount, borrower);
        vm.stopPrank();
    }

    function _request(address caller, uint256 shares, address receiver, address owner)
        internal
        returns (bool ok, uint256 id)
    {
        vm.prank(caller);
        try q.requestRedeem(shares, receiver, owner) returns (uint256 i) {
            (ok, id) = (true, i);
        } catch {}
    }

    function _fill(uint256 n) internal returns (uint256 filled) {
        vm.prank(keeper);
        filled = q.fillWithdrawals(n);
    }

    function _status(uint256 id) internal view returns (IWithdrawalQueue.Status) {
        return q.withdrawalRequest(id).status;
    }

    function _value(address who) internal view returns (uint256) {
        return pool.convertToAssets(pool.balanceOf(who));
    }
}
