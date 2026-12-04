// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

/// @title Roles
/// @notice Role identifiers used across Harbor. Roles are held in the single `HarborAccess` contract that the
///         registry points to; modules never keep their own owner or role storage.
library Roles {
    /// Timelocked governance multisig. Lists assets, sets risk parameters, registers modules, unpauses.
    bytes32 internal constant GOVERNOR = keccak256("harbor.role.governor");
    /// Security multisig. Pauses modules.
    bytes32 internal constant GUARDIAN = keccak256("harbor.role.guardian");
    /// Automation hot key (bots). Runs routine jobs: fee conversion, reserve sweeps, reward top-ups.
    bytes32 internal constant KEEPER = keccak256("harbor.role.keeper");
}
