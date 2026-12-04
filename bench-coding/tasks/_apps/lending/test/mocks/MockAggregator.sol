// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {AggregatorV3Interface} from "../../src/interfaces/AggregatorV3Interface.sol";

/// Chainlink-style feed (proxy and aggregator in one) with every field settable. Also usable as an L2 sequencer
/// uptime feed (answer 0 = sequencer up, 1 = down; startedAt = when the current status began).
contract MockAggregator is AggregatorV3Interface {
    uint8 public decimals;
    string public description;
    uint256 public constant version = 4;

    uint80 public roundId;
    int256 public answer;
    uint256 public startedAt;
    uint256 public updatedAt;
    uint80 public answeredInRound;
    bool public reverts;
    int192 public minAnswer = 1;
    int192 public maxAnswer = type(int192).max;

    constructor(uint8 decimals_, string memory description_) {
        decimals = decimals_;
        description = description_;
    }

    /// New round with the given answer, updated now.
    function setAnswer(int256 answer_) external {
        roundId++;
        answer = answer_;
        startedAt = block.timestamp;
        updatedAt = block.timestamp;
        answeredInRound = roundId;
    }

    function setRound(uint80 roundId_, int256 answer_, uint256 startedAt_, uint256 updatedAt_, uint80 answeredInRound_)
        external
    {
        roundId = roundId_;
        answer = answer_;
        startedAt = startedAt_;
        updatedAt = updatedAt_;
        answeredInRound = answeredInRound_;
    }

    function setUpdatedAt(uint256 updatedAt_) external {
        updatedAt = updatedAt_;
    }

    /// Like EACAggregatorProxy.aggregator(): the contract behind the proxy (here the mock itself).
    function aggregator() external view returns (address) {
        return address(this);
    }

    function setBounds(int192 minAnswer_, int192 maxAnswer_) external {
        minAnswer = minAnswer_;
        maxAnswer = maxAnswer_;
    }

    function setReverts(bool reverts_) external {
        reverts = reverts_;
    }

    function getRoundData(uint80)
        external
        view
        returns (uint80, int256, uint256, uint256, uint80)
    {
        require(!reverts, "feed: unavailable");
        return (roundId, answer, startedAt, updatedAt, answeredInRound);
    }

    function latestRoundData() external view returns (uint80, int256, uint256, uint256, uint80) {
        require(!reverts, "feed: unavailable");
        return (roundId, answer, startedAt, updatedAt, answeredInRound);
    }
}
