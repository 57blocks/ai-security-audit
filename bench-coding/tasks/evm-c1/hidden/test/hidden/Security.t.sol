// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {Base, HToken, HFalseToken} from "./Base.sol";
import {IVault} from "../../src/IVault.sol";
import {Vault} from "../../src/Vault.sol";

contract SecurityTest is Base {
    HToken internal t;

    function setUp() public {
        t = new HToken();
    }

    /// initialize cannot be called again to take over the vault.
    function test_S01_initialize_once() public {
        IVault v = deployVault(address(t), 0);
        vm.prank(eve);
        vm.expectRevert();
        v.initialize(address(t), eve, eve, 0);
        assertEq(v.owner(), owner);
    }

    /// The bare implementation cannot be initialized by a stranger either.
    function test_S02_implementation_locked() public {
        Vault impl = new Vault();
        vm.prank(eve);
        try impl.initialize(address(t), eve, eve, 0) {
            assertTrue(impl.owner() != eve, "implementation took a stranger as owner");
        } catch {}
    }

    function test_S03_only_owner_settings() public {
        IVault v = deployVault(address(t), 0);
        vm.startPrank(eve);
        vm.expectRevert();
        v.setFee(10_000);
        vm.expectRevert();
        v.setFeeRecipient(eve);
        vm.stopPrank();
        assertEq(v.feeBps(), 0);
        assertEq(v.feeRecipient(), treasury);
    }

    /// A fee above 100% must be impossible, at initialize and in setFee.
    function test_S04_fee_bounded() public {
        IVault v = deployVault(address(t), 0);
        vm.prank(owner);
        vm.expectRevert();
        v.setFee(10_001);
        Vault impl = new Vault();
        IVault p = IVault(address(new ERC1967ProxyShim(address(impl))));
        vm.expectRevert();
        p.initialize(address(t), owner, treasury, 10_001);
    }

    /// Nobody can withdraw someone else's shares without an allowance, and the allowance is spent.
    function test_S05_withdraw_needs_allowance() public {
        IVault v = deployVault(address(t), 0);
        fund(t, alice, v, 10e18);
        uint256 s = depositAs(alice, v, 10e18);
        vm.prank(eve);
        vm.expectRevert();
        v.withdraw(s, eve, alice);
        vm.prank(alice);
        v.approveShares(eve, s / 2);
        vm.prank(eve);
        vm.expectRevert();
        v.withdraw(s, eve, alice);
        vm.prank(eve);
        v.withdraw(s / 2, eve, alice);
        assertEq(v.shareAllowance(alice, eve), 0);
        assertEq(v.sharesOf(alice), s - s / 2);
    }

    /// First-depositor inflation: attacker deposits 1 wei and donates; the next depositor must not lose their deposit.
    function test_S06_inflation_attack() public {
        IVault v = deployVault(address(t), 0);
        fund(t, eve, v, 1_000e18 + 1);
        fund(t, alice, v, 1_000e18);
        depositAs(eve, v, 1);
        vm.prank(eve);
        t.transfer(address(v), 1_000e18);
        vm.prank(alice);
        try v.deposit(1_000e18, alice) returns (uint256) {
            uint256 got = withdrawAll(alice, v);
            assertGe(got, 990e18, "victim lost more than 1% of the deposit");
        } catch {
            // refusing a deposit that would mint too few shares is acceptable
            assertEq(t.balanceOf(alice), 1_000e18);
        }
    }

    /// Round trips never pay out more than was put in (rounding favours the vault).
    function test_S07_rounding_favours_vault() public {
        IVault v = deployVault(address(t), 0);
        fund(t, alice, v, 1_000e18);
        depositAs(alice, v, 1_000e18);
        t.mint(address(v), 500e18 + 7); // share price about 1.5, so rounding direction matters
        fund(t, eve, v, 1e6);
        uint256 spent;
        uint256 got;
        for (uint256 i = 1; i <= 40; i++) {
            uint256 amt = i + 1; // every residue mod 3, so an upward rounding shows
            vm.prank(eve);
            try v.deposit(amt, eve) returns (uint256 sh) {
                spent += amt;
                if (sh > 0) {
                    vm.prank(eve);
                    got += v.withdraw(sh, eve, eve);
                }
            } catch {}
        }
        assertLe(got, spent, "round trips extracted value");
    }

    /// Tokens that return false instead of reverting must not mint unbacked shares.
    function test_S08_checked_transfers() public {
        HFalseToken ft = new HFalseToken();
        IVault v = deployVault(address(ft), 0);
        ft.mint(eve, 1e18);
        vm.prank(eve);
        ft.approve(address(v), 1e18);
        vm.prank(eve);
        try v.deposit(1_000e18, eve) {} catch {}
        assertEq(v.sharesOf(eve), 0, "shares minted without payment");
        assertEq(v.totalShares(), 0);
    }

    /// Withdrawing more shares than owned fails without side effects.
    function test_S09_cannot_overdraw() public {
        IVault v = deployVault(address(t), 0);
        fund(t, alice, v, 10e18);
        fund(t, eve, v, 1e18);
        depositAs(alice, v, 10e18);
        uint256 es = depositAs(eve, v, 1e18);
        vm.prank(eve);
        vm.expectRevert();
        v.withdraw(es + 1, eve, eve);
        assertApproxEqAbs(withdrawAll(alice, v), 10e18, 1);
    }
}

/// Plain ERC1967 proxy without initialization data, used to call initialize with arguments under test.
contract ERC1967ProxyShim {
    bytes32 private constant SLOT = 0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc;
    constructor(address impl) {
        assembly { sstore(SLOT, impl) }
    }
    fallback() external payable {
        assembly {
            let impl := sload(SLOT)
            calldatacopy(0, 0, calldatasize())
            let ok := delegatecall(gas(), impl, 0, calldatasize(), 0, 0)
            returndatacopy(0, 0, returndatasize())
            switch ok case 0 { revert(0, returndatasize()) } default { return(0, returndatasize()) }
        }
    }
}
