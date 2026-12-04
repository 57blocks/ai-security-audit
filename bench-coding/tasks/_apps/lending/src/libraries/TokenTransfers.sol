// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import {SafeERC20} from "@openzeppelin/contracts/token/ERC20/utils/SafeERC20.sol";

/// @title TokenTransfers
/// @notice Token transfer helpers used across Harbor.
library TokenTransfers {
    using SafeERC20 for IERC20;

    /// Pulls `amount` from `from` and returns the amount this contract actually received.
    function pullMeasured(IERC20 token, address from, uint256 amount) internal returns (uint256 received) {
        uint256 before = token.balanceOf(address(this));
        token.safeTransferFrom(from, address(this), amount);
        received = token.balanceOf(address(this)) - before;
    }

    /// Sends `amount` to `to`; no-op for zero.
    function push(IERC20 token, address to, uint256 amount) internal {
        if (amount != 0) token.safeTransfer(to, amount);
    }

    /// Sets the allowance of `spender` to `amount`.
    function approveExact(IERC20 token, address spender, uint256 amount) internal {
        token.forceApprove(spender, amount);
    }

    function resetApproval(IERC20 token, address spender) internal {
        token.forceApprove(spender, 0);
    }
}
