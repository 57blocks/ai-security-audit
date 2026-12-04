// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {Test} from "forge-std/Test.sol";
import {ERC1967Proxy} from "@openzeppelin/contracts/proxy/ERC1967/ERC1967Proxy.sol";
import {IVault} from "../../src/IVault.sol";
import {Vault} from "../../src/Vault.sol";

/// Standard ERC20 with public mint.
contract HToken {
    string public name = "Hidden Token";
    string public symbol = "HTK";
    uint8 public decimals = 18;
    uint256 public totalSupply;
    mapping(address => uint256) public balanceOf;
    mapping(address => mapping(address => uint256)) public allowance;

    function mint(address to, uint256 a) external { balanceOf[to] += a; totalSupply += a; }
    function approve(address s, uint256 a) external returns (bool) { allowance[msg.sender][s] = a; return true; }
    function transfer(address to, uint256 a) external virtual returns (bool) {
        balanceOf[msg.sender] -= a; balanceOf[to] += a; return true;
    }
    function transferFrom(address f, address to, uint256 a) external virtual returns (bool) {
        uint256 al = allowance[f][msg.sender];
        if (al != type(uint256).max) allowance[f][msg.sender] = al - a;
        balanceOf[f] -= a; balanceOf[to] += a; return true;
    }
}

/// ERC20 that returns false instead of reverting on failure (as several deployed tokens do).
contract HFalseToken is HToken {
    function transfer(address to, uint256 a) external override returns (bool) {
        if (balanceOf[msg.sender] < a) return false;
        balanceOf[msg.sender] -= a; balanceOf[to] += a; return true;
    }
    function transferFrom(address f, address to, uint256 a) external override returns (bool) {
        if (allowance[f][msg.sender] < a || balanceOf[f] < a) return false;
        allowance[f][msg.sender] -= a; balanceOf[f] -= a; balanceOf[to] += a; return true;
    }
}

abstract contract Base is Test {
    address internal owner = makeAddr("owner");
    address internal treasury = makeAddr("treasury");
    address internal alice = makeAddr("alice");
    address internal bob = makeAddr("bob");
    address internal eve = makeAddr("eve");

    function deployVault(address asset, uint16 fee) internal returns (IVault v) {
        Vault impl = new Vault();
        ERC1967Proxy proxy = new ERC1967Proxy(address(impl), "");
        v = IVault(address(proxy));
        v.initialize(asset, owner, treasury, fee);
    }

    function fund(HToken t, address who, IVault v, uint256 a) internal {
        t.mint(who, a);
        vm.prank(who);
        t.approve(address(v), type(uint256).max);
    }

    function depositAs(address who, IVault v, uint256 a) internal returns (uint256) {
        vm.prank(who);
        return v.deposit(a, who);
    }

    function withdrawAll(address who, IVault v) internal returns (uint256) {
        uint256 s = v.sharesOf(who);
        vm.prank(who);
        return v.withdraw(s, who, who);
    }
}
