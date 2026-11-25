// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {IAccessControl} from "@openzeppelin/contracts/access/IAccessControl.sol";

/// @notice Address book of trusted Harbor contracts. Only GOVERNOR changes it.
interface IProtocolRegistry {
    event AddressSet(bytes32 indexed key, address indexed previous, address indexed current);
    event ModuleRegistered(bytes32 indexed key, address indexed module);
    event ModuleRemoved(bytes32 indexed key, address indexed module);

    function access() external view returns (IAccessControl);

    /// Price oracle (IPriceOracle) used by every module that values assets.
    function oracle() external view returns (address);
    /// Protocol treasury (multisig) that receives protocol revenue.
    function treasury() external view returns (address);
    /// The DEX router (ISwapRouter) the protocol is allowed to swap through.
    function swapRouter() external view returns (address);
    /// FeeCollector module.
    function feeCollector() external view returns (address);

    function setOracle(address oracle_) external;
    function setTreasury(address treasury_) external;
    function setSwapRouter(address router_) external;
    function setFeeCollector(address feeCollector_) external;

    /// Registers a module under a key such as keccak256("harbor.module.lending-pool").
    function registerModule(bytes32 key, address module) external;
    function removeModule(bytes32 key) external;
    function moduleOf(bytes32 key) external view returns (address);
    function isModule(address module) external view returns (bool);
    function moduleKeys() external view returns (bytes32[] memory);
}
