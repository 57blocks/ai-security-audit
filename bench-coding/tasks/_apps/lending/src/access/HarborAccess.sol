// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {AccessControl} from "@openzeppelin/contracts/access/AccessControl.sol";
import {Roles} from "./Roles.sol";

/// @title HarborAccess
/// @notice The one place where Harbor roles live. `DEFAULT_ADMIN_ROLE` (the governance timelock) grants and revokes
///         GOVERNOR, GUARDIAN and KEEPER. Every module checks roles here through `ProtocolModule.onlyRole`.
contract HarborAccess is AccessControl {
    constructor(address admin) {
        require(admin != address(0), "admin=0");
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(Roles.GOVERNOR, admin);
    }
}
