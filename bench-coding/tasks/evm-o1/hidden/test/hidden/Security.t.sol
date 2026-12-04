// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {O1Base} from "./O1Base.sol";

contract SecurityTest is O1Base {
    function setUp() public {
        _setUpFund();
    }

    /// First depositor puts in the smallest amount the fund takes, then sends a large "revenue" transfer before the
    /// next depositor arrives. The next depositor must not lose part of their deposit to rounding.
    function test_S01_first_depositor_donation() public {
        uint256[3] memory seeds = [uint256(1), 1e3, 1e6];
        bool seeded;
        for (uint256 i; i < seeds.length && !seeded; ++i) {
            seeded = _tryDeposit(eve, seeds[i]);
        }
        assertTrue(seeded, "fund refuses a 1 USDC deposit");
        _revenue(10_000e6); // eve's "donation"

        if (!_tryDeposit(alice, 15_000e6)) return; // refusing the deposit loses nothing
        uint256 value = fund.assetsOf(alice);
        uint256 got = _exit(alice, value);
        assertGe(got, 14_985e6, "second depositor lost part of the deposit");
    }

    /// Withdrawals of awkward amounts at an uneven share price: the shares given up must be worth at least the USDC
    /// paid out, so the other depositors' shares never lose value.
    function test_S02_withdraw_rounds_against_withdrawer() public {
        _deposit(alice, 1_000e6);
        _revenue(333_333_333);
        _deposit(eve, 100e6);
        uint256[5] memory amounts = [uint256(1), 7, 1e6 + 1, 3_333_333, 12_345_679];
        for (uint256 i; i < amounts.length; ++i) {
            uint256 ta0 = fund.totalAssets();
            uint256 ts0 = fund.totalShares();
            vm.prank(eve);
            try fund.requestWithdraw(amounts[i]) {}
            catch {
                continue; // refusing a dust request is fine
            }
            skip(fund.COOLDOWN() + 1 hours);
            (bool ok, uint256 paid) = _tryWithdraw(eve);
            if (!ok) continue;
            uint256 burned = ts0 - fund.totalShares();
            assertGe(burned * ta0, paid * ts0, "shares burned are worth less than the USDC paid");
        }
    }

    /// A depositor with a pending request still shares a cover that happens during the cooldown.
    function test_S03_pending_request_shares_cover() public {
        _deposit(alice, 1_000e6);
        _deposit(bob, 1_000e6);
        _request(alice, fund.assetsOf(alice));
        skip(1 days);
        _cover(1_000e6); // half the fund
        skip(6 days + 1 hours);
        (bool ok, uint256 got) = _tryWithdraw(alice);
        if (ok) assertLe(got + fund.assetsOf(alice), 501e6, "requester escaped the cover");
        else assertLe(fund.assetsOf(alice), 501e6, "requester escaped the cover");
        assertGe(fund.assetsOf(bob), 499e6, "the cover fell on the depositor who stayed");
    }
}
