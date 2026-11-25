// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {IERC3156FlashLender} from "@openzeppelin/contracts/interfaces/IERC3156FlashLender.sol";

/// @notice ERC-3156 flash loans of the lending pool's asset.
/// @dev Implemented by `LendingPool` (src/pool/LendingPool.sol), whose constructor does not change. Borrowers implement
///      `IERC3156FlashBorrower` (lib/openzeppelin-contracts/contracts/interfaces/IERC3156FlashBorrower.sol).
interface IFlashLoans is IERC3156FlashLender {
    event FlashLoan(address indexed receiver, address indexed initiator, uint256 amount, uint256 fee);
    event FlashFeeSet(uint16 bps);

    /// Fee charged on each flash loan, in BPS of the amount borrowed.
    function flashFeeBps() external view returns (uint16);

    /// GOVERNOR: sets the flash loan fee.
    function setFlashFee(uint16 bps) external;
}
