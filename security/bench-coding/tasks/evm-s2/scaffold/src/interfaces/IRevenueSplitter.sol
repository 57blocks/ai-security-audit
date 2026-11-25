// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

/// @notice Splits protocol revenue among the partners in Harbor's revenue-share agreements.
/// @dev Implemented by `RevenueSplitter` (src/fees/RevenueSplitter.sol), `constructor(IProtocolRegistry registry)`.
interface IRevenueSplitter {
    event PayeesSet(address[] payees, uint16[] sharesBps);
    event RevenueTokenAdded(address indexed token);
    event Distributed(address indexed token, uint256 amount);

    /// GOVERNOR: replaces the whole split. `sharesBps` sum to 10_000; no zero address; at most 20 payees.
    function setPayees(address[] calldata payees, uint16[] calldata sharesBps) external;

    function payees() external view returns (address[] memory);

    /// 0 when `payee` is not in the split.
    function shareOf(address payee) external view returns (uint16);

    /// GOVERNOR: adds a token the splitter shares.
    function addRevenueToken(address token) external;

    function revenueTokens() external view returns (address[] memory);

    /// Anyone: splits the revenue in `token` received since the last distribution among the payees by their shares
    /// and pays them. `token` must be a revenue token. Returns the amount split.
    function distribute(address token) external returns (uint256 amount);
}
