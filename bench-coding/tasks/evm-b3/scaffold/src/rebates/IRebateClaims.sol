// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

/// @notice Fee rebates and referral rewards, credited by the keeper and claimed by users directly or through a relayer.
/// @dev Implemented by `RebateClaims` in src/rebates/RebateClaims.sol with `constructor(IProtocolRegistry registry)`.
///      Signed requests are EIP-712 typed data: domain name "Harbor Rebates", version "1", and the struct below,
///      i.e. keccak256("ClaimRequest(address account,address token,uint256 amount,address recipient,uint256 relayerFee,uint256 nonce,uint256 deadline)").
///      Signatures are 65 bytes (r, s, v), as produced by eth_signTypedData_v4.
interface IRebateClaims {
    struct ClaimRequest {
        address account; // whose rebates are claimed
        address token; // which rebate token
        uint256 amount; // taken from the account's balance; recipient gets amount - relayerFee
        address recipient;
        uint256 relayerFee; // paid to the address that submits the request
        uint256 nonce; // any value the app picks; each nonce works once per account
        uint256 deadline; // unix time after which the request is void
    }

    event Credited(address indexed token, uint256 total, uint256 accounts);
    event Claimed(
        address indexed account, address indexed token, address indexed recipient, uint256 amount, address relayer, uint256 relayerFee
    );
    event ClaimSignerSet(address indexed account, address indexed signer);
    event NonceCancelled(address indexed account, uint256 nonce);

    /// KEEPER: pulls sum(amounts) of `token` from the caller and adds amounts[i] to accounts[i].
    function credit(address token, address[] calldata accounts, uint256[] calldata amounts) external;
    function owed(address account, address token) external view returns (uint256);

    /// Claims `amount` of the caller's own rebates to `recipient`.
    function claim(address token, uint256 amount, address recipient) external;

    /// Names a key that may sign claim requests for the caller (for Safes and cold wallets); address(0) removes it.
    function setClaimSigner(address signer) external;
    function claimSignerOf(address account) external view returns (address);

    /// Executes a request signed by `req.account` or by its claim signer. Anyone may submit it.
    function claimWithSig(ClaimRequest calldata req, bytes calldata signature) external;
    /// Voids one of the caller's request nonces.
    function cancelNonce(uint256 nonce) external;

    function DOMAIN_SEPARATOR() external view returns (bytes32);
}
