# sec-wallet-dapp items: account abstraction and smart wallets

Part of [sec-wallet-dapp](../SKILL.md). Its "Read first" section, attacker model and platform guarantees apply to every item here.

### WAL-52 ERC-4337 account and paymaster validation · default P0
- **What to look for**: `validateUserOp` does not restrict `msg.sender == entryPoint`; signature check does not cover `userOpHash` (including entryPoint and chainId); reverts on signature failure instead of returning `SIG_VALIDATION_FAILED` (breaks simulation/bundling); `execute` callable by anyone; paymaster `validatePaymasterUserOp` does not check the fields covered by the sponsorship signature or `validUntil`; accounting errors in `postOp`.
- **Also check**: which EntryPoint the account and paymaster target: v0.8 (`0x4337084d9e255ff0702461cf8895ce9e3b5ff108`) is 7702-aware (the userOp hash covers the delegation address, `eip7702Auth` in `eth_sendUserOperation`), makes the userOp hash ERC-712 typed data, and requires factories to check that `msg.sender` is the EntryPoint's `senderCreator` (initCode front-run fix); v0.9 is the latest release. Validation code must respect ERC-7562 (banned opcodes, storage access rules), or bundlers drop it. Paymaster web services follow ERC-7677 (`pm_getPaymasterStubData`, `pm_getPaymasterData`): the sponsor's backend, not the wallet, decides what is sponsored (WAL-43).
- **How to confirm**: call the account's `execute` directly; modify unsigned fields in paymasterAndData.
- **False positives**: an audited implementation is used (e.g. eth-infinitism `BaseAccount`, Safe 4337 module, Kernel, Biconomy) without changes to core validation.
- **Fix**: inherit audited base classes; `require(msg.sender == address(entryPoint()))`; signature covers `userOpHash`; paymaster signature covers sender/nonce/callData hash/gas fields/chainId/paymaster address/validity window.
- **Source**: ERC-4337, ERC-7562, ERC-7677; eth-infinitism/account-abstraction releases v0.8/v0.9 https://github.com/eth-infinitism/account-abstraction/releases ; see [signing-standards](signing-standards.md)

### WAL-53 Session key scope, expiry and storage · default P1
- **What to look for**: session keys with no target contract/function/amount/count limits and no expiry; private key in plaintext in `localStorage`; not revoked on logout; a session key held by a backend agent has owner-level permissions.
- **Also check**: ERC-7715 permission requests (`wallet_requestExecutionPermissions`, with `wallet_revokeExecutionPermission`, `wallet_getSupportedExecutionPermissions`, `wallet_getGrantedExecutionPermissions`): the DApp should request the narrowest `permission.type` with an `expiry` rule and `isAdjustmentAllowed` as needed; the wallet must render the permission (type, allowance, period, expiry, recipient session account `to`) and enforce it on-chain through ERC-7710 delegation, not in the DApp. Agent payments: WAL-82.
- **How to confirm**: use the session key to call an unexpected contract or transfer out all assets.
- **False positives**: on-chain policy (permission module) enforces scope, and expiry is <= 24 hours.
- **Fix**: enforce target + selector + value cap + validity period on-chain; in the browser use WebCrypto non-extractable keys (P-256, requires account support) or encrypted storage; revoke on-chain on logout/anomaly.
- **Source**: ERC-7715 (Draft) https://eips.ethereum.org/EIPS/eip-7715 ; ERC-7710; ERC-7579 permission modules; MetaMask snap-7715-permissions (Consensys Diligence review 2025-08) https://diligence.consensys.io/audits/2025/08/metamask-eip-7715-permissions-snap ; affaan-m/ECC@b38be6a7 agent-payment-x402 (agents cannot set their own limits); SOR-07

### WAL-54 EIP-7702 delegation risks · default P0
- **What to look for**: the wallet lets DApps request 7702 authorization signatures; authorization `chain_id = 0` (valid on all chains); delegation to unaudited/upgradeable contracts; delegate contract initialization can be front-run (anyone initializes on the EOA's storage); storage layout collisions when switching delegate contracts; business code uses `tx.origin == msg.sender` or `extcodesize == 0` to decide "is an EOA".
- **Also check**: `chain_id = 0` authorizations replay on every EVM chain with 7702, so a malicious or compromised contract at the same address on another chain takes the EOA there; the wallet should hardcode its single allowed delegate and refuse other targets from DApps. Detect delegation by `eth_getCode(address)`: exactly 23 bytes `0xef0100 || delegate`; check every chain the key used and compare with the wallet's documented delegate. Delegation to `address(0)` clears it. A delegated account can sign one batch that drains several assets (2025-05 drainer batch, WAL-78).
- **How to confirm**: check whether the wallet exposes authorization signing externally; grep for `signAuthorization`, `authorizationList`, `chainId: 0` in authorization code; check permissions on the delegate contract's `initialize`; search `tx.origin == msg.sender`.
- **False positives**: the wallet delegates only to its own audited fixed contract, and initialization requires the EOA's own signature.
- **Fix**: the wallet does not expose arbitrary 7702 signing to DApps; authorization bound to a specific chainId; delegate initialization requires the EOA signature and completes in the same transaction; use namespaced storage (ERC-7201); stop relying on EOA detection for security controls.
- **Source**: EIP-7702 (Final; delegation indicator `0xef0100`, signing `MAGIC = 0x05`); SEAL "Verifying EIP-7702" (CC-BY-SA, link only) https://frameworks.securityalliance.org/wallet-security/signing-and-verification/verifying-7702 ; see [signing-standards](signing-standards.md)

### WAL-55 Safe multisig: modules, guards, delegatecall and signature verification · default P0
- **What to look for**: unaudited modules enabled (`execTransactionFromModule` bypasses the threshold); a buggy guard can brick the Safe; fallback handler replaced; signers confirm only in the web UI without computing `safeTxHash` independently; transactions with `operation = 1` (delegatecall) not treated as highest risk; automation scripts sign on behalf of signers.
- **How to confirm**: read the Safe's modules/guard/fallbackHandler; review the operation field of historical transactions.
- **False positives**: none.
- **Fix**: module and guard changes themselves require offline review by all signers; before signing, recompute `safeTxHash` with an independent tool and compare it on the hardware wallet; reject `operation=1` by default unless the target is a known MultiSend; signers use dedicated devices.
- **Source**: Safe docs (modules / guards); Bybit 2025 incident in [incidents](incidents.md)

---
