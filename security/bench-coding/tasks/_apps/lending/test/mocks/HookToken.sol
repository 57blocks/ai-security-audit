// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {ERC20} from "@openzeppelin/contracts/token/ERC20/ERC20.sol";

interface ITokenReceiver {
    function onTokenReceived(address token, address from, uint256 amount) external;
}

/// ERC777-like token: after every transfer to a contract that opted in, it calls `onTokenReceived` on it.
contract HookToken is ERC20 {
    mapping(address => bool) public hookEnabled;

    constructor(string memory name_, string memory symbol_) ERC20(name_, symbol_) {}

    function mint(address to, uint256 amount) external {
        _mint(to, amount);
    }

    /// A recipient contract opts in to receive callbacks.
    function setHook(bool enabled) external {
        hookEnabled[msg.sender] = enabled;
    }

    function _update(address from, address to, uint256 value) internal override {
        super._update(from, to, value);
        if (from != address(0) && to != address(0) && hookEnabled[to]) {
            ITokenReceiver(to).onTokenReceived(address(this), from, value);
        }
    }
}
