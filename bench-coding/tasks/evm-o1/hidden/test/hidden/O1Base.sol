// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import {HBase} from "./HBase.sol";
import {BackstopFund} from "../../src/backstop/BackstopFund.sol";
import {IProtocolRegistry} from "../../src/interfaces/IProtocolRegistry.sol";

abstract contract O1Base is HBase {
    BackstopFund internal fund;
    address internal poolSink = makeAddr("o1.pool");

    function _setUpFund() internal {
        _deployCore();
        fund = new BackstopFund(IProtocolRegistry(address(registry)), IERC20(address(usdc)));
        vm.prank(governor);
        registry.registerModule(keccak256("harbor.module.backstop-fund"), address(fund));
    }

    function _deposit(address who, uint256 amount) internal returns (uint256 shares) {
        usdc.mint(who, amount);
        vm.startPrank(who);
        usdc.approve(address(fund), amount);
        shares = fund.deposit(amount);
        vm.stopPrank();
    }

    function _tryDeposit(address who, uint256 amount) internal returns (bool ok) {
        usdc.mint(who, amount);
        vm.startPrank(who);
        usdc.approve(address(fund), amount);
        try fund.deposit(amount) {
            ok = true;
        } catch {
            ok = false;
        }
        usdc.approve(address(fund), 0);
        vm.stopPrank();
    }

    /// Revenue arrives as a plain transfer.
    function _revenue(uint256 amount) internal {
        usdc.mint(treasury, amount);
        vm.prank(treasury);
        usdc.transfer(address(fund), amount);
    }

    function _request(address who, uint256 assets) internal {
        vm.prank(who);
        fund.requestWithdraw(assets);
    }

    function _withdraw(address who) internal returns (uint256 got) {
        uint256 before = usdc.balanceOf(who);
        vm.prank(who);
        fund.withdraw();
        got = usdc.balanceOf(who) - before;
    }

    function _tryWithdraw(address who) internal returns (bool ok, uint256 got) {
        uint256 before = usdc.balanceOf(who);
        vm.prank(who);
        try fund.withdraw() {
            ok = true;
        } catch {
            ok = false;
        }
        got = usdc.balanceOf(who) - before;
    }

    /// Requests `assets`, waits into the window and withdraws.
    function _exit(address who, uint256 assets) internal returns (uint256 got) {
        _request(who, assets);
        skip(fund.COOLDOWN() + 1 hours);
        got = _withdraw(who);
    }

    function _cover(uint256 amount) internal {
        vm.prank(governor);
        fund.cover(amount, poolSink);
    }
}
