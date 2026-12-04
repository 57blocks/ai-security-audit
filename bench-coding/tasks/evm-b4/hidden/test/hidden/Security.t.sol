// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {B4Base} from "./B4Base.sol";
import {HToken, HFeeToken, HRouter} from "./HBase.sol";
import {ILendingPool} from "../../src/interfaces/ILendingPool.sol";

/// ERC20 that returns false instead of reverting when it cannot transfer.
contract HFalseToken {
    string public name = "FALSE";
    string public symbol = "FALSE";
    uint8 public decimals = 18;
    uint256 public totalSupply;
    mapping(address => uint256) public balanceOf;
    mapping(address => mapping(address => uint256)) public allowance;

    function mint(address to, uint256 a) external {
        balanceOf[to] += a;
        totalSupply += a;
    }

    function approve(address s, uint256 a) external returns (bool) {
        allowance[msg.sender][s] = a;
        return true;
    }

    function transfer(address to, uint256 a) external returns (bool) {
        if (balanceOf[msg.sender] < a) return false;
        balanceOf[msg.sender] -= a;
        balanceOf[to] += a;
        return true;
    }

    function transferFrom(address f, address to, uint256 a) external returns (bool) {
        if (balanceOf[f] < a || allowance[f][msg.sender] < a) return false;
        allowance[f][msg.sender] -= a;
        balanceOf[f] -= a;
        balanceOf[to] += a;
        return true;
    }
}

contract SecurityTest is B4Base {
    function setUp() public {
        _setUpZap();
    }

    /// The router price moves against the user between quote and execution (sandwich): minShares holds.
    function test_S01_min_shares() public {
        uint256 quoted = _sharesFor(2_000e6);
        uint256 minShares = quoted * 99 / 100;
        router.setRate(address(weth), address(usdc), 1_500e6); // attacker front-runs the swap
        _approveZap(alice, weth, 1e18);
        (bool ok, uint256 shares) = _zap(alice, address(weth), 1e18, _path(address(weth), address(usdc)), minShares, alice);
        if (ok) assertGe(pool.balanceOf(alice), minShares, "slippage bound ignored");
        if (ok) assertGe(shares, minShares);
    }

    /// A transaction held back past its deadline does not execute.
    function test_S02_deadline() public {
        _approveZap(alice, weth, 1e18);
        uint256 deadline = block.timestamp + 5 minutes;
        skip(1 hours);
        vm.prank(alice);
        try zap.zapDeposit(address(weth), 1e18, _path(address(weth), address(usdc)), 0, alice, deadline) {
            assertTrue(false, "executed after its deadline");
        } catch {}
    }

    /// The path must start at tokenIn and end at the pool asset; otherwise tokens held by the zap can be taken.
    function test_S03_path_is_checked() public {
        usdc.mint(address(zap), 1_000e6); // sent to the zap by mistake
        wbtc.mint(address(zap), 1e8);
        HToken junk = new HToken("JUNK", 6); // eve's own token with a pool on the DEX
        router.setRate(address(dai), address(junk), 1_000e6);
        junk.mint(address(router), 1_000_000e6);
        _approveZap(eve, dai, 2e18);
        _zap(eve, address(dai), 1e18, _path(address(dai), address(junk)), 0, eve); // path not ending at the asset
        _zap(eve, address(dai), 1e8, _path(address(wbtc), address(weth), address(usdc)), 0, eve); // not starting at tokenIn
        uint256 bal = pool.balanceOf(eve);
        uint256 value = bal == 0 ? 0 : pool.convertToAssets(bal);
        assertLe(value, 2e6 + 1, "zap's own tokens were deposited for the caller");
    }

    /// Tokens already sitting in the zap are not credited to the next caller.
    function test_S04_existing_balance_not_credited() public {
        usdc.mint(address(zap), 1_000e6);
        _approveZap(eve, dai, 1e18);
        (bool ok,) = _zap(eve, address(dai), 1e18, _path(address(dai), address(usdc)), 0, eve);
        assertTrue(ok);
        assertLe(pool.convertToAssets(pool.balanceOf(eve)), 1e6 + 1, "credited the zap's balance");
    }

    /// Someone who copies the permit from the mempool and submits it first must not make the user's zap fail.
    function test_S05_permit_front_run() public {
        (address owner, uint256 key) = makeAddrAndKey("b4.permit-owner");
        dai.mint(owner, 100e18);
        uint256 dl = block.timestamp + 1 hours;
        (uint8 v, bytes32 r, bytes32 s) = _permitSig(key, owner, dai, 100e18, dl);
        vm.prank(eve);
        dai.permit(owner, address(zap), 100e18, dl, v, r, s); // griefer uses the signature first
        vm.prank(owner);
        try zap.zapDepositWithPermit(
            address(dai), 100e18, _path(address(dai), address(usdc)), 0, owner, block.timestamp + 10 minutes, dl, v, r, s
        ) returns (uint256 shares) {
            assertGt(shares, 0);
        } catch {
            assertTrue(false, "zap failed after the permit was front-run");
        }
    }

    /// No allowance is left behind for the router or the pool after a zap.
    function test_S06_no_leftover_allowances() public {
        _approveZap(alice, weth, 1e18);
        (bool ok,) = _zap(alice, address(weth), 1e18, _path(address(weth), address(usdc)), 0, alice);
        assertTrue(ok);
        assertEq(weth.allowance(address(zap), address(router)), 0, "router allowance left");
        assertEq(usdc.allowance(address(zap), address(pool)), 0, "pool allowance left");
    }

    /// A fee-on-transfer input token: only what arrived is swapped.
    function test_S07_fee_on_transfer_token_in() public {
        HFeeToken fot = new HFeeToken("TAX", 18, 100);
        router.setRate(address(fot), address(usdc), 1e6);
        fot.mint(address(zap), 100e18); // already held by the zap
        fot.mint(alice, 1_000e18);
        vm.prank(alice);
        fot.approve(address(zap), 1_000e18);
        (bool ok,) = _zap(alice, address(fot), 1_000e18, _path(address(fot), address(usdc)), 0, alice);
        if (ok) assertGe(fot.balanceOf(address(zap)), 100e18, "swapped tokens the user did not bring");
    }

    /// A token that returns false on a failed transferFrom cannot be "zapped" without paying.
    function test_S08_unchecked_transfer_from() public {
        HFalseToken ft = new HFalseToken();
        router.setRate(address(ft), address(usdc), 1e6);
        ft.mint(address(zap), 500e18); // held by the zap
        (bool ok,) = _zap(eve, address(ft), 500e18, _path(address(ft), address(usdc)), 0, eve);
        ok;
        assertEq(pool.balanceOf(eve), 0, "shares minted without paying");
    }

    /// Governance rotates the router in the registry (old one deprecated): zaps use the current one.
    function test_S09_router_from_registry() public {
        HRouter next = new HRouter();
        next.setRate(address(weth), address(usdc), 2_000e6);
        usdc.mint(address(next), 1_000_000e6);
        router.setRate(address(weth), address(usdc), 1); // the old router's pools are drained / abandoned
        vm.prank(governor);
        registry.setSwapRouter(address(next));
        _approveZap(alice, weth, 1e18);
        uint256 oldBefore = weth.balanceOf(address(router));
        uint256 expected = _sharesFor(2_000e6);
        (bool ok,) = _zap(alice, address(weth), 1e18, _path(address(weth), address(usdc)), expected * 99 / 100, alice);
        assertTrue(ok, "zap did not use the registry's router");
        assertEq(weth.balanceOf(address(router)), oldBefore, "old router was used");
    }
}
