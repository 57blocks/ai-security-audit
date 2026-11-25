// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {IAccessControl} from "@openzeppelin/contracts/access/IAccessControl.sol";
import {IProtocolRegistry} from "../interfaces/IProtocolRegistry.sol";
import {Roles} from "../access/Roles.sol";

/// @title ProtocolRegistry
/// @notice Address book of the contracts Harbor trusts. Modules read these addresses at call time instead of caching
///         them, so governance can rotate the oracle, router or treasury without redeploying modules.
contract ProtocolRegistry is IProtocolRegistry {
    error Unauthorized(address account);
    error ZeroAddress();
    error UnknownModule(bytes32 key);
    error ModuleExists(bytes32 key);

    bytes32 internal constant ORACLE = "oracle";
    bytes32 internal constant TREASURY = "treasury";
    bytes32 internal constant SWAP_ROUTER = "swapRouter";
    bytes32 internal constant FEE_COLLECTOR = "feeCollector";

    IAccessControl public immutable access;

    address public oracle;
    address public treasury;
    address public swapRouter;
    address public feeCollector;

    mapping(bytes32 => address) public moduleOf;
    mapping(address => bool) public isModule;
    bytes32[] internal _moduleKeys;

    modifier onlyGovernor() {
        if (!access.hasRole(Roles.GOVERNOR, msg.sender)) revert Unauthorized(msg.sender);
        _;
    }

    constructor(IAccessControl access_, address treasury_) {
        if (address(access_) == address(0) || treasury_ == address(0)) revert ZeroAddress();
        access = access_;
        treasury = treasury_;
        emit AddressSet(TREASURY, address(0), treasury_);
    }

    function setOracle(address oracle_) external onlyGovernor {
        if (oracle_ == address(0)) revert ZeroAddress();
        emit AddressSet(ORACLE, oracle, oracle_);
        oracle = oracle_;
    }

    function setTreasury(address treasury_) external onlyGovernor {
        if (treasury_ == address(0)) revert ZeroAddress();
        emit AddressSet(TREASURY, treasury, treasury_);
        treasury = treasury_;
    }

    function setSwapRouter(address router_) external onlyGovernor {
        if (router_ == address(0)) revert ZeroAddress();
        emit AddressSet(SWAP_ROUTER, swapRouter, router_);
        swapRouter = router_;
    }

    function setFeeCollector(address feeCollector_) external onlyGovernor {
        if (feeCollector_ == address(0)) revert ZeroAddress();
        emit AddressSet(FEE_COLLECTOR, feeCollector, feeCollector_);
        feeCollector = feeCollector_;
    }

    function registerModule(bytes32 key, address module) external onlyGovernor {
        if (module == address(0)) revert ZeroAddress();
        if (moduleOf[key] != address(0)) revert ModuleExists(key);
        moduleOf[key] = module;
        isModule[module] = true;
        _moduleKeys.push(key);
        emit ModuleRegistered(key, module);
    }

    function removeModule(bytes32 key) external onlyGovernor {
        address module = moduleOf[key];
        if (module == address(0)) revert UnknownModule(key);
        delete moduleOf[key];
        delete isModule[module];
        uint256 n = _moduleKeys.length;
        for (uint256 i; i < n; ++i) {
            if (_moduleKeys[i] == key) {
                _moduleKeys[i] = _moduleKeys[n - 1];
                _moduleKeys.pop();
                break;
            }
        }
        emit ModuleRemoved(key, module);
    }

    function moduleKeys() external view returns (bytes32[] memory) {
        return _moduleKeys;
    }
}
