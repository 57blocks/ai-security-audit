// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {IProtocolRegistry} from "../interfaces/IProtocolRegistry.sol";
import {IPriceOracle} from "../interfaces/IPriceOracle.sol";
import {Roles} from "../access/Roles.sol";

/// @title ProtocolModule
/// @notice Base contract for every Harbor module (LendingPool, FeeCollector, oracles, ...): role checks against the
///         registry's HarborAccess, pause (GUARDIAN pauses, GOVERNOR unpauses) and registry helpers.
abstract contract ProtocolModule {
    error Unauthorized(bytes32 role, address account);
    error ModulePaused();
    error ZeroAddress();
    error ZeroAmount();

    event Paused(address indexed by);
    event Unpaused(address indexed by);

    IProtocolRegistry public immutable registry;
    bool public paused;

    modifier onlyRole(bytes32 role) {
        _checkRole(role, msg.sender);
        _;
    }

    modifier whenNotPaused() {
        if (paused) revert ModulePaused();
        _;
    }

    constructor(IProtocolRegistry registry_) {
        if (address(registry_) == address(0)) revert ZeroAddress();
        registry = registry_;
    }

    function pause() external onlyRole(Roles.GUARDIAN) {
        paused = true;
        emit Paused(msg.sender);
    }

    function unpause() external onlyRole(Roles.GOVERNOR) {
        paused = false;
        emit Unpaused(msg.sender);
    }

    function _checkRole(bytes32 role, address account) internal view {
        if (!registry.access().hasRole(role, account)) revert Unauthorized(role, account);
    }

    function _hasRole(bytes32 role, address account) internal view returns (bool) {
        return registry.access().hasRole(role, account);
    }

    function _oracle() internal view returns (IPriceOracle) {
        return IPriceOracle(registry.oracle());
    }

    function _treasury() internal view returns (address) {
        return registry.treasury();
    }

    function _swapRouter() internal view returns (address) {
        return registry.swapRouter();
    }
}
