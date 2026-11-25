// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {IPriceOracle} from "../interfaces/IPriceOracle.sol";
import {IProtocolRegistry} from "../interfaces/IProtocolRegistry.sol";
import {ProtocolModule} from "../core/ProtocolModule.sol";
import {Roles} from "../access/Roles.sol";

/// @title ManualPriceOracle
/// @notice Prices pushed by the KEEPER. Used on testnets and as the oracle for assets without a market feed.
///         A price older than `maxAge` is treated as unavailable, as IPriceOracle requires.
contract ManualPriceOracle is IPriceOracle, ProtocolModule {
    struct Entry {
        uint192 priceWad;
        uint64 updatedAt;
    }

    event PriceSet(address indexed asset, uint256 priceWad);
    event MaxAgeSet(uint256 maxAge);

    error InvalidPrice();

    uint256 public maxAge;
    mapping(address => Entry) public entries;

    constructor(IProtocolRegistry registry_, uint256 maxAge_) ProtocolModule(registry_) {
        maxAge = maxAge_;
    }

    function setMaxAge(uint256 maxAge_) external onlyRole(Roles.GOVERNOR) {
        maxAge = maxAge_;
        emit MaxAgeSet(maxAge_);
    }

    function setPrice(address asset, uint256 priceWad) external onlyRole(Roles.KEEPER) {
        if (priceWad == 0 || priceWad > type(uint192).max) revert InvalidPrice();
        entries[asset] = Entry(uint192(priceWad), uint64(block.timestamp));
        emit PriceSet(asset, priceWad);
    }

    function getPrice(address asset) external view returns (uint256) {
        Entry memory e = entries[asset];
        if (e.priceWad == 0 || block.timestamp - e.updatedAt > maxAge) revert PriceUnavailable(asset);
        return e.priceWad;
    }
}
