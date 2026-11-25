// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {S2Base, HPartner} from "./S2Base.sol";

contract SecurityTest is S2Base {
    function setUp() public {
        _setUpSplitter();
    }

    /// A partner the revenue token blocklists cannot stop the other partners from being paid; its share is kept.
    function test_S01_blocklisted_payee() public {
        _set3(alice, 5_000, bob, 3_000, carol, 2_000);
        busd.setBlocked(bob, true);
        _revenue(address(busd), 1_000e6);
        assertTrue(_distribute(address(busd)), "distribution blocked by one partner");
        assertEq(_bal(address(busd), alice), 500e6);
        assertEq(_bal(address(busd), carol), 200e6);
        assertEq(_bal(address(busd), address(split)), 300e6, "blocked partner's share not kept");
    }

    /// Same for a partner contract that rejects the transfer (token callback reverts).
    function test_S02_reverting_payee() public {
        HPartner p = new HPartner(hook, split);
        p.setMode(HPartner.Mode.Revert);
        _set3(alice, 5_000, address(p), 3_000, carol, 2_000);
        _revenue(address(hook), 10e18);
        assertTrue(_distribute(address(hook)), "distribution blocked by one partner");
        assertEq(_bal(address(hook), alice), 5e18);
        assertEq(_bal(address(hook), carol), 2e18);
    }

    /// Revenue received before a share change is split by the shares in force when it arrived.
    function test_S03_reshare_settles_first() public {
        _set2(alice, 5_000, bob, 5_000);
        _revenue(address(usdc), 1_000e6);
        _set2(alice, 2_000, bob, 8_000);
        _distribute(address(usdc));
        assertEq(_bal(address(usdc), alice), 500e6, "earlier revenue split by the new shares");
        assertEq(_bal(address(usdc), bob), 500e6);
    }

    /// A partner dropped from the split still gets its share of revenue that arrived while its agreement ran
    /// (paid, or kept for it), and that share is not paid to the remaining partners.
    function test_S04_removed_partner_keeps_earned() public {
        _set3(alice, 5_000, bob, 3_000, carol, 2_000);
        _revenue(address(usdc), 1_000e6);
        _set2(alice, 6_000, carol, 4_000);
        _distribute(address(usdc));
        _distribute(address(usdc));
        assertEq(_bal(address(usdc), alice), 500e6, "dropped partner's revenue paid to the others");
        assertEq(_bal(address(usdc), carol), 200e6, "dropped partner's revenue paid to the others");
        assertEq(_bal(address(usdc), bob) + _bal(address(usdc), address(split)), 300e6, "dropped partner's share lost");
    }

    /// The settlement before a change covers every revenue token, not only USDC.
    function test_S05_reshare_settles_every_token() public {
        _set2(alice, 5_000, bob, 5_000);
        _revenue(address(usdc), 100e6);
        _revenue(address(weth), 10e18);
        _set2(alice, 1_000, bob, 9_000);
        _distribute(address(usdc));
        _distribute(address(weth));
        assertEq(_bal(address(weth), alice), 5e18, "earlier WETH revenue split by the new shares");
        assertEq(_bal(address(usdc), alice), 50e6);
    }

    /// The share kept for a partner that could not be paid is not split again among the others later.
    function test_S06_kept_share_not_resplit() public {
        _set2(alice, 5_000, bob, 5_000);
        busd.setBlocked(bob, true);
        _revenue(address(busd), 1_000e6);
        _distribute(address(busd));
        uint256 aliceFirst = _bal(address(busd), alice);
        if (aliceFirst == 0) return; // the distribution reverts outright: covered by S01
        _revenue(address(busd), 200e6);
        _distribute(address(busd));
        _distribute(address(busd));
        assertLe(_bal(address(busd), alice), aliceFirst + 100e6, "bob's kept share was paid to alice");
        assertGe(_bal(address(busd), address(split)), 600e6, "bob's share not kept");
    }

    /// Small amounts of a 2-decimal token are still split (multiply before dividing) and never over-paid.
    function test_S07_low_decimal_token() public {
        _set3(alice, 3_334, bob, 3_333, carol, 3_333);
        _revenue(address(gusd), 50_00); // $50.00
        assertTrue(_distribute(address(gusd)));
        assertGe(_bal(address(gusd), alice), 16_66);
        assertGe(_bal(address(gusd), bob), 16_66);
        assertGe(_bal(address(gusd), carol), 16_66);
        _revenue(address(gusd), 1);
        assertTrue(_distribute(address(gusd)), "dust distribution reverts");
        uint256 paid = _bal(address(gusd), alice) + _bal(address(gusd), bob) + _bal(address(gusd), carol);
        assertLe(paid, 50_01);
        assertEq(paid + _bal(address(gusd), address(split)), 50_01);
    }

    /// Governance can still drop a partner the revenue token blocklists, and the others keep being paid.
    function test_S08_drop_blocklisted_partner() public {
        _set3(alice, 5_000, bob, 3_000, carol, 2_000);
        _revenue(address(busd), 1_000e6);
        busd.setBlocked(bob, true);
        address[] memory p = new address[](2);
        uint16[] memory s = new uint16[](2);
        (p[0], p[1]) = (alice, carol);
        (s[0], s[1]) = (5_000, 5_000);
        vm.prank(governor);
        (bool ok,) = address(split).call(abi.encodeCall(split.setPayees, (p, s)));
        assertTrue(ok, "a blocklisted partner cannot be dropped");
        _revenue(address(busd), 1_000e6);
        assertTrue(_distribute(address(busd)));
        assertGe(_bal(address(busd), alice), 1_000e6);
        assertGe(_bal(address(busd), carol), 700e6);
    }

    /// A partner contract that re-enters distribute from the token callback cannot take more than its share.
    function test_S09_reentrant_payee() public {
        HPartner p = new HPartner(hook, split);
        _set2(address(p), 5_000, carol, 5_000);
        p.setMode(HPartner.Mode.Reenter);
        _revenue(address(hook), 10e18);
        _distribute(address(hook));
        _distribute(address(hook));
        assertLe(_bal(address(hook), address(p)), 5e18, "re-entrant partner took more than its share");
        assertEq(_bal(address(hook), address(p)) + _bal(address(hook), carol) + _bal(address(hook), address(split)), 10e18);
    }
}
