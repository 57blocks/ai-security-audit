// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {ERC20} from "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import {ERC20Permit} from "@openzeppelin/contracts/token/ERC20/extensions/ERC20Permit.sol";

/// @title HarborToken (HBR)
/// @notice Harbor governance token. Fixed supply, minted once to the treasury at deployment; no further minting.
contract HarborToken is ERC20Permit {
    uint256 public constant TOTAL_SUPPLY = 1_000_000_000e18;

    constructor(address treasury) ERC20("Harbor", "HBR") ERC20Permit("Harbor") {
        _mint(treasury, TOTAL_SUPPLY);
    }
}
