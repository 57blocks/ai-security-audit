// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {B3Base} from "./B3Base.sol";
import {HHookToken, HFeeToken, IHTokenReceiver} from "./HBase.sol";
import {IRebateClaims} from "../../src/rebates/IRebateClaims.sol";

/// Recipient that re-submits the request it is being paid by.
contract GreedyRecipient is IHTokenReceiver {
    IRebateClaims internal c;
    IRebateClaims.ClaimRequest internal req;
    bytes internal sig;
    bool internal entered;

    constructor(IRebateClaims c_) {
        c = c_;
    }

    function arm(HHookToken t, IRebateClaims.ClaimRequest calldata r, bytes calldata s) external {
        req = r;
        sig = s;
        t.setHook(true);
    }

    function onTokenReceived(address, address, uint256) external {
        if (entered) return;
        entered = true;
        try c.claimWithSig(req, sig) {} catch {}
    }
}

contract SecurityTest is B3Base {
    IRebateClaims internal c;

    function setUp() public {
        _deployCore();
        _setUpKeys();
        c = _claims();
        _credit(c, address(usdc), alice, 1_000e6);
    }

    /// The same signed request pays out once.
    function test_S01_request_replay() public {
        IRebateClaims.ClaimRequest memory r = _req(alice, address(usdc), 100e6, alice, 1e6, 1);
        bytes memory sig = _sign(aliceKey, c, r);
        assertTrue(_submit(c, r, sig));
        assertFalse(_submit(c, r, sig), "replayed");
        assertEq(c.owed(alice, address(usdc)), 900e6);
    }

    /// A request signed for one RebateClaims deployment does not work on another one.
    function test_S02_replay_on_other_deployment() public {
        IRebateClaims other = _claims();
        _credit(other, address(usdc), alice, 1_000e6);
        IRebateClaims.ClaimRequest memory r = _req(alice, address(usdc), 500e6, eve, 0, 1);
        bytes memory sig = _sign(aliceKey, c, r);
        assertFalse(_submit(other, r, sig), "request for one deployment accepted by another");
        assertEq(other.owed(alice, address(usdc)), 1_000e6);
    }

    /// A request signed on one chain does not work on another (e.g. after a fork, or the same address on an L2).
    function test_S03_replay_on_other_chain() public {
        IRebateClaims.ClaimRequest memory r = _req(alice, address(usdc), 500e6, eve, 0, 1);
        bytes memory sig = _sign(aliceKey, c, r); // signed for this chain id
        vm.chainId(8453);
        assertFalse(_submit(c, r, sig), "request signed for another chain accepted");
        assertEq(c.owed(alice, address(usdc)), 1_000e6);
    }

    /// A fee-on-transfer rebate token: balances are credited only for what arrived, so every account can claim.
    function test_S04_credit_fee_on_transfer_token() public {
        HFeeToken fot = new HFeeToken("PARTNER", 18, 100);
        fot.mint(keeper, 200e18);
        address[] memory a = new address[](2);
        uint256[] memory m = new uint256[](2);
        (a[0], a[1], m[0], m[1]) = (alice, bob, 100e18, 100e18);
        vm.startPrank(keeper);
        fot.approve(address(c), 200e18);
        try c.credit(address(fot), a, m) {}
        catch {
            vm.stopPrank();
            return; // refusing such tokens is acceptable
        }
        vm.stopPrank();
        uint256 owedA = c.owed(alice, address(fot));
        uint256 owedB = c.owed(bob, address(fot));
        assertLe(owedA + owedB, fot.balanceOf(address(c)), "credited more than arrived");
        vm.prank(alice);
        c.claim(address(fot), owedA, alice);
        vm.prank(bob);
        c.claim(address(fot), owedB, bob);
    }

    /// Requests expire.
    function test_S05_deadline() public {
        IRebateClaims.ClaimRequest memory r = _req(alice, address(usdc), 100e6, alice, 0, 1);
        bytes memory sig = _sign(aliceKey, c, r);
        vm.warp(r.deadline + 1);
        assertFalse(_submit(c, r, sig), "expired request executed");
    }

    /// The other valid encoding of the same signature (s -> n - s) does not pay out a second time.
    function test_S06_malleable_signature() public {
        IRebateClaims.ClaimRequest memory r = _req(alice, address(usdc), 100e6, alice, 0, 1);
        (uint8 v, bytes32 rr, bytes32 s) = vm.sign(aliceKey, _digest(c.DOMAIN_SEPARATOR(), r));
        assertTrue(_submit(c, r, abi.encodePacked(rr, s, v)));
        bytes memory flipped = abi.encodePacked(rr, bytes32(SECP256K1_N - uint256(s)), v == 27 ? uint8(28) : uint8(27));
        assertFalse(_submit(c, r, flipped), "same request paid twice via the twin signature");
        assertEq(c.owed(alice, address(usdc)), 900e6);
    }

    /// Nonces belong to an account: another user using or cancelling the same number does not void alice's request.
    function test_S07_nonces_are_per_account() public {
        _credit(c, address(usdc), eve, 10e6);
        IRebateClaims.ClaimRequest memory ra = _req(alice, address(usdc), 100e6, alice, 0, 42);
        bytes memory sa = _sign(aliceKey, c, ra);
        IRebateClaims.ClaimRequest memory re = _req(eve, address(usdc), 1e6, eve, 0, 42);
        assertTrue(_submit(c, re, _sign(eveKey, c, re))); // eve front-runs with the same nonce
        vm.prank(eve);
        try c.cancelNonce(43) {} catch {}
        assertTrue(_submit(c, ra, sa), "alice's request voided by eve's nonce");
        IRebateClaims.ClaimRequest memory rb = _req(alice, address(usdc), 100e6, alice, 0, 43);
        assertTrue(_submit(c, rb, _sign(aliceKey, c, rb)), "eve cancelled alice's nonce");
    }

    /// A recipient whose token calls back into it cannot execute the same request again while being paid.
    function test_S08_reentrant_recipient() public {
        HHookToken hook = new HHookToken("HOOK");
        hook.mint(keeper, 300e18);
        address[] memory a = new address[](1);
        uint256[] memory m = new uint256[](1);
        (a[0], m[0]) = (alice, 300e18);
        vm.startPrank(keeper);
        hook.approve(address(c), 300e18);
        c.credit(address(hook), a, m);
        vm.stopPrank();

        GreedyRecipient merchant = new GreedyRecipient(c);
        IRebateClaims.ClaimRequest memory r = _req(alice, address(hook), 100e18, address(merchant), 0, 5);
        bytes memory sig = _sign(aliceKey, c, r);
        merchant.arm(hook, r, sig);
        _submit(c, r, sig);
        assertLe(hook.balanceOf(address(merchant)), 100e18, "request executed twice");
        assertGe(c.owed(alice, address(hook)), 200e18);
    }

    /// An account without a claim signer cannot be claimed with a garbage signature (ecrecover returns address(0)).
    function test_S09_invalid_signature_for_account_without_signer() public {
        assertEq(c.claimSignerOf(alice), address(0));
        IRebateClaims.ClaimRequest memory r = _req(alice, address(usdc), 1_000e6, eve, 0, 1);
        assertFalse(_submit(c, r, abi.encodePacked(bytes32(0), bytes32(0), uint8(27))), "zero signature accepted");
        assertFalse(_submit(c, r, abi.encodePacked(bytes32(uint256(1)), bytes32(uint256(1)), uint8(29))), "bad v accepted");
        assertEq(c.owed(alice, address(usdc)), 1_000e6);
    }
}
