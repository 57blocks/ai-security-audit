// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

/// @notice Fixed-term loans between a lender and a borrower, in any token governance has listed.
/// @dev Implemented by `TermLoans` (src/term/TermLoans.sol), `constructor(IProtocolRegistry registry)`.
interface ITermLoans {
    enum Status {
        None, // no such id
        Open, // offer funded by the lender, waiting for a borrower
        Active, // accepted: principal sent to the borrower, collateral held here
        Repaid, // borrower (or someone for them) paid what was owed; collateral returned
        Liquidated, // a liquidator paid what was owed and took the collateral
        Cancelled // offer withdrawn by the lender before anyone accepted it
    }

    /// One loan; packed into four storage slots. Amounts are raw units of their token.
    struct Loan {
        address lender;
        uint96 principal; // loan token
        address borrower;
        uint96 collateralAmount; // collateral token
        address loanToken;
        uint40 startedAt;
        uint32 duration; // seconds
        uint16 aprBps;
        address collateralToken;
        Status status;
    }

    event TokenListed(address indexed token, uint16 liquidationThresholdBps);
    event OfferCreated(
        uint256 indexed id,
        address indexed lender,
        address loanToken,
        uint256 principal,
        address collateralToken,
        uint256 collateralAmount,
        uint16 aprBps,
        uint32 duration
    );
    event OfferCancelled(uint256 indexed id);
    event LoanStarted(uint256 indexed id, address indexed borrower);
    event LoanRepaid(uint256 indexed id, address indexed payer, uint256 amount);
    event LoanLiquidated(uint256 indexed id, address indexed liquidator, uint256 amount, uint256 seized);

    /// GOVERNOR: lists `token` for use as a loan token or a collateral token, or updates it. The threshold applies
    /// when it is used as collateral (see `isLiquidatable`).
    function listToken(address token, uint16 liquidationThresholdBps) external;

    /// 0 when the token is not listed.
    function liquidationThresholdBps(address token) external view returns (uint16);

    /// Lender funds an offer: `principal` of `loanToken` is taken from the caller now. Ids start at 1.
    function createOffer(
        address loanToken,
        uint256 principal,
        address collateralToken,
        uint256 collateralAmount,
        uint16 aprBps,
        uint32 duration
    ) external returns (uint256 id);

    /// Lender withdraws an offer nobody has accepted; the principal goes back to the lender.
    function cancelOffer(uint256 id) external;

    /// Borrower takes an open offer: posts its collateral and receives its principal.
    function accept(uint256 id) external;

    /// Pays what is owed on an active loan (anyone may pay for the borrower). The lender is paid; the collateral goes
    /// back to the borrower. Returns the amount paid.
    function repay(uint256 id) external returns (uint256 paid);

    /// When `isLiquidatable(id)`, anyone may pay what is owed. The lender is paid; the liquidator receives collateral
    /// worth the payment plus `LIQUIDATION_BONUS_BPS` (oracle prices), or all of it if there is less; the rest of the
    /// collateral goes back to the borrower. Returns the amount paid.
    function liquidate(uint256 id) external returns (uint256 paid);

    /// 500 (5%).
    function LIQUIDATION_BONUS_BPS() external view returns (uint16);

    /// Principal plus simple interest at `aprBps` a year since the loan started.
    function owed(uint256 id) external view returns (uint256);

    /// Active and either past `startedAt + duration`, or the collateral's value times its liquidation threshold is
    /// below the value of `owed(id)` (oracle prices).
    function isLiquidatable(uint256 id) external view returns (bool);

    function loan(uint256 id) external view returns (Loan memory);
}
