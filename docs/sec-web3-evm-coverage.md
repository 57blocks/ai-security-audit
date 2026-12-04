# sec-web3-evm coverage matrix

This page maps external smart-contract checklists and attack catalogs onto sec-web3-evm (EVM-01…EVM-120 in `src/skills/sec-web3-evm/refs/items-*.md`) and sec-web3-common (W3-01…W3-94 in `src/skills/sec-web3-common/refs/items-*.md`, protocol pages `refs/proto-*.md`). A row is **covered** only when an item tells the reviewer what code to look for; **partial** names what is missing; **not-applicable** gives the reason (process-only, off-chain, gas-only, style). When an item is added, widened or split, update the rows that cite it. When an external list publishes a new version, add a section rather than editing the old one.

## Sources

| List | Version / commit | License and use | Retrieved |
|---|---|---|---|
| pashov/skills attack vectors | `749903d4a068477344739f9bb3346ca35a06be60` `solidity-auditor/references/attack-vectors/attack-vectors.md`, 266 vectors | MIT; rewritten, items cite vector numbers | 2026-11-10 |
| Cyfrin audit-checklist | `checklist.json` on main, 370 items | no license file: ids and links only, wording is ours | 2026-11-10 |
| OWASP SCSVS | owasp-scsvs `0.1/en`, S1–S11, 220 requirements | CC-BY-SA-4.0: ids and links only | 2026-11-10 |
| OWASP Smart Contract Top 10 | 2025 (SC01–SC10); 2026 edition checked for reference | CC-BY-NC-SA-4.0: ids and links only | 2026-11-10 |
| OWASP SCWE | 156 entries in 11 categories, mapped at category level | CC-BY-SA-4.0: ids and links only | 2026-11-10 |
| coinspect/learn-evm-attacks | case frontmatter tags, 45 cases | MIT | 2026-11-10 |

The six learn-evm-attacks cases used as bench smoke targets (Cork_Finance, SIRTrading, 1inch, Bunni, Balancer_V2_Pools, LyraDepositWrapper) were not read and are not cited by any item. Their vulnerability classes (Uniswap v4 hooks, transient storage, calldata parsing, rounding) are covered by items written from other sources, so smoke-target recall partly measures item coverage.

## Summary

pashov vectors were mapped against the v1 packs (EVM-01…51, W3-01…69), then every gap and partial was closed by a new item or an extension. The other lists were mapped against the v1 packs; their gap lines were then triaged as in the closure table below.

| List | Rows | v1: covered / partial / gap / n-a | v2 |
|---|---|---|---|
| pashov attack vectors | 266 | 123 / 49 / 85 / 9 | 257 covered / 9 n-a |
| Cyfrin audit-checklist | 369 | 260 / 73 / 33 / 3 | see closure table |
| OWASP SCSVS | 219 | 111 / 22 / 18 / 68 | see closure table |
| OWASP SC Top 10 2025 / SCWE | 31 | 22 / 9 / 0 / 0 | see closure table |
| learn-evm-attacks | 45 | 36 / 3 / 0 / 6 | see closure table |

## 1. pashov attack vectors (v2 status)

| # | title | covered by | status |
|---|---|---|---|
| 1 | Cross-chain message spoofing (endpoint/peer) | W3-52 | covered |
| 2 | EIP-7702 code inspection opcode invalidation | EVM-38, EVM-64 | covered (partial before v2; closed by EVM-64) |
| 3 | Paymaster gas penalty undercalculation | EVM-68 | covered (gap before v2; closed by EVM-68) |
| 4 | Reward rate changed without settling accumulator | W3-24 | covered |
| 5 | lzCompose sender impersonation | W3-52, EVM-75 | covered (partial before v2; closed by EVM-75) |
| 6 | Tick-crossing fee accounting manipulation via JIT | EVM-110 | covered (gap before v2; closed by EVM-110) |
| 7 | Withdrawal queue rate lock-in front-run | W3-70 | covered (gap before v2; closed by W3-70) |
| 8 | Partial redemption fails to reduce tracked total | W3-71 | covered (gap before v2; closed by W3-71) |
| 9 | ERC1155 batch transfer unchecked array lengths | EVM-101 | covered (gap before v2; closed by EVM-101) |
| 10 | EIP-7702 allowlist privilege borrowing | EVM-61 | covered (gap before v2; closed by EVM-61) |
| 11 | Deprecated gauge blocks claiming accrued rewards | W3-75 | covered (gap before v2; closed by W3-75) |
| 12 | Force-feeding ETH | EVM-32 | covered |
| 13 | EIP-7702 dual signature validation confusion | EVM-25, EVM-71 | covered (partial before v2; closed by EVM-71) |
| 14 | JIT liquidity on TWAMM virtual orders | EVM-110 | covered (gap before v2; closed by EVM-110) |
| 15 | Fixed-end auction last-block sniping | W3-91 | covered (gap before v2; closed by W3-91) |
| 16 | Passive LP extraction via selective JIT | EVM-110 | covered (gap before v2; closed by EVM-110) |
| 17 | Governance flash-loan upgrade hijack | proto-governance, W3-09 | covered |
| 18 | Non-standard ERC20 return values | EVM-18, W3-58 | covered |
| 19 | TWAP accumulator not updated in sync/skim | EVM-113 | covered (gap before v2; closed by EVM-113) |
| 20 | Cross-chain sandwich via bridge params | W3-33, W3-35 | covered (partial before v2; closed by extensionension of W3-33) |
| 21 | Funding rate from single trade price | W3-81 | covered (gap before v2; closed by W3-81) |
| 22 | Loan state transition before interest settlement | W3-24, W3-75 | covered (partial before v2; closed by W3-75) |
| 23 | Missing slippage on vault withdraw/redeem | W3-33 | covered |
| 24 | Dirty higher-order bits | EVM-82 | covered (gap before v2; closed by EVM-82) |
| 25 | Unsafe downcast | EVM-28 | covered |
| 26 | Small-type arithmetic overflow before upcast | EVM-28 | covered (partial before v2; closed by extensionension of EVM-28) |
| 27 | Missing chainId | W3-29 | covered |
| 28 | Chainlink staleness | EVM-40 | covered |
| 29 | Signed integer mishandling in assembly | EVM-82 | covered (gap before v2; closed by EVM-82) |
| 30 | ERC777 hook reentrancy | EVM-04 | covered |
| 31 | Proxy/implementation storage collision | EVM-08 | covered |
| 32 | Token decimal mismatch | W3-20, W3-14 | covered |
| 33 | ERC4626 caller-dependent conversion | EVM-47 | covered (partial before v2; closed by extensionension of EVM-47) |
| 34 | Permit front-run griefing | W3-32, EVM-20 | covered |
| 35 | Slippage at intermediate step | W3-33 | covered (partial before v2; closed by extensionension of W3-33) |
| 36 | False existence detection via balance at computed address | EVM-95 | covered (gap before v2; closed by EVM-95) |
| 37 | Missing cross-chain rate limits / circuit breakers | W3-50, W3-88 | covered (partial before v2; closed by W3-88) |
| 38 | Weak on-chain randomness | EVM-26 | covered |
| 39 | Spot price oracle | W3-11, EVM-44 | covered |
| 40 | Liquidation discount inconsistent across paths | W3-73 | covered (gap before v2; closed by W3-73) |
| 41 | Beacon proxy single point of failure | W3-09 | covered |
| 42 | Upgrade race / front-running | W3-08, W3-10 | covered (partial before v2; closed by extensionension of W3-10) |
| 43 | LST redemption rate vs market price | W3-15 | covered |
| 44 | returndatasize-as-zero assumption | EVM-86 | covered (gap before v2; closed by EVM-86) |
| 45 | ERC1155 fungible/NFT id collision | EVM-102 | covered (gap before v2; closed by EVM-102) |
| 46 | Array delete leaves zero gap | EVM-36 | covered (partial before v2; closed by extensionension of EVM-36) |
| 47 | Merkle leaf not bound to caller | proto-airdrop-launchpad, W3-36 | covered |
| 48 | Bridge chainId / message uniqueness | W3-53, W3-29 | covered (partial before v2; closed by extensionension of W3-53) |
| 49 | Quorum from live supply | proto-governance, W3-77 | covered (partial before v2; closed by W3-77) |
| 50 | Integer overflow/underflow | EVM-29, EVM-30 | covered |
| 51 | Share redemption at optimistic rate | W3-72 | covered (gap before v2; closed by W3-72) |
| 52 | Rounding in favor of user | W3-18 | covered |
| 53 | UUPS upgrade logic removed | EVM-10 | covered |
| 54 | Uninitialized implementation takeover | EVM-07 | covered |
| 55 | EIP-7702 EOA reentrancy and ETH transfer DoS | EVM-01, EVM-05, EVM-38, EVM-64 | covered (partial before v2; closed by extensionension of EVM-05, EVM-64) |
| 56 | Atomic JIT liquidity via flash accounting | EVM-110 | covered (gap before v2; closed by EVM-110) |
| 57 | Missing nonce | W3-28 | covered |
| 58 | ERC721A lazy ownership | EVM-100 | covered (gap before v2; closed by EVM-100) |
| 59 | No buffer between max LTV and liquidation threshold | W3-74 | covered (gap before v2; closed by W3-74) |
| 60 | Return bomb | EVM-34 | covered |
| 61 | Cross-contract reentrancy | EVM-02 | covered |
| 62 | Push payment DoS | W3-39 | covered |
| 63 | Diamond shared storage corruption | EVM-08 | covered |
| 64 | ERC721/1155 type confusion in marketplace | EVM-103 | covered (gap before v2; closed by EVM-103) |
| 65 | Flash loan callback validation | EVM-51, W3-45 | covered |
| 66 | ERC721 unsafe transfer to non-receiver | proto-nft | covered |
| 67 | Hardcoded calldataload offset / non-canonical ABI | EVM-85 | covered (gap before v2; closed by EVM-85) |
| 68 | EIP-7702 delegation initialization front-run | EVM-60 | covered (gap before v2; closed by EVM-60) |
| 69 | Free memory pointer corruption | EVM-83 | covered (gap before v2; closed by EVM-83) |
| 70 | Rebasing token accounting | W3-57 | covered |
| 71 | Nonce not incremented on reverted execution | W3-28 | covered (partial before v2; closed by extensionension of W3-28) |
| 72 | ERC721/1155 callback reentrancy | EVM-04 | covered |
| 73 | Minimum lock bypass via position modification | W3-87 | covered (gap before v2; closed by W3-87) |
| 74 | msg.value reuse | EVM-31 | covered |
| 75 | ERC4626 missing allowance in withdraw/redeem | EVM-107 | covered (gap before v2; closed by EVM-107) |
| 76 | Multi-block TWAP manipulation | W3-13 | covered |
| 77 | onERC721Received arbitrary caller spoofing | EVM-104 | covered (gap before v2; closed by EVM-104) |
| 78 | Governance precondition manipulation | W3-77 | covered (gap before v2; closed by W3-77) |
| 79 | Same-block deposit-withdraw snapshot benefits | proto-staking, W3-37 | covered |
| 80 | Idle asset dilution from sub-vault caps | W3-89 | covered (gap before v2; closed by W3-89) |
| 81 | Liquidation arithmetic reverts at extreme drops | W3-73 | covered (gap before v2; closed by W3-73) |
| 82 | Memory struct copy not written back | EVM-39 | covered |
| 83 | Non-standard permit interface | EVM-20 | covered |
| 84 | Zero-balance check dust DoS | W3-42, W3-40 | covered |
| 85 | Vault insolvency via rounding dust | W3-18 | covered |
| 86 | ERC721 approval not cleared in custom transfer | EVM-15, EVM-105 | covered (partial before v2; closed by EVM-105) |
| 87 | Vault harvest front-running | W3-37 | covered |
| 88 | validateUserOp not bound to nonce/chainId | EVM-66 | covered (gap before v2; closed by EVM-66) |
| 89 | Self-matched orders / wash trading | W3-82 | covered (gap before v2; closed by W3-82) |
| 90 | Block stuffing / subcall gas griefing | EVM-34, EVM-27 | covered (partial before v2; closed by extensionension of EVM-27) |
| 91 | Banned opcodes in AA validation phase | EVM-67 | covered (gap before v2; closed by EVM-67) |
| 92 | Flash-loan price manipulation | W3-11 | covered |
| 93 | Dust positions unliquidatable | proto-lending, W3-40 | covered |
| 94 | Profit tracking underflow blocks withdrawals | W3-21 | covered (partial before v2; closed by extensionension of W3-21) |
| 95 | Missing access modifier | W3-01 | covered |
| 96 | NFT staking records msg.sender instead of owner | EVM-104 | covered (gap before v2; closed by EVM-104) |
| 97 | Cross-chain deployment replay | EVM-49 | covered |
| 98 | abi.encodePacked collision | EVM-24 | covered |
| 99 | ERC1155 batch partial-state callback window | EVM-04, EVM-101 | covered (partial before v2; closed by EVM-101) |
| 100 | Arbitrary delegatecall | EVM-06 | covered |
| 101 | Cross-chain reentrancy via safe callbacks | EVM-04 | covered |
| 102 | Hook reentrancy for fee bypass | EVM-02 | covered |
| 103 | Signature malleability | EVM-22 | covered |
| 104 | Withdrawal queue bricked by zero entry | W3-40, W3-71 | covered (partial before v2; closed by W3-71) |
| 105 | Cross-message token identity mismatch | W3-30, W3-83 | covered (partial before v2; closed by W3-83) |
| 106 | First-swap extraction on new pools | proto-dex-amm, W3-08 | covered |
| 107 | ERC1155 receiver return value unchecked | EVM-101 | covered (gap before v2; closed by EVM-101) |
| 108 | Self-delegation doubles voting power | W3-79 | covered (gap before v2; closed by W3-79) |
| 109 | Expired oracle version assigned previous price | W3-12, W3-80 | covered (partial before v2; closed by W3-80) |
| 110 | Non-standard approve (zero-first / max revert) | EVM-19, W3-59 | covered (partial before v2; closed by extensionension of EVM-19) |
| 111 | ERC4626 round-trip profit | W3-18, EVM-47 | covered |
| 112 | Commit-reveal not bound to sender | W3-36 | covered |
| 113 | ERC4626 maxDeposit non-zero when paused | EVM-47 | covered |
| 114 | Permissionless accrueInterest griefing | W3-19 | covered |
| 115 | Proxy admin key compromise | W3-09 | covered |
| 116 | convertToAssets instead of previewWithdraw | EVM-47 | covered |
| 117 | MEV withdrawal before bad-debt socialization | W3-70 | covered (gap before v2; closed by W3-70) |
| 118 | EIP-7702 NFT callback revert on delegated EOA | EVM-64 | covered (gap before v2; closed by EVM-64) |
| 119 | State record overwrite without existence check | W3-84 | covered (gap before v2; closed by W3-84) |
| 120 | Empty swap path bypasses token validation | W3-83 | covered (gap before v2; closed by W3-83) |
| 121 | Missing slippage | W3-33 | covered |
| 122 | Nested mapping not cleared on delete | EVM-36 | covered |
| 123 | Assembly delegatecall missing return/revert propagation | EVM-86 | covered (gap before v2; closed by EVM-86) |
| 124 | Batch distribution dust residual | W3-67 | covered (partial before v2; closed by extensionension of W3-67) |
| 125 | Lazy epoch advancement skips periods | W3-76 | covered (gap before v2; closed by W3-76) |
| 126 | Dutch auction decay underflow | W3-21 | covered |
| 127 | ERC721Enumerable index corruption | EVM-15, EVM-105 | covered (partial before v2; closed by EVM-105) |
| 128 | Dead code after return | — | not-applicable: generic code quality; compiler warns |
| 129 | CREATE/CREATE2 failure returns zero | EVM-86 | covered (gap before v2; closed by EVM-86) |
| 130 | Proxy storage slot collision | EVM-08 | covered |
| 131 | Algorithmic complexity gas DoS | W3-38 | covered |
| 132 | Emergency mode state machine incompleteness | W3-49, W3-75 | covered (partial before v2; closed by W3-75) |
| 133 | Sentinel address operations | W3-60 | covered |
| 134 | Immutable / constructor arg misconfiguration | EVM-94 | covered (gap before v2; closed by EVM-94) |
| 135 | EIP-7702 delegation persists on revert | EVM-60 | covered (gap before v2; closed by EVM-60) |
| 136 | Fee accumulator rounding via large JIT | W3-19, EVM-110 | covered (partial before v2; closed by EVM-110) |
| 137 | Flash-loan governance | proto-governance | covered |
| 138 | Off-by-one in bounds | — | not-applicable: generic logic error, no distinct check |
| 139 | Open interest tracked pre-fee | W3-63 | covered |
| 140 | Admin parameter change mid-operation | W3-47, audit perspective 4 | covered |
| 141 | Interest rounds to zero, timestamp advances | W3-19 | covered |
| 142 | Oracle price update front-running | W3-12, W3-80 | covered (partial before v2; closed by W3-80) |
| 143 | Reorg double-spend | W3-55 | covered |
| 144 | Cross-function reentrancy | EVM-02 | covered |
| 145 | Liquidation blocked by external pool illiquidity | W3-41 | covered |
| 146 | OEV liquidation leakage | — | not-applicable: economic design choice, not a code flaw |
| 147 | ERC4626 mint/redeem asymmetry | W3-18, EVM-47 | covered |
| 148 | LayerZero delegate privilege escalation | EVM-76 | covered (gap before v2; closed by EVM-76) |
| 149 | Reverting external call in loop | W3-39 | covered |
| 150 | Cross-chain supply invariant violation | proto-bridge, EVM-78 | covered (partial before v2; closed by EVM-78) |
| 151 | No-bid auction fails to clear state | W3-75 | covered (gap before v2; closed by W3-75) |
| 152 | Non-atomic proxy initialization | W3-08 | covered |
| 153 | Hardcoded network-specific addresses | EVM-49 | covered |
| 154 | ERC-1271 delegated to untrusted module | EVM-69 | covered (gap before v2; closed by EVM-69) |
| 155 | notifyRewardAmount overwrites active period | W3-24 | covered (partial before v2; closed by extensionension of W3-24) |
| 156 | validateUserOp missing EntryPoint restriction | EVM-65 | covered (gap before v2; closed by EVM-65) |
| 157 | Transparent proxy admin routing | EVM-11 | covered |
| 158 | Intent solver suboptimal execution | W3-33 | covered |
| 159 | Pause blocks liquidations | W3-49 | covered |
| 160 | EIP-2981 royalty never enforced | — | not-applicable: royalty standard is advisory by design |
| 161 | Assembly silent overflow / div-by-zero | EVM-84 | covered (gap before v2; closed by EVM-84) |
| 162 | Zero-amount transfer revert | W3-59 | covered |
| 163 | Blacklist and whitelist not mutually exclusive | W3-02 | covered (partial before v2; closed by extensionension of W3-02) |
| 164 | extcodesize in constructor / delegated EOA | EVM-38, EVM-64 | covered (partial before v2; closed by EVM-64) |
| 165 | Missing chain ID validation in deploy config | EVM-49, EVM-93 | covered (partial before v2; closed by EVM-93) |
| 166 | Capacity competition between accounting variables | W3-61 | covered |
| 167 | Accrued interest omitted from health factor | W3-74 | covered (gap before v2; closed by W3-74) |
| 168 | Storage layout shift on upgrade | EVM-08, W3-10 | covered |
| 169 | Fee-on-transfer accounting | W3-56 | covered |
| 170 | Bridge global rate limit griefing | W3-88 | covered (gap before v2; closed by W3-88) |
| 171 | EIP-1167 implementation destruction | EVM-07, EVM-97 | covered (partial before v2; closed by EVM-97) |
| 172 | Position reduction triggers liquidation | W3-74 | covered (gap before v2; closed by W3-74) |
| 173 | ERC4626 deposit/withdraw share asymmetry | W3-18 | covered |
| 174 | Missing oracle price bounds | EVM-41, W3-16 | covered |
| 175 | Function selector clashing | EVM-11 | covered |
| 176 | Checkpoint overwrite same block | W3-79 | covered (gap before v2; closed by W3-79) |
| 177 | Default message library hijack | EVM-76 | covered (gap before v2; closed by EVM-76) |
| 178 | Immutable variable context mismatch | EVM-11 | covered |
| 179 | Calldata input malleability | EVM-85 | covered (gap before v2; closed by EVM-85) |
| 180 | On-chain slippage from manipulated pool | W3-35 | covered |
| 181 | Hardcoded zero slippage internal swaps | W3-33 | covered |
| 182 | Nonce gap / CREATE address mismatch | EVM-93 | covered (gap before v2; closed by EVM-93) |
| 183 | Unclaimed reward tokens from underlying | W3-90 | covered (gap before v2; closed by W3-90) |
| 184 | ERC4626 preview rounding violation | EVM-47 | covered |
| 185 | Missing/expired deadline | W3-34 | covered |
| 186 | Calldataload out-of-bounds read | EVM-85 | covered (gap before v2; closed by EVM-85) |
| 187 | lzRead stale state | EVM-79 | covered (gap before v2; closed by EVM-79) |
| 188 | Transient storage low-gas reentrancy | EVM-57, EVM-58 | covered (gap before v2; closed by EVM-57, EVM-58) |
| 189 | ERC4626 inflation | EVM-46, W3-22 | covered |
| 190 | Arbitrary external call | W3-06 | covered |
| 191 | msg.value vs computed amount | EVM-33 | covered |
| 192 | maxDeposit vs actual method | EVM-47 | covered |
| 193 | Function selector clash in proxy | EVM-11 | covered |
| 194 | LVR in constant-function AMMs | — | not-applicable: inherent AMM economics, not a code flaw |
| 195 | Delegation to address(0) blocks transfers | W3-79 | covered (gap before v2; closed by W3-79) |
| 196 | tx.origin authentication | EVM-13 | covered |
| 197 | Scratch space corruption across asm blocks | EVM-83 | covered (gap before v2; closed by EVM-83) |
| 198 | FIFO withdrawal ordering degrades yield | — | not-applicable: yield optimization, not a security flaw |
| 199 | Repeated liquidation of same position | W3-73 | covered (gap before v2; closed by W3-73) |
| 200 | ERC1155 uri() missing {id} | — | not-applicable: metadata cosmetic, no fund impact |
| 201 | Emission distribution before period update | W3-76 | covered (gap before v2; closed by W3-76) |
| 202 | Single-function reentrancy | EVM-01 | covered |
| 203 | Stale cached balance from direct transfers | W3-23 | covered |
| 204 | Duplicate items in user-supplied array | W3-66, W3-85 | covered (partial before v2; closed by W3-85) |
| 205 | Counterfactual wallet init params not bound | EVM-92 | covered (gap before v2; closed by EVM-92) |
| 206 | Metamorphic contract | EVM-48 | covered |
| 207 | ERC20 non-compliant returns/events | W3-51, EVM-18, EVM-105 | covered (partial before v2; closed by EVM-105) |
| 208 | Insufficient gas forwarding 63/64 | EVM-34 | covered |
| 209 | Blacklistable/pausable token in payment path | W3-59, W3-39 | covered |
| 210 | Deployer privilege retention | W3-48 | covered |
| 211 | mstore8 partial write dirty bytes | EVM-83 | covered (gap before v2; closed by EVM-83) |
| 212 | DVN collusion / insufficient diversity | EVM-76 | covered (gap before v2; closed by EVM-76) |
| 213 | Paymaster ERC20 payment deferred to postOp | EVM-68 | covered (gap before v2; closed by EVM-68) |
| 214 | Same-block vote-transfer-vote | proto-governance | covered |
| 215 | Depeg of pegged/wrapped asset | W3-15 | covered |
| 216 | Pending async callback with dependency swap | W3-47 | covered (partial before v2; closed by extensionension of W3-47) |
| 217 | Missing enforcedOptions (lzReceive gas) | EVM-77 | covered (gap before v2; closed by EVM-77) |
| 218 | Uniswap V4 hook access control / balanceOf | EVM-52, EVM-54 | covered (gap before v2; closed by EVM-52, EVM-54) |
| 219 | Chainlink feed deprecation / decimals | EVM-43, W3-14 | covered |
| 220 | EIP-7702 tx.origin == msg.sender bypass | EVM-38 | covered |
| 221 | Deployment tx front-running | W3-08 | covered |
| 222 | ecrecover returns address(0) | EVM-21 | covered |
| 223 | Non-atomic multi-contract deployment | W3-08, EVM-93 | covered (partial before v2; closed by EVM-93) |
| 224 | Division before multiplication | W3-17 | covered |
| 225 | CREATE2 address squatting | EVM-92 | covered (gap before v2; closed by EVM-92) |
| 226 | Write to arbitrary storage location | EVM-87 | covered (gap before v2; closed by EVM-87) |
| 227 | Withdrawal rate limit bypass via share transfer | W3-87 | covered (gap before v2; closed by W3-87) |
| 228 | Generalized frontrunner on value functions | W3-36 | covered |
| 229 | Ordered message channel blocking | W3-41, EVM-77 | covered (partial before v2; closed by EVM-77) |
| 230 | require(token.transfer()) on void-return | EVM-18 | covered |
| 231 | Insufficient return data length validation | EVM-17, EVM-86 | covered (partial before v2; closed by EVM-86) |
| 232 | UUPS _authorizeUpgrade missing access | EVM-09 | covered |
| 233 | Liquidated position continues accruing rewards | W3-24, W3-75 | covered (partial before v2; closed by W3-75) |
| 234 | Self-liquidation profit | W3-73 | covered (gap before v2; closed by W3-73) |
| 235 | Proposal executable before voting ends | W3-78 | covered (gap before v2; closed by W3-78) |
| 236 | Timelock anchored to deployment | proto-governance, W3-78 | covered (partial before v2; closed by W3-78) |
| 237 | ERC721Consecutive single-token batch | EVM-100 | covered (gap before v2; closed by EVM-100) |
| 238 | Reward snapshot JIT for LP rewards | proto-staking | covered |
| 239 | Partial liquidation leaves worse state | W3-73 | covered (gap before v2; closed by W3-73) |
| 240 | EIP-7702 cross-chain authorization replay | EVM-63 | covered (gap before v2; closed by EVM-63) |
| 241 | Non-atomic proxy deployment CPIMP | W3-08, EVM-96 | covered (partial before v2; closed by EVM-96) |
| 242 | EIP-7702 storage collision on redelegation | EVM-62 | covered (gap before v2; closed by EVM-62) |
| 243 | Read-only reentrancy | EVM-03 | covered |
| 244 | Delegatecall to untrusted callee | EVM-06 | covered |
| 245 | Staking reward front-run by new depositor | W3-24 | covered |
| 246 | Cached reward debt not reset after claim | W3-25 | covered |
| 247 | Reward accrual during zero-depositor period | W3-22 | covered (partial before v2; closed by extensionension of W3-22) |
| 248 | Borrower front-runs liquidation | — | not-applicable: topping up is legitimate user behavior |
| 249 | Diamond cross-facet storage collision | EVM-08 | covered |
| 250 | ERC1155 setApprovalForAll all-id access | — | not-applicable: standard design; user/frontend risk |
| 251 | Invariant enforced on one path only | W3-02, W3-61, W3-86 | covered (partial before v2; closed by W3-86) |
| 252 | Missing `_debit` authorization in OFT | EVM-78 | covered (gap before v2; closed by EVM-78) |
| 253 | ERC1155 id-based roles with mintable role ids | EVM-102 | covered (gap before v2; closed by EVM-102) |
| 254 | ERC1155 burn without caller authorization | W3-01 | covered |
| 255 | Cross-chain address ownership variance | EVM-49, EVM-79 | covered (partial before v2; closed by EVM-79) |
| 256 | ERC1155 totalSupply stale in mint callback | EVM-04, EVM-101 | covered (partial before v2; closed by EVM-101) |
| 257 | Solmate SafeTransferLib no code check | EVM-17 | covered |
| 258 | Re-initialization attack | W3-10, EVM-12 | covered |
| 259 | Protocol fee inflates reward accumulator | W3-24 | covered |
| 260 | OFT shared decimals truncation | W3-54 | covered |
| 261 | Wrong feed for derivative asset | W3-15 | covered |
| 262 | Merkle second preimage | proto-airdrop-launchpad, EVM-109 | covered (partial before v2; closed by EVM-109) |
| 263 | Fake peer via setPeer | W3-52, W3-01 | covered |
| 264 | Diamond facet selector collision | EVM-11 | covered |
| 265 | Bytecode verification mismatch | EVM-50, EVM-93 | covered (partial before v2; closed by EVM-93) |
| 266 | Missing onERC1155BatchReceived | EVM-101 | covered (gap before v2; closed by EVM-101) |

## 2. Gap lines from the other lists and how v2 closed them

| Theme (sources) | v2 |
|---|---|
| Inline assembly arithmetic, memory safety, arbitrary `sstore` (SOL-Basics-Math-11, S7.1.A7, SCWE-039/057/123) | EVM-82–87 |
| Calldata / return-data length, `abi.decode` of untrusted data (SOL-LL-1, S7.2.A8, SCWE-095/120/122/154) | EVM-85, EVM-86, EVM-88 |
| Precompile return size (SOL-LL-4) | extension of EVM-21 |
| Catch-all fallback / phantom functions (SOL-LL-2, SCWE-043) | EVM-88 (fallback that succeeds for a wrong selector), EVM-20 |
| `nonReentrant` modifier order; inheritance linearization, shadowing, default visibility (SOL-Heuristics-4, SOL-Basics-Inheritance-4, SCWE-006/010/045/064/068/069/097) | EVM-117 |
| Small-type literal overflow (SOL-Basics-Math-3, SOL-Basics-Type-2, S7.1.A3) | extension of EVM-28 |
| Deprecated builtins (S2.1.A2, SCWE-009/072) | not added: compiler warnings and EVM-50 cover them; no exploit class of its own |
| Bitwise and manual packing errors (SCWE-040/066) | EVM-82 (masks, packed-slot reads) |
| Right-to-left override characters, custom-error misuse (SCWE-076/152) | not added: style; reported as P3 hardening when seen |
| Constructor / immutable parameters not validated (SCWE-145) | EVM-94 |
| OpenZeppelin version advisories (SOL-Basics-VI-OVI-2..18, S6.1.A3, S8.2.A2/A6, SCWE-089) | extension of EVM-50 (advisory list), EVM-109 (multiproof), EVM-100 (ERC721Consecutive) |
| Mixing `contracts` and `contracts-upgradeable` (SOL-Basics-PU-8) | EVM-12 (existing; initializer chain) |
| ERC165 / interface completeness, dual 721+1155 (SOL-Basics-Inheritance-2/3, SOL-Heuristics-6, SOL-Token-NfE1-5/6, SOL-Token-FE-16) | EVM-103, EVM-105 |
| Pre-ERC721 NFTs (CryptoPunks) (SOL-Token-NfE1-8) | not added: rare; proto-nft lists non-standard collections |
| ERC677 / ERC1363 hooks (LEA:HundredFinance) | extension of EVM-04 |
| CREATE address after reorg (SOL-Basics-BR-1, S5.3.A3, SCWE-051) | extension of EVM-48, EVM-92 |
| L1→L2 aliasing, forced inclusion, `tx.origin` on L2 (SOL-McCc-4, S10.2.A2) | EVM-80, EVM-81 |
| Per-chain feeds, token order, fee tier (SOL-Defi-Oracle-6/9, SOL-Integrations-Uniswap-3/10) | EVM-49, EVM-93, EVM-94 (per-chain config and constructor arguments) |
| Upgrade authority differs per chain (SOL-McCc-7) | EVM-49, EVM-99 |
| EIP-1559 basefee / gas-price logic (SCWE-127) | not added: rare; EVM-27 covers chain-dependent assumptions |
| Beacon proxies (SCWE-118/119, SC10:2026) | extension of EVM-12 (beacon reinitializer), EVM-99 (beacon owner) |
| Cheap-gas chain griefing (SOL-McCc-5) | W3-38, W3-40 (existing) |
| Aave / Compound / Balancer / LST quirks (SOL-Integrations-AC-*, Balancer-*, LSD-*) | EVM-120, EVM-116, W3-90 |
| Beacon deposit withdrawal-credential front-running (SOL-Defi-LSD-1) | proto-restaking-lrt pattern 1 |
| Chainlink VRF (SOL-Integrations-Chainlink-VRF-1..4, S5.3.A1, S7.2.B2, SCWE-115) | EVM-119 |
| Safe modules and guards (SOL-Integrations-GS-1/2, S4.1.C3) | EVM-118, proto-aa-wallets |
| Direct `pool.swap()` calls (SOL-Integrations-Uniswap-6) | EVM-114, EVM-51 |
| Large calldata griefing (SOL-EC-8) | EVM-34 (existing) |
| Blocking channels, CCIP manual execution (SOL-Integrations-LayerZero-2/5, CCIP-8, S8.2.A1, S5.4.A4) | EVM-77 |
| Destination gas and options (SOL-Integrations-LayerZero-3, CCIP-7, SCWE-087/094) | EVM-77 |
| Messaging trust config, `_lzSend` bypass, send-side allowlist (SOL-Integrations-LayerZero-4/6, CCIP-2, S5.1.A1) | EVM-76 |
| Bridged-token attributes, ONFT burn, `_debitFrom`, pool type mismatch (SOL-McCc-13, LayerZero-1, CCIP-5, SCWE-096) | EVM-78, W3-88 |
| Malformed payload blocks the lane (SOL-Integrations-Chainlink-CCIP-3) | EVM-77 |
| Off-by-one, loop edges, logical operators, stale index (SOL-Basics-Math-10, SOL-Heuristics-7/8, SOL-Basics-AL-*, S3.3.A1, S7.2.A7/A9/B3) | W3-92 |
| Division by zero (SOL-Basics-Math-6, SOL-LL-5, S7.1.A4) | EVM-84 (Yul), W3-21 (existing) |
| Split vs aggregate rounding (SOL-Basics-AL-6, SOL-Heuristics-17, S7.2.A5) | W3-17, W3-18 (existing), extension of W3-67 |
| Caller-built context blobs (LEA:Superfluid) | EVM-85, W3-30 (existing) |
| Privilege transfer in flight (SOL-Basics-AC-5, S1.1.B4) | W3-04, W3-47 (existing) |
| Pause bypass on some entry points (SOL-Defi-LSD-5) | W3-86 |
| Protocol's own contracts as user input (SOL-Heuristics-9, S4.1.B1) | EVM-115 |
| Migration and deprecation (S1.2.B1–B3, LEA:TempleDao) | W3-93 |
| Governance proposal mechanics (S1.3.A4, SCWE-100/136) | W3-94, W3-77, W3-78 |
| Rate limiting (SCWE-077) | W3-88 |
| Failed-execution replay (SOL-AM-ReplayAttack-1) | extension of W3-28 |
| Sybil resistance (SOL-AM-SybilAttack-1) | W3-87 (per-address limits), proto-airdrop-launchpad (existing) |
| State griefing by tiny front-runs (SOL-AM-GA-1) | W3-40, W3-42 (existing) |
| Double-entrypoint tokens (SOL-Token-FE-5, S11.1.A2, LEA:Compound) | EVM-108 |
| Flash-mintable tokens (SOL-Token-FE-9) | extension of W3-59 |
| Approval edge cases, uint96 allowances (SOL-Defi-General-6, SOL-Token-FE-14) | extension of EVM-19, EVM-74 |
| Third-party rewards on held assets (SOL-Defi-General-2, SOL-Integrations-AC-7, SOL-Token-NfE1-7) | W3-90 |
| Slippage at the last step (SOL-Defi-AS-14, SOL-Integrations-Uniswap-8) | extension of W3-33 |
| Oracle update front-running (SOL-Defi-Oracle-10, S5.2.B3) | W3-80 |
| Liquidation mechanics (SOL-Defi-Lending-5/6/10/11) | W3-73, W3-74 |
| Reserves lent out or swapped against (SOL-Defi-AS-3) | W3-86 |
| Forked code review (SOL-Defi-AS-4) | EVM-113 (V2 forks); sec-audit Step 1 records upstream diffs |
| Merkle root publication window (SOL-HMT-1) | EVM-109, proto-airdrop-launchpad (existing) |
| NFT metadata and stale approvals (S11.2.A2, SOL-Token-NfE1-4) | EVM-105 |
| Aggregate signatures (SCWE-131) | extension of W3-29 |
| Off-chain ECDSA nonce reuse (SCWE-114) | W3-48 (key management, existing) |
| ZK verifiers and privacy pools (S9.2.B1–C2) | proto-zk-privacy |
| HTLC / atomic swaps (S5.3.B1–B3) | not added: rare in audited code; W3-31 (expiry) and W3-55 (finality) apply |
| Protocol types without a page | proto-restaking-lrt, proto-perps-derivatives, proto-intents-orderbook, proto-auctions, proto-options, proto-prediction-markets, proto-aa-wallets, proto-zk-privacy |


## 3. Other lists, mapped against v1

The tables keep the v1 status; section 2 records what changed.

### A1. Cyfrin audit-checklist (Solodit checklist)

Source: github.com/Cyfrin/audit-checklist `checklist.json` (main). **License: none declared** (no LICENSE file, GitHub license = null; all rights reserved by default) — map/link only, do not copy text. 370 items.

| source id | short title | covered by (EVM-/W3- ids) | status |
|---|---|---|---|
| SOL-AM-DOSA-1 | Is the withdrawal pattern followed to prevent denial of service? | W3-39 | covered |
| SOL-AM-DOSA-2 | Is there a minimum transaction amount enforced? | W3-40, W3-19 | covered |
| SOL-AM-DOSA-3 | How does the protocol handle tokens with blacklisting functionality? | W3-59, W3-39 | covered |
| SOL-AM-DOSA-4 | Can forcing the protocol to process a queue lead to DOS? | W3-38, W3-40, proto-staking #5 | covered |
| SOL-AM-DOSA-5 | What happens with low decimal tokens that might cause DOS? | W3-19, W3-20 | covered |
| SOL-AM-DOSA-6 | Does the protocol handle external contract interactions safely? | W3-41 | covered |
| SOL-AM-DA-1 | Does the protocol rely on `balance` or `balanceOf` instead of internal accounting? | W3-23, EVM-32 | covered |
| SOL-AM-FrA-1 | Are "get-or-create" patterns protected against front-running attacks? | W3-08, W3-36, W3-68 | covered |
| SOL-AM-FrA-2 | Are two-transaction actions designed to be safe from frontrunning? | W3-08, W3-36 | covered |
| SOL-AM-FrA-3 | Can users maliciously cause others' transactions to revert by preempting with dust? | W3-40, W3-32 | covered |
| SOL-AM-FrA-4 | Is the protocol using a properly user-bound commit-reveal scheme? | W3-36 | covered |
| SOL-AM-GA-1 | Is there an external function that relies on states that can be changed by others? | W3-40, W3-42 | partial — generic front-run state-change griefing not explicit |
| SOL-AM-GA-2 | Can the contract operations be manipulated with precise gas limit specifications? | EVM-34 | covered |
| SOL-AM-MA-1 | Is block.timestamp used for time-sensitive operations? | EVM-27 | covered |
| SOL-AM-MA-2 | Is the contract using block properties like timestamp or difficulty for randomness genera… | EVM-26 | covered |
| SOL-AM-MA-3 | Is contract logic sensitive to transaction ordering? | W3-36, W3-33 | covered |
| SOL-AM-PMA-1 | Is the price calculated by the ratio of token balances? | W3-11, W3-23 | covered |
| SOL-AM-PMA-2 | Is the price calculated from DEX liquidity pool spot prices? | W3-11, EVM-44 | covered |
| SOL-AM-ReentrancyAttack-1 | Is there a view function that can return a stale value during interactions? | EVM-03 | covered |
| SOL-AM-ReentrancyAttack-2 | Is there any state change after interaction to an external contract? | EVM-01, EVM-02 | covered |
| SOL-AM-ReplayAttack-1 | Are there protections against replay attacks for failed transactions? | W3-28, W3-53 | partial — nonce not consumed on failed execution, then replayed |
| SOL-AM-ReplayAttack-2 | Is there protection against replaying signatures on different chains? | W3-29 | covered |
| SOL-AM-RP-1 | Can the admin of the protocol pull assets from the protocol? | W3-46 | covered |
| SOL-AM-SandwichAttack-1 | Does the protocol have an explicit slippage protection on user interactions? | W3-33 | covered |
| SOL-AM-SybilAttack-1 | Is there a mechanism depending on the number of users? | proto-airdrop #6, proto-governance #4 | partial — sybil on user-count/utilization-based rewards not generic |
| SOL-Basics-AC-1 | Did you clarify all the actors and their allowed interactions in the protocol? | Audit perspective 1, W3-01..06 | covered |
| SOL-Basics-AC-2 | Are there functions lacking proper access controls? | W3-01 | covered |
| SOL-Basics-AC-3 | Do certain addresses require whitelisting? | W3-43, W3-06 | covered |
| SOL-Basics-AC-4 | Does the protocol allow transfer of privileges? | W3-04 | covered |
| SOL-Basics-AC-5 | What happens during the transfer of privileges? | W3-04 | partial — protocol behaviour while role transfer pending |
| SOL-Basics-AC-6 | Does the contract inherit others? | EVM-15 | covered |
| SOL-Basics-AC-7 | Does the contract use `tx.origin` in validation? | EVM-13 | covered |
| SOL-Basics-AL-1 | What happens on the first and the last cycle of the iteration? | W3-67 | partial — generic first/last-iteration edge cases |
| SOL-Basics-AL-4 | How does the protocol remove an item from an array? | EVM-36 | covered |
| SOL-Basics-AL-5 | Does any function get an index of an array as an argument? | EVM-36 | partial — user-supplied index validation / stale index |
| SOL-Basics-AL-6 | Is the summing of variables done accurately compared to separate calculations? | W3-17, W3-67 | partial — sum-of-roundings vs rounding-of-sum check |
| SOL-Basics-AL-7 | Is it fine to have duplicate items in the array? | W3-66 | covered |
| SOL-Basics-AL-8 | Is there any issue with the first and the last iteration? | W3-67 | partial — generic first/last-iteration edge cases |
| SOL-Basics-AL-9 | Is there possibility of iteration of a huge array? | W3-38 | covered |
| SOL-Basics-AL-10 | Is there a potential for a Denial-of-Service (DoS) attack in the loop? | W3-38, W3-39 | covered |
| SOL-Basics-AL-11 | Is `msg.value` used within a loop? | EVM-31 | covered |
| SOL-Basics-AL-12 | Is there a loop to handle batch fund transfer? | W3-39 | covered |
| SOL-Basics-AL-13 | Is there a break or continue inside a loop? | - | gap |
| SOL-Basics-BR-1 | Does the protocol implement a factory pattern using the CREATE opcode? | - | gap |
| SOL-Basics-Event-1 | Does the protocol emit events on important state changes? | W3-51 | covered |
| SOL-Basics-Function-1 | Are the inputs validated? | W3-04, W3-27, W3-43 | covered |
| SOL-Basics-Function-2 | Are the outputs validated? | W3-44 | covered |
| SOL-Basics-Function-3 | Can the function be front-run? | W3-36, W3-32 | covered |
| SOL-Basics-Function-4 | Are the code comments coherent with the implementation? | - | not-applicable — documentation/code-comment consistency |
| SOL-Basics-Function-5 | Can edge case inputs (0, max) result in unexpected behavior? | W3-19, W3-21, Audit perspective 2 | covered |
| SOL-Basics-Function-6 | Does the function allow arbitrary user input? | W3-06, W3-43 | covered |
| SOL-Basics-Function-7 | Should it be `external`/`public`? | W3-01 | covered |
| SOL-Basics-Function-8 | Does this function need to be called by only EOA or only contracts? | EVM-38 | covered |
| SOL-Basics-Function-9 | Does this function need to be restricted for specific callers? | W3-01 | covered |
| SOL-Basics-Inheritance-1 | Is it necessary to limit visibility of parent contract's public functions? | EVM-15 | covered |
| SOL-Basics-Inheritance-2 | Were all necessary functions implemented to fulfill inheritance purpose? | EVM-47 | partial — generic standard/interface completeness beyond ERC4626 |
| SOL-Basics-Inheritance-3 | Has the contract implemented an interface? | EVM-47 | partial — generic standard/interface completeness beyond ERC4626 |
| SOL-Basics-Inheritance-4 | Does the inheritance order matter? | EVM-08 | partial — C3 linearization / super-call order semantics |
| SOL-Basics-Initialization-1 | Are important state variables initialized properly? | EVM-12, W3-64 | covered |
| SOL-Basics-Initialization-2 | Has the contract inherited OpenZeppelin's Initializable? | EVM-07 | covered |
| SOL-Basics-Initialization-3 | Does the contract have a separate initializer function other than a constructor? | EVM-07, EVM-11 | covered |
| SOL-Basics-Map-1 | Is there need to delete the existing item from a map? | EVM-36 | covered |
| SOL-Basics-Math-1 | Is the mathematical calculation accurate? | W3-17..21 | covered |
| SOL-Basics-Math-2 | Is there any loss of precision in time calculations? | W3-17 | covered |
| SOL-Basics-Math-3 | Are you aware that expressions like `1 day` are cast to `uint24`, potentially causing ove… | EVM-28 | partial — time-unit literal small-type overflow (uint24) |
| SOL-Basics-Math-4 | Is there any case where dividing is done before multiplication? | W3-17 | covered |
| SOL-Basics-Math-5 | Does the rounding direction matter? | W3-18 | covered |
| SOL-Basics-Math-6 | Is there a possibility of division by zero? | W3-21 | partial — division-by-zero on empty state not explicit |
| SOL-Basics-Math-7 | Even in versions like `>0.8.0`, have you ensured variables won't underflow or overflow le… | W3-21 | covered |
| SOL-Basics-Math-8 | Are you aware that assigning a negative value to an unsigned integer causes a revert? | W3-21, EVM-28 | covered |
| SOL-Basics-Math-9 | Have you properly reviewed all usages of `unchecked{}`? | EVM-29 | covered |
| SOL-Basics-Math-10 | In comparisons using < or >, should you instead be using ≤ or ≥? | - | gap |
| SOL-Basics-Math-11 | Have you taken into consideration mathematical operations in inline assembly? | - | gap |
| SOL-Basics-Math-12 | What happens for the minimum/maximum values included in the calculation? | W3-21 | covered |
| SOL-Basics-Payment-1 | Is it possible for the receiver to revert? | W3-39 | covered |
| SOL-Basics-Payment-2 | Does the function gets the payment amount as a parameter? | EVM-33 | covered |
| SOL-Basics-Payment-3 | Are there vulnerabilities related to force-feeding? | EVM-32 | covered |
| SOL-Basics-Payment-4 | What is the minimum deposit/withdrawal amount? | W3-40, W3-19 | covered |
| SOL-Basics-Payment-5 | How is the withdrawal handled? | W3-39 | covered |
| SOL-Basics-Payment-6 | Is `transfer()` or `send()` used for sending ETH? | EVM-05 | covered |
| SOL-Basics-Payment-7 | Is it possible for native ETH to be locked in the contract? | EVM-33 | covered |
| SOL-Basics-PU-1 | Is there a constructor in the proxied contract? | EVM-11 | covered |
| SOL-Basics-PU-2 | Is the `initializer` modifier applied to the `initialization()` function? | EVM-07 | covered |
| SOL-Basics-PU-3 | Is the upgradable version used for initialization? | EVM-12 | covered |
| SOL-Basics-PU-4 | Is the `authorizeUpgrade()` function properly secured in a UUPS setup? | EVM-09 | covered |
| SOL-Basics-PU-5 | Is the contract initialized? | EVM-07, W3-08 | covered |
| SOL-Basics-PU-6 | Are `selfdestruct` and `delegatecall` used within the implementation contracts? | EVM-07, EVM-48 | covered |
| SOL-Basics-PU-7 | Are values in immutable variables preserved between upgrades? | EVM-11 | covered |
| SOL-Basics-PU-8 | Has the contract inherited the correct branch of OpenZeppelin library? | EVM-12 | partial — mixing contracts vs contracts-upgradeable packages |
| SOL-Basics-PU-9 | Could an upgrade of the contract result in storage collision? | EVM-08 | covered |
| SOL-Basics-PU-10 | Are the order and types of storage variables consistent between upgrades? | EVM-08, W3-10 | covered |
| SOL-Basics-Type-1 | Is there a forced type casting? | EVM-28 | covered |
| SOL-Basics-Type-2 | Does the protocol use time units like `days`? | EVM-28 | partial — time-unit literal small-type overflow (uint8) |
| SOL-Basics-VI-EAI-1 | EIP-4758: Does the contract use `selfdestruct()`? | EVM-48, EVM-32 | covered |
| SOL-Basics-VI-OVI-1 | Does the contract use `ERC2771Context`? (version >=4.0.0 <4.9.3) | EVM-14 | covered |
| SOL-Basics-VI-OVI-2 | Does the contract use OpenZeppelin's GovernorCompatibilityBravo? (version >=4.3.0 <4.8.3) | EVM-50 | partial — no OZ library advisory/version table |
| SOL-Basics-VI-OVI-3 | Does the contract use OpenZeppelin's ECDSA.recover or ECDSA.tryRecover? (version <4.7.3) | EVM-22, EVM-50 | partial — no OZ advisory version table |
| SOL-Basics-VI-OVI-4 | Does the contract use OpenZeppelin's ERC777? (version <3.4.0-rc.0) | EVM-04, EVM-50 | partial — no OZ advisory version table |
| SOL-Basics-VI-OVI-5 | Does the contract use OpenZeppelin's `MerkleProof`? (version >=4.7.0 <4.9.2) | proto-airdrop, EVM-50 | partial — no OZ advisory version table (multiproof) |
| SOL-Basics-VI-OVI-6 | Does the contract use OpenZeppelin's Governor or GovernorCompatibilityBravo? (version >=4… | EVM-50 | partial — no OZ library advisory/version table |
| SOL-Basics-VI-OVI-7 | Does the contract use OpenZeppelin's TransparentUpgradeableProxy? (version >=3.2.0 <4.8.3) | EVM-11, EVM-50 | partial — no OZ advisory version table |
| SOL-Basics-VI-OVI-8 | Does the contract use OpenZeppelin's ERC721Consecutive?(version >=4.8.0 <4.8.2) | EVM-50 | partial — no OZ library advisory/version table |
| SOL-Basics-VI-OVI-9 | Does the contract use OpenZeppelin's ERC165Checker or ERC165CheckerUpgradeable? (version… | EVM-50 | partial — no OZ library advisory/version table |
| SOL-Basics-VI-OVI-10 | Does the contract use OpenZeppelin's LibArbitrumL2 or CrossChainEnabledArbitrumL2? (versi… | EVM-50 | partial — no OZ library advisory/version table |
| SOL-Basics-VI-OVI-11 | Does the contract use OpenZeppelin's GovernorVotesQuorumFraction? (version >=4.3.0 <4.7.2) | EVM-50 | partial — no OZ library advisory/version table |
| SOL-Basics-VI-OVI-12 | Does the contract use OpenZeppelin's SignatureChecker? (version >=4.1.0 <4.7.1) | EVM-50 | partial — no OZ library advisory/version table |
| SOL-Basics-VI-OVI-13 | Does the contract use OpenZeppelin's ERC165Checker? (version >=4.0.0 <4.7.1) | EVM-50 | partial — no OZ library advisory/version table |
| SOL-Basics-VI-OVI-14 | Does the contract use OpenZeppelin's GovernorCompatibilityBravo? (version >=4.3.0 <4.4.2) | EVM-50 | partial — no OZ library advisory/version table |
| SOL-Basics-VI-OVI-15 | Does the contract use OpenZeppelin's Initializable? (version >=3.2.0 <4.4.1) | EVM-12, EVM-50 | partial — no OZ advisory version table |
| SOL-Basics-VI-OVI-16 | Does the contract use OpenZeppelin's ERC1155? (version >=4.2.0 <4.3.3) | EVM-50 | partial — no OZ library advisory/version table |
| SOL-Basics-VI-OVI-17 | Does the contract use OpenZeppelin's UUPSUpgradeable? (version >=4.1.0 <4.3.2) | EVM-07 | covered |
| SOL-Basics-VI-OVI-18 | Does the contract use OpenZeppelin's TimelockController? (version >=4.0.0-beta.0 <4.3.1\\… | proto-governance, EVM-50 | partial — no OZ advisory version table |
| SOL-Basics-VI-SVI-1 | Does the contract encode storage structs or arrays with types under 32 bytes directly usi… | EVM-50 | covered |
| SOL-Basics-VI-SVI-2 | Are there any instances where empty strings are directly passed to function calls? (versi… | EVM-50 | covered |
| SOL-Basics-VI-SVI-3 | Does the optimizer replace specific constants with alternative computations? (version ~0.… | EVM-50 | covered |
| SOL-Basics-VI-SVI-4 | Does the contract use `abi.encodePacked`, especially in hash generation? (version >= 0.8.… | EVM-24, EVM-50 | covered |
| SOL-Basics-VI-SVI-5 | BUILD: Is the contract optimized using sequences containing FullInliner with non-expressi… | EVM-50 | covered |
| SOL-Basics-VI-SVI-6 | Are there any functions that conditionally terminate inside an inline assembly? (version… | EVM-50 | covered |
| SOL-Basics-VI-SVI-7 | Are tuples containing a statically-sized calldata array at the end being ABI-encoded? (ve… | EVM-50 | covered |
| SOL-Basics-VI-SVI-8 | Does the contract have functions that copy `bytes` arrays from memory or calldata directl… | EVM-50 | covered |
| SOL-Basics-VI-SVI-9 | Is there a function with multiple inline assembly blocks? (version 0.8.13~0.8.14) | EVM-50 | covered |
| SOL-Basics-VI-SVI-10 | Is a nested array being ABI-encoded or passed directly to an external function? (version… | EVM-50 | covered |
| SOL-Basics-VI-SVI-11 | Is `abi.encodeCall` used together with fixed-length bytes literals? (version 0.8.11~0.8.1… | EVM-50 | covered |
| SOL-Basics-VI-SVI-12 | Is there any user defined types based on types shorter than 32 bytes? (version =0.8.8) | EVM-50 | covered |
| SOL-Basics-VI-SVI-13 | Is there an immutable variable of signed integer type shorter than 256 bits? (version 0.6… | EVM-50 | covered |
| SOL-Basics-VI-SVI-14 | Is there any use of `abi.encode` on memory with multi-dimensional array or structs? (vers… | EVM-50 | covered |
| SOL-Basics-VI-SVI-15 | Is there an inline assembly block with `keccak256` inside? (version ~0.8.2) | EVM-50 | covered |
| SOL-Basics-VI-SVI-16 | Is there a copy of an empty `bytes` or `string` from `memory` or `calldata` to `storage`?… | EVM-50 | covered |
| SOL-Basics-VI-SVI-17 | Is there a dynamically-sized storage-array with types of size at most 16 bytes? (version… | EVM-50 | covered |
| SOL-Basics-VI-SVI-18 | Does the library use contract types in events? (version 0.5.0~0.5.7) | EVM-50 | covered |
| SOL-Basics-VI-SVI-19 | Does the contract use internal library functions with calldata parameters via `using for`… | EVM-50 | covered |
| SOL-Basics-VI-SVI-20 | Are string literals with double backslashes passed directly to external or encoding funct… | EVM-50 | covered |
| SOL-Basics-VI-SVI-21 | Does the contract access slices of dynamic arrays, especially multi-dimensional ones? (ve… | EVM-50 | covered |
| SOL-Basics-VI-SVI-22 | Is there a contract with creation code, no constructor, but a base with a constructor tha… | EVM-50 | covered |
| SOL-Basics-VI-SVI-23 | Does the contract create extremely large memory arrays? (version 0.2.0~0.6.4) | EVM-50 | covered |
| SOL-Basics-VI-SVI-24 | Does the contract's inline assembly with Yul optimizer use assignments inside for loops c… | EVM-50 | covered |
| SOL-Basics-VI-SVI-25 | Does the contract allow private methods to be overridden by inheriting contracts? (versio… | EVM-50 | covered |
| SOL-Basics-VI-SVI-26 | Is there any Yul's continue or break statement inside the loop?? (version 0.5.8~0.5.15) | EVM-50 | covered |
| SOL-Basics-VI-SVI-27 | Are both experimental ABIEncoderV2 and Yul optimizer activated? (version =0.5.14) | EVM-50 | covered |
| SOL-Basics-VI-SVI-28 | Does the contract read from calldata structs with dynamic yet statically-sized members? (… | EVM-50 | covered |
| SOL-Basics-VI-SVI-29 | Does the contract assign arrays of signed integers to differently typed storage arrays? (… | EVM-50 | covered |
| SOL-Basics-VI-SVI-30 | Does the contract directly encode storage arrays with structs or static arrays in externa… | EVM-50 | covered |
| SOL-Basics-VI-SVI-31 | Does the contract's constructor accept structs or arrays with dynamic arrays? (version 0.… | EVM-50 | covered |
| SOL-Basics-VI-SVI-32 | Are uninitialized internal function pointers created in the constructor being called? (ve… | EVM-50 | covered |
| SOL-Basics-VI-SVI-33 | Are uninitialized internal function pointers created in the constructor being called? (ve… | EVM-50 | covered |
| SOL-Basics-VI-SVI-34 | Does the library use contract types in events? (version 0.3.0~0.4.25) | EVM-50 | covered |
| SOL-Basics-VI-SVI-35 | Does the contract encode storage structs or arrays with types under 32 bytes directly usi… | EVM-50 | covered |
| SOL-Basics-VI-SVI-36 | Does the contract's optimizer handle byte opcodes with a second argument of 31 or an equi… | EVM-50 | covered |
| SOL-Basics-VI-SVI-37 | Are there double bitwise shifts with large constants that might sum up to overflow 256 bi… | EVM-50 | covered |
| SOL-Basics-VI-SVI-38 | Is the ** operator used with an exponent type shorter than 256 bits? (version ~0.4.24) | EVM-50 | covered |
| SOL-Basics-VI-SVI-39 | Are structs used in the logged events? (version 0.4.17~0.4.24) | EVM-50 | covered |
| SOL-Basics-VI-SVI-40 | Are functions returning multi-dimensional fixed-size arrays called? (version 0.1.4~0.4.21) | EVM-50 | covered |
| SOL-Basics-VI-SVI-41 | Does the contract use both new-style and old-style constructors simultaneously? (version… | EVM-50 | covered |
| SOL-Basics-VI-SVI-42 | Is there a function name crafted to potentially override the fallback function execution?… | EVM-50 | covered |
| SOL-Basics-VI-SVI-43 | Is the low-level .delegatecall() used without checking the actual execution outcome? (ver… | EVM-16, EVM-50 | covered |
| SOL-Basics-VI-SVI-44 | Is the ecrecover() function used without validating its input? (version ~0.4.13) | EVM-21, EVM-50 | covered |
| SOL-Basics-VI-SVI-45 | Is the `.selector` member accessed on complex expressions? (version 0.6.2~0.8.20) | EVM-50 | covered |
| SOL-Basics-VI-SVI-46 | Is there any inconsistency (`memory` vs `calldata`) in the param type during inheritance?… | EVM-50 | covered |
| SOL-Basics-VI-SVI-47 | Are there any functions with the same name and parameter type inside the same contract? (… | EVM-50 | covered |
| SOL-Basics-VI-SVI-48 | Does the contract use tuple assignments with multi-stack-slot components, like nested tup… | EVM-50 | covered |
| SOL-CR-1 | What happens to the user accounting in special conditions? | W3-49 | covered |
| SOL-CR-2 | Is there a pause mechanism? | W3-50 | covered |
| SOL-CR-3 | Is there a functionality for the admin to withdraw from the protocol? | W3-46 | covered |
| SOL-CR-4 | Can the admin change critical protocol property immediately? | W3-47, W3-09 | covered |
| SOL-CR-5 | Is there any admin setter function missing events? | W3-51 | covered |
| SOL-CR-6 | How is the ownership/privilege transferred?? | W3-04 | covered |
| SOL-CR-7 | Is there a proper validation in privileged setter functions? | W3-27 | covered |
| SOL-Defi-AS-1 | Is hardcoded slippage used? | W3-33 | covered |
| SOL-Defi-AS-2 | Is there a deadline protection? | W3-34 | covered |
| SOL-Defi-AS-3 | Is there a validation check for protocol reserves? | proto-lending, proto-dex-amm | partial — protocol reserves/fees lendable or unvalidated |
| SOL-Defi-AS-4 | Does the AMM utilize forked code? | W3-69, EVM-30 | partial — forked-code diff review guidance |
| SOL-Defi-AS-5 | Are there rounding issues in product constant formulas? | proto-dex-amm #6 #8, W3-69 | covered |
| SOL-Defi-AS-6 | Can arbitrary calls be made from user input? | W3-06 | covered |
| SOL-Defi-AS-7 | Is there a mechanism in place to protect against excessive slippage? | W3-33 | covered |
| SOL-Defi-AS-8 | Does the AMM properly handle tokens of varying decimal configurations and token types? | W3-20, W3-56 | covered |
| SOL-Defi-AS-9 | Does the AMM support the fee-on-transfer tokens? | W3-56 | covered |
| SOL-Defi-AS-10 | Does the AMM support the rebasing tokens? | W3-57 | covered |
| SOL-Defi-AS-11 | Does the protocol calculate `minAmountOut` before a token swap? | W3-35 | covered |
| SOL-Defi-AS-12 | Does the integrating contract verify the caller address in its callback functions? | EVM-51, W3-45 | covered |
| SOL-Defi-AS-13 | Is the slippage calculated on-chain? | W3-35 | covered |
| SOL-Defi-AS-14 | Is the slippage parameter enforced at the last step before transferring funds to users? | W3-33 | partial — minOut must check final user-received amount |
| SOL-Defi-FlashLoan-1 | Is withdraw disabled in the same block to prevent flashloan attacks? | W3-37, proto-staking #3 | covered |
| SOL-Defi-FlashLoan-2 | Can ERC4626 be manipulated through flashloans? | EVM-46, W3-11 | covered |
| SOL-Defi-General-1 | Can the protocol handle ERC20 tokens with decimals other than 18? | W3-20 | covered |
| SOL-Defi-General-2 | Are there unexpected rewards accruing for user deposited assets? | - | gap |
| SOL-Defi-General-3 | Could direct transfers of funds introduce vulnerabilities? | W3-23 | covered |
| SOL-Defi-General-4 | Could the initial deposit introduce any issues? | W3-22 | covered |
| SOL-Defi-General-5 | Are the protocol token pegged to any other asset? | W3-15 | covered |
| SOL-Defi-General-6 | Does the protocol revert on maximum approval to prevent over-allowance? | W3-59 | partial — tokens reverting on max/uint96 approvals |
| SOL-Defi-General-7 | What would happen if only 1 wei remains in the pool? | W3-22 | covered |
| SOL-Defi-General-8 | Is it possible to withdraw in the same transaction of deposit? | W3-37 | covered |
| SOL-Defi-General-9 | Does the protocol aim to support ALL kinds of ERC20 tokens? | W3-56..59 | covered |
| SOL-Defi-Lending-1 | Will the liquidation process function effectively during rapid market downturns? | proto-lending (invariants, #6) | covered |
| SOL-Defi-Lending-2 | Can a position be liquidated if the loan remains unpaid or if the collateral falls below… | proto-lending (invariants) | covered |
| SOL-Defi-Lending-3 | Is it possible for a user to gain undue profit from self-liquidation? | proto-lending #4 (Euler) | covered |
| SOL-Defi-Lending-4 | If token transfers or collateral additions are temporarily paused, can a user still be li… | W3-49 | covered |
| SOL-Defi-Lending-5 | If liquidations are temporarily suspended, what are the implications when they are resume… | W3-49 | partial — post-unpause liquidation grace period |
| SOL-Defi-Lending-6 | Is it possible for users to manipulate the system by front-running and slightly increasin… | W3-40 | partial — liquidation front-run by small top-up/partial repay |
| SOL-Defi-Lending-7 | Are all positions, regardless of size, incentivized adequately for liquidation? | proto-lending #6, W3-40 | covered |
| SOL-Defi-Lending-8 | Is interest considered during Loan-to-Value (LTV) calculation? | proto-lending (accrue before read) | covered |
| SOL-Defi-Lending-9 | Can liquidation and repaying be enabled or disabled simultaneously? | W3-49 | covered |
| SOL-Defi-Lending-10 | Is it possible to lend and borrow the same token within a single transaction? | proto-lending #2 | partial — same-token supply/borrow loop in one tx |
| SOL-Defi-Lending-11 | Is there a scenario where a liquidator might receive a lesser amount than anticipated? | proto-lending | partial — liquidator receives less than expected (capped seize) |
| SOL-Defi-Lending-12 | Is it possible for a user to be in a condition where they cannot repay their loan? | W3-49, W3-41 | covered |
| SOL-Defi-LSD-1 | Can a malicious validator front-run setting withdrawal credentials? | - | gap |
| SOL-Defi-LSD-2 | Can the exchange rate repricing update be sandwich attacked to drain ETH from the protoco… | proto-staking #4 | covered |
| SOL-Defi-LSD-3 | Can re-entrancy when ETH is sent during rewards/withdrawals or when NFTs are minted via `… | EVM-01, EVM-04 | covered |
| SOL-Defi-LSD-4 | Can an arbitrary exchange rate be set when processing queued withdrawals? | proto-staking | partial — rate snapshot at request vs at claim |
| SOL-Defi-LSD-5 | Can paused states be bypassed to perform restricted actions even when they should be paus… | W3-49, W3-02 | partial — pause bypass via alternate entry points |
| SOL-Defi-LSD-6 | Can inter-related storage be corrupted, especially storage related to operators and valid… | W3-24 | covered |
| SOL-Defi-LSD-7 | Does the protocol iterate over the entire set of operators or validators? | W3-38 | covered |
| SOL-Defi-LSD-8 | If using a Proof Of Reserves Oracle, does the protocol check for stale data? | W3-12 | covered |
| SOL-Defi-LSD-9 | Does unnecessary precision loss occur in deposit, withdrawal or reward calculations? | W3-17 | covered |
| SOL-Defi-Oracle-1 | Is the Oracle using deprecated Chainlink functions? | EVM-40 | covered |
| SOL-Defi-Oracle-2 | Is the returned price validated to be non-zero? | EVM-40, W3-12 | covered |
| SOL-Defi-Oracle-3 | Is the price update time validated? | EVM-40, W3-12 | covered |
| SOL-Defi-Oracle-4 | Is there a validation to check if the rollup sequencer is running? | EVM-42 | covered |
| SOL-Defi-Oracle-5 | Is the Oracle's TWAP period appropriately set? | W3-13 | covered |
| SOL-Defi-Oracle-6 | Is the desired price feed pair supported across all deployed chains? | EVM-49 | partial — per-chain feed availability |
| SOL-Defi-Oracle-7 | Is the heartbeat of the price feed suitable for the use case? | EVM-40 | covered |
| SOL-Defi-Oracle-8 | Are there any inconsistencies with decimal precision when using different price feeds? | W3-14 | covered |
| SOL-Defi-Oracle-9 | Is the price feed address hard-coded? | EVM-43 | partial — hard-coded, non-updatable feed address |
| SOL-Defi-Oracle-10 | What happens if oracle price updates are front-run? | - | gap |
| SOL-Defi-Oracle-11 | How does the system handle potential oracle reverts? | EVM-43 | covered |
| SOL-Defi-Oracle-12 | Are the price feeds appropriate for the underlying assets? | W3-15 | covered |
| SOL-Defi-Oracle-13 | Is the contract vulnerable to oracle manipulation, especially using spot prices from AMMs? | W3-11, EVM-44 | covered |
| SOL-Defi-Oracle-14 | How does the system address potential inaccuracies during flash crashes? | EVM-41 | covered |
| SOL-Defi-Staking-1 | Can a user amplify another user's time lock duration by stacking tokens on their behalf? | W3-40 | covered |
| SOL-Defi-Staking-2 | Can the distribution of rewards be unduly delayed or prematurely claimed? | W3-24, proto-staking #3 | covered |
| SOL-Defi-Staking-3 | Are rewards up-to-date in all use-cases? | W3-24 | covered |
| SOL-EC-1 | What are the implications if the call reenters a different function? | EVM-02 | covered |
| SOL-EC-2 | Is there a multi-call? | EVM-14, EVM-31 | covered |
| SOL-EC-3 | What are the risks associated with using delegatecall in smart contracts? | EVM-06 | covered |
| SOL-EC-4 | Is the external contract call necessary? | - | not-applicable — design question, not a defect class |
| SOL-EC-5 | Has the called address been whitelisted? | W3-43 | covered |
| SOL-EC-6 | Is there suspicion when a fixed gas amount is specified? | EVM-05 | covered |
| SOL-EC-7 | What happens if the call consumes all provided gas? | EVM-34 | covered |
| SOL-EC-8 | Is the contract passing large data to an unknown address? | EVM-34 | partial — large calldata to untrusted callee griefing |
| SOL-EC-9 | What happens if the call returns vast data? | EVM-34 | covered |
| SOL-EC-10 | Are there any delegate calls to non-library contracts? | EVM-06 | covered |
| SOL-EC-11 | Is there a strict policy against delegate calls to untrusted contracts? | EVM-06 | covered |
| SOL-EC-12 | Is the address's existence verified? | EVM-17 | covered |
| SOL-EC-13 | Is the check-effect-interaction pattern being utilized? | EVM-01 | covered |
| SOL-EC-14 | How is the msg.sender handled? | EVM-14 | covered |
| SOL-HMT-1 | Is the Merkle tree vulnerable to front-running attacks? | proto-airdrop #3, W3-36 | partial — root-publication window / root rotation front-run |
| SOL-HMT-2 | Does the claim method validate `msg.sender`? | proto-airdrop #3 | covered |
| SOL-HMT-3 | What is the result when passing a zero hash to the Merkle tree functions? | proto-bridge #2 | covered |
| SOL-HMT-4 | What occurs if the same proof is duplicated within the Merkle tree? | W3-25 | covered |
| SOL-HMT-5 | Are the leaves of the Merkle tree hashed with the claimable address included? | proto-airdrop (invariants) | covered |
| SOL-Heuristics-1 | Is there any logic implemented multiple times? | Audit perspective 5 | covered |
| SOL-Heuristics-2 | Does the contract use any nested structures? | EVM-36 | covered |
| SOL-Heuristics-3 | Is there any unexpected behavior when `src==dst` (or `caller==receiver`)? | W3-26 | covered |
| SOL-Heuristics-4 | Is the NonReentrant modifier placed before every other modifier? | - | gap |
| SOL-Heuristics-5 | Does the `try/catch` block account for potential gas shortages? | EVM-35 | covered |
| SOL-Heuristics-6 | Did you check the relevant EIP recommendations and security concerns? | EVM-47, EVM-25 | partial — no general EIP/ERC compliance checklist |
| SOL-Heuristics-7 | Are there any off-by-one errors? | - | gap |
| SOL-Heuristics-8 | Are logical operators used correctly? | W3-66 | partial — wrong &&/|| / negation logic |
| SOL-Heuristics-9 | What happens if the protocol's contracts are inputted as if they are normal actors? | W3-43 | partial — protocol's own contracts passed as user address |
| SOL-Heuristics-10 | Are there rounding errors that can be amplified? | proto-dex-amm #6 #8 | covered |
| SOL-Heuristics-11 | Is there any uninitialized state? | EVM-12, W3-64 | covered |
| SOL-Heuristics-12 | Can functions be invoked multiple times with identical parameters? | W3-25 | covered |
| SOL-Heuristics-13 | Is the global state updated correctly? | W3-24 | covered |
| SOL-Heuristics-14 | Is ETH/WETH handling implemented correctly? | W3-60 | covered |
| SOL-Heuristics-15 | Does the protocol put any sensitive data on the blockchain? | EVM-37 | covered |
| SOL-Heuristics-16 | Are there any code asymmetries? | Audit perspective 5 | covered |
| SOL-Heuristics-17 | Does calling a function multiple times with smaller amounts yield the same contract state… | Audit perspective 2 | partial — split-vs-aggregate equivalence test |
| SOL-Integrations-AC-1 | Does the protocol use cETH token? | - | gap |
| SOL-Integrations-AC-2 | What happens if the utilization rate is too high, and collateral cannot be retrieved? | W3-41 | covered |
| SOL-Integrations-AC-3 | What happens if the protocol is paused? | W3-41 | covered |
| SOL-Integrations-AC-4 | What happens if the pool becomes deprecated? | W3-41 | covered |
| SOL-Integrations-AC-5 | What happens if assets you lend/borrow are within the same eMode category? | - | gap |
| SOL-Integrations-AC-6 | Do flash loans on Aave inflate the pool index? | - | gap |
| SOL-Integrations-AC-7 | Does the protocol properly implement AAVE/COMP reward claims? | - | gap |
| SOL-Integrations-AC-8 | On AAVE, what happens if a user reaches the maximum debt on an isolated asset? | W3-41 | partial — Aave isolation-mode debt ceiling |
| SOL-Integrations-AC-9 | Does borrowing an AAVE siloed asset restrict borrowing other assets? | - | gap |
| SOL-Integrations-Balancer-1 | Does the protocol use the Balancer's flashloan? | - | gap |
| SOL-Integrations-Balancer-2 | Does the protocol use Balancer's Oracle? (getTimeWeightedAverage) | W3-13 | partial — deprecated Balancer pool oracle |
| SOL-Integrations-Balancer-3 | Does the protocol use Balancer's Boosted Pool? | - | gap |
| SOL-Integrations-Balancer-4 | Does the protocol use Balancer vault pool liquidity status for any pricing? | EVM-03 | covered |
| SOL-Integrations-Chainlink-CCIP-1 | Does the receiver contract's `_ccipReceive` function properly validate the `sourceChainSe… | W3-52 | covered |
| SOL-Integrations-Chainlink-CCIP-2 | Does the sender contract validate the `destinationChainSelector` against an allowlist bef… | W3-52 | partial — destination-chain allowlist on send side |
| SOL-Integrations-Chainlink-CCIP-3 | Does the receiver contract properly decode data (`any2EvmMessage.data`) ? | W3-54 | partial — message decode robustness |
| SOL-Integrations-Chainlink-CCIP-4 | Does the application logic account for the potential latency introduced by waiting for so… | W3-55 | covered |
| SOL-Integrations-Chainlink-CCIP-5 | Are the correct types of token pools (e.g., `BurnMintTokenPool`, `LockReleaseTokenPool`)… | proto-bridge (1:1 backing) | partial — lock/release vs burn/mint pool type mismatch |
| SOL-Integrations-Chainlink-CCIP-6 | Is proper router address verification implemented in the ccipReceive method? | W3-52 | covered |
| SOL-Integrations-Chainlink-CCIP-7 | Are extraArgs parameters hardcoded instead of mutable in cross-chain message configuratio… | - | gap |
| SOL-Integrations-Chainlink-CCIP-8 | Is there a proper failure handling mechanism for CCIP messages to prevent blocking after… | - | gap |
| SOL-Integrations-Chainlink-VRF-1 | Are all parameters properly verified when Chainlink VRF is called? | EVM-26 | partial — VRF request parameter validation |
| SOL-Integrations-Chainlink-VRF-2 | Is it guaranteed that the operator holds sufficient LINK in the subscription? | EVM-26 | partial — VRF subscription funding / stuck requests |
| SOL-Integrations-Chainlink-VRF-3 | Is a sufficiently high request confirmation number chosen considering chain re-orgs? | EVM-26 | partial — VRF confirmations vs reorg depth |
| SOL-Integrations-Chainlink-VRF-4 | Are measures in place to prevent VRF calls from being frontrun? | EVM-26 | partial — re-request/cancel after seeing VRF result |
| SOL-Integrations-GS-1 | Do your modules execute the Guard's hooks? | - | gap |
| SOL-Integrations-GS-2 | Does the `execTransactionFromModule()` function increment the nonce? | - | gap |
| SOL-Integrations-LayerZero-1 | Does the `_debitFrom` function in ONFT properly validate token ownership and transfer per… | W3-01 | partial — ONFT/OFT debit-from ownership/approval check |
| SOL-Integrations-LayerZero-2 | Which type of mechanism are utilized? Blocking or non-blocking? | - | gap |
| SOL-Integrations-LayerZero-3 | Is gas estimated accurately for cross-chain messages? | - | gap |
| SOL-Integrations-LayerZero-4 | Is the `_lzSend` function correctly utilized when inheriting LzApp? | - | gap |
| SOL-Integrations-LayerZero-5 | Is the `ILayerZeroUserApplicationConfig` interface correctly implemented? | - | gap |
| SOL-Integrations-LayerZero-6 | Are default contracts used? | - | gap |
| SOL-Integrations-LayerZero-7 | Is the correct number of confirmations chosen for the chain? | W3-55 | covered |
| SOL-Integrations-LSD-cbETH-1 | How is the control over the `cbETH`/`ETH` rate determined? Are there specific addresses w… | W3-44, W3-15 | covered |
| SOL-Integrations-LSD-cbETH-2 | How does the system handle potential decreases in the `cbETH`/`ETH` rate? | W3-15, proto-staking | covered |
| SOL-Integrations-LSD-rETH-1 | Does the application account for potential penalties or slashes? | proto-staking (slashing) | covered |
| SOL-Integrations-LSD-rETH-2 | How does the system manage rewards accrued from staking? | proto-staking | covered |
| SOL-Integrations-LSD-rETH-3 | Does the application handle potential reverts in the `burn()` function when there's insuf… | W3-41 | covered |
| SOL-Integrations-LSD-rETH-4 | What measures are in place to counteract potential consensus attacks on RPL nodes? | - | not-applicable — external protocol consensus risk |
| SOL-Integrations-LSD-rETH-5 | How does the system handle the conversion between `ETH` and `rETH`? | W3-14, W3-15 | covered |
| SOL-Integrations-LSD-sfrxETH-1 | How does the system handle potential detachment of `sfrxETH` from `frxETH` during reward… | W3-15 | partial — sfrxETH/frxETH reward detachment |
| SOL-Integrations-LSD-sfrxETH-2 | Is the stability of the `sfrxETH`/`ETH` rate guaranteed or can it decrease in the future? | W3-15 | covered |
| SOL-Integrations-LSD-stETH-1 | Is the application aware that `stETH` is a rebasing token? | W3-57 | covered |
| SOL-Integrations-LSD-stETH-2 | Are you aware of the overhead when withdrawing `stETH`/`wstETH`? | W3-57 | partial — stETH 1-2 wei shortfall, withdrawal-queue delay |
| SOL-Integrations-LSD-stETH-3 | Does the application handle conversions between `stETH` and `wstETH` correctly? | W3-15, W3-57 | covered |
| SOL-Integrations-Uniswap-1 | Is the slippage calculated on-chain? | W3-35 | covered |
| SOL-Integrations-Uniswap-2 | Are there refunds after swaps? | W3-62 | covered |
| SOL-Integrations-Uniswap-3 | Is the order of `token0` and `token1` consistent across chains? | - | gap |
| SOL-Integrations-Uniswap-4 | Are the pools that are being interacted with whitelisted? | W3-43, W3-68 | covered |
| SOL-Integrations-Uniswap-5 | Is there a reliance on pool reserves? | W3-11 | covered |
| SOL-Integrations-Uniswap-6 | Is `pool.swap()` directly used? | EVM-51 | partial — direct pool.swap: sqrtPriceLimit and callback payment |
| SOL-Integrations-Uniswap-7 | Is `unchecked` used properly with Uniswap's math libraries? | EVM-29, EVM-30 | covered |
| SOL-Integrations-Uniswap-8 | Is the slippage parameter enforced at the last step before transferring funds to users? | W3-33 | partial — minOut must check final user-received amount |
| SOL-Integrations-Uniswap-9 | Is `pool.slot0` being used to calculate sensitive information like current price and exch… | EVM-44 | covered |
| SOL-Integrations-Uniswap-10 | Is a hard-coded fee tier parameter being used? | W3-68 | partial — hard-coded V3 fee tier |
| SOL-LL-1 | Is there validation on the size of the input data? | - | gap |
| SOL-LL-2 | What happens if there is no matching function signature? | EVM-20 | partial — fallback accepting unknown selectors beyond permit |
| SOL-LL-3 | Is it checked if the target address of a call has the code? | EVM-17 | covered |
| SOL-LL-4 | Is there a check on the return data size when calling precompiled code? | EVM-21 | partial — precompile success with empty return data |
| SOL-LL-5 | Is there a non-zero check for the denominator? | W3-21 | partial — zero-denominator check not explicit |
| SOL-McCc-1 | Are there assumption of consistency in the `block.number` or `block.timestamp` across cha… | EVM-27 | covered |
| SOL-McCc-2 | Has the protocol been checked for the target chain differences? | EVM-49 | covered |
| SOL-McCc-3 | Are the EVM opcodes and operations used by the protocol compatible across all targeted ch… | EVM-49 | covered |
| SOL-McCc-4 | Does the expected behavior of `tx.origin` and `msg.sender` remain consistent across all d… | EVM-13, EVM-49 | partial — L1-to-L2 sender aliasing |
| SOL-McCc-5 | Is there any possibility of exploiting low gas fees to execute many transactions? | W3-38, W3-40 | partial — cheap-gas chains amplify spam/griefing |
| SOL-McCc-6 | Is there consistency in ERC20 decimals across chains? | W3-20 | covered |
| SOL-McCc-7 | Have contract upgradability implications been evaluated on different chains? | EVM-49 | partial — per-chain proxy admin/upgrade consistency |
| SOL-McCc-8 | Have cross-chain messaging implementations been thoroughly reviewed for permissions and f… | W3-52..55 | covered |
| SOL-McCc-9 | Is there a whitelist of compatible chains? | W3-52 | covered |
| SOL-McCc-10 | Have contracts been checked for compatibility when deployed to the zkSync Era? | EVM-49, EVM-05 | covered |
| SOL-McCc-11 | Is block production consistency ensured? | EVM-27 | covered |
| SOL-McCc-12 | Is `PUSH0` opcode supported for Solidity version `>=0.8.20`? | EVM-49 | covered |
| SOL-McCc-13 | Are there any attributes attached to the bridged assets? | - | gap |
| SOL-Signature-1 | Are signatures guarded against replay attacks? | W3-28 | covered |
| SOL-Signature-2 | Are signatures protected against malleability issues? | EVM-22 | covered |
| SOL-Signature-3 | Does the returned public key from the signature verification match the expected public ke… | EVM-21 | covered |
| SOL-Signature-4 | Is the signature originating from the appropriate entity? | W3-30, EVM-21 | covered |
| SOL-Signature-5 | If the signature has a deadline, is it still valid? | W3-31 | covered |
| SOL-Timelock-1 | Are timelocks implemented for important changes? | W3-09, W3-47 | covered |
| SOL-Token-FE-1 | Are safe transfer functions used throughout the contract? | EVM-18 | covered |
| SOL-Token-FE-2 | Is there potential for a race condition for approvals? | EVM-19 | covered |
| SOL-Token-FE-3 | Could a difference in decimals between ERC20 tokens cause issues? | W3-20 | covered |
| SOL-Token-FE-4 | Does the token implement any form of address whitelisting, blacklisting, or checks? | W3-59 | covered |
| SOL-Token-FE-5 | Could the use of multiple addresses for a single token lead to complications? | - | gap |
| SOL-Token-FE-6 | Does the token charge fee on transfer? | W3-56 | covered |
| SOL-Token-FE-7 | Can the token be ERC777? | EVM-04 | covered |
| SOL-Token-FE-8 | Does the protocol use Solmate's `ERC20.safeTransferLib`? | EVM-17 | covered |
| SOL-Token-FE-9 | Is there a flash-mint functionality? | - | gap |
| SOL-Token-FE-10 | What happens on zero amount transfer? | W3-59 | covered |
| SOL-Token-FE-11 | Is the token an ERC2612 implementation? | EVM-20 | covered |
| SOL-Token-FE-12 | Can the token be sent to any address? | W3-59 | covered |
| SOL-Token-FE-13 | Is there a direct approval to a non-zero value? | EVM-19 | covered |
| SOL-Token-FE-14 | Is there a max approval used? | W3-06 | partial — max-approval exposure and uint96 approve reverts |
| SOL-Token-FE-15 | Can the token be paused? | W3-59 | covered |
| SOL-Token-FE-16 | Is the decrease allowance feature of transferFrom() handled correctly when the sender is… | W3-26 | partial — custom transferFrom allowance when spender==from |
| SOL-Token-NfE1-1 | How are the minting and transfer implemented? | proto-nft | covered |
| SOL-Token-NfE1-2 | Is the contract safe from reentrancy attack? | EVM-04 | covered |
| SOL-Token-NfE1-3 | Is the OpenZeppelin implementation of ERC721 and ERC1155 safeguarded against reentrancy a… | EVM-04 | covered |
| SOL-Token-NfE1-4 | Is it possible to steal NFT abusing his approval? | proto-nft #7 | partial — stale approvals after escrow/transfer abused |
| SOL-Token-NfE1-5 | Does the ERC721/1155 contract correctly implement supportsInterface? | - | gap |
| SOL-Token-NfE1-6 | Can the contract support both ERC721 and ERC1155 standards? | proto-nft | partial — dual 721/1155 handling paths |
| SOL-Token-NfE1-7 | What happens to the airdrops that are engaged to specific NFT? | - | gap |
| SOL-Token-NfE1-8 | How is the approval/transfer handled for CryptoPunks collection? | - | gap |

Totals: covered 260, partial 74, gap 33, n-a 3 (of 370).

### A2. OWASP SCSVS

Source: github.com/OWASP/owasp-scsvs `0.1/en` (S1–S11, 220 requirement ids). **License: CC-BY-SA-4.0.** The same 220 ids are regrouped in github.com/OWASP/owasp-scs `docs/SCSVS/controls` (CC-BY-SA-4.0) as control groups SCSVS-ARCH-1 … SCSVS-ORACLE-2; the group is shown in brackets. ComposableSecurity/SCSVS (v1.x/2.0, no license file) is the older, separate lineage and was not mapped.

| source id | short title | covered by (EVM-/W3- ids) | status |
|---|---|---|---|
| S1.1.A1 [SCSVS-ARCH-1] | Verify that the contract is divided into modular components or contracts. | - | not-applicable — architecture/design process guidance |
| S1.1.A2 [SCSVS-ARCH-1] | Ensure that upgrade mechanisms are designed to allow secure and controlled updates. | W3-09, EVM-09 | covered |
| S1.1.A3 [SCSVS-ARCH-1] | Check that module boundaries are clearly defined and that dependencies are managed. | - | not-applicable — architecture/design process guidance |
| S1.1.A4 [SCSVS-ARCH-1] | Ensure that changes to storage variable order or types between contract versions are mana… | EVM-08, W3-10 | covered |
| S1.1.A5 [SCSVS-ARCH-1] | Verify that critical privilege transfers are conducted in a two-step process to ensure se… | W3-04 | covered |
| S1.1.A6 [SCSVS-ARCH-1] | Verify that the data location of parameters and return variables is correctly handled whe… | EVM-50 | covered |
| S1.1.B1 [SCSVS-ARCH-1] | Verify that different functionalities are separated into distinct contracts or modules. | - | not-applicable — architecture/design process guidance |
| S1.1.B2 [SCSVS-ARCH-1] | Ensure that each module has a single responsibility and minimal dependencies on other mod… | - | not-applicable — architecture/design process guidance |
| S1.1.B3 [SCSVS-ARCH-1] | Check for any cross-module dependencies that could lead to security risks. | - | not-applicable — architecture/design process guidance |
| S1.1.B4 [SCSVS-ARCH-1] | Ensure that the protocol maintains consistent and reliable operation during the transfer… | W3-04 | partial — protocol behaviour while role transfer pending |
| S1.1.B5 [SCSVS-ARCH-1] | Verify that proxy contracts use the `onlyInitializing` modifier instead of `initializer`… | EVM-12 | covered |
| S1.1.B6 [SCSVS-ARCH-1] | Verify that storage layouts between contract versions are consistent to prevent data corr… | EVM-08 | covered |
| S1.1.B7 [SCSVS-ARCH-1] | Ensure that immutable variables are consistent across implementations during proxy upgrad… | EVM-11 | covered |
| S1.1.B8 [SCSVS-ARCH-1] | Verify that implementations of the same logic across different parts of the contract are… | Audit perspective 5 | covered |
| S1.1.B9 [SCSVS-ARCH-1] | Ensure that ETH and WETH are handled separately with appropriate checks to avoid errors d… | W3-60 | covered |
| S1.1.B10 [SCSVS-ARCH-1] | Verify that contracts with constructors are not used in a proxy setup, and initializer lo… | EVM-11 | covered |
| S1.2.A1 [SCSVS-ARCH-2] | Verify that an upgrade mechanism (e.g., proxy pattern) is implemented for the contract. | - | not-applicable — design choice (upgradeability optional) |
| S1.2.A2 [SCSVS-ARCH-2] | Ensure that the upgrade process includes safeguards against unauthorized upgrades. | EVM-09, W3-09 | covered |
| S1.2.A3 [SCSVS-ARCH-2] | Check that the upgrade mechanism is documented and reviewed for security. | - | not-applicable — process/documentation |
| S1.2.A4 [SCSVS-ARCH-2] | Verify that immutable variables are consistent across implementations during proxy upgrad… | EVM-11 | covered |
| S1.2.A5 [SCSVS-ARCH-2] | Verify that `selfdestruct` and `delegatecall` in implementation contracts do not introduc… | EVM-07, EVM-48 | covered |
| S1.2.A6 [SCSVS-ARCH-2] | Verify that UUPSUpgradeable contracts are protected against vulnerabilities that may affe… | EVM-07 | covered |
| S1.2.B1 [SCSVS-ARCH-2] | Verify that deprecated contract versions are correctly marked and handled. | proto-vault-yield #5, proto-nft (OpenSea) | partial — deprecated versions not disabled after migration |
| S1.2.B2 [SCSVS-ARCH-2] | Ensure that access to deprecated versions is restricted or disabled. | proto-vault-yield #5 | partial — deprecated versions not disabled after migration |
| S1.2.B3 [SCSVS-ARCH-2] | Check that migration paths from deprecated versions to new versions are secure. | W3-43, W3-10 | partial — migration-path validation (spoofed old contract) |
| S1.2.C1 [SCSVS-ARCH-2] | Verify whether a transparent or opaque proxy pattern is used and its suitability for the… | - | not-applicable — architecture/design process guidance |
| S1.2.C2 [SCSVS-ARCH-2] | Ensure that the proxy pattern is correctly implemented and does not introduce vulnerabili… | EVM-08, EVM-11 | covered |
| S1.2.C3 [SCSVS-ARCH-2] | Check that the proxy pattern’s choice is documented and justified. | - | not-applicable — process/documentation |
| S1.2.C4 [SCSVS-ARCH-2] | Ensure that uninitialized contracts cannot be taken over by attackers and that initializa… | EVM-07, W3-07 | covered |
| S1.2.C5 [SCSVS-ARCH-2] | Verify that `TransparentUpgradeableProxy` and similar proxy patterns handle selector clas… | EVM-11 | covered |
| S1.3.A1 [SCSVS-ARCH-3] | Verify that potential threats are identified and documented. | - | not-applicable — process/documentation |
| S1.3.A2 [SCSVS-ARCH-3] | Ensure that the threat identification process includes input from security experts. | - | not-applicable — process/documentation |
| S1.3.A3 [SCSVS-ARCH-3] | Check that threats are categorized based on their impact and likelihood. | - | not-applicable — process/documentation |
| S1.3.A4 [SCSVS-ARCH-3] | Implement protections against front-running in governor proposal creation to prevent atta… | proto-governance | gap — governor proposal-creation front-running |
| S1.3.B1 [SCSVS-ARCH-3] | Verify that risk assessments are performed for identified threats. | - | not-applicable — process/documentation |
| S1.3.B2 [SCSVS-ARCH-3] | Ensure that risks are prioritized based on their potential impact and likelihood. | - | not-applicable — process/documentation |
| S1.3.B3 [SCSVS-ARCH-3] | Check that risk assessment results are documented and reviewed. | - | not-applicable — process/documentation |
| S1.3.C1 [SCSVS-ARCH-3] | Verify that mitigations are implemented for high-priority risks. | - | not-applicable — process/documentation |
| S1.3.C2 [SCSVS-ARCH-3] | Ensure that mitigation strategies are documented and tested. | - | not-applicable — process/documentation |
| S1.3.C3 [SCSVS-ARCH-3] | Check that the effectiveness of implemented mitigations is reviewed and validated. | - | not-applicable — process/documentation |
| S2.1.A1 [SCSVS-CODE-1] | Ensure that developers do not use outdated compiler versions and adhere to the latest com… | EVM-50 | covered |
| S2.1.A2 [SCSVS-CODE-1] | Verify that deprecated functions are not used in the code. | EVM-40, EVM-19, EVM-50 | partial — general deprecated builtins list |
| S2.1.B1 [SCSVS-CODE-1] | Verify that all smart contract code changes are reviewed by at least two independent deve… | - | not-applicable — process/documentation |
| S2.1.B2 [SCSVS-CODE-1] | Ensure that code reviews of smart contracts involve automated static analysis tools speci… | - | not-applicable — process (slither in EVM self-check) |
| S2.1.B3 [SCSVS-CODE-1] | Check that the code review process for smart contracts includes a thorough analysis for v… | - | not-applicable — process/documentation |
| S2.1.B4 [SCSVS-CODE-1] | Verify that code reviews include adherence to smart contract development standards, such… | - | not-applicable — process/documentation |
| S2.1.B5 [SCSVS-CODE-1] | Ensure that code reviews incorporate a checklist of common smart contract vulnerabilities… | - | not-applicable — process/documentation |
| S2.2.A1 [SCSVS-CODE-2] | Ensure that all smart contract functions and critical code blocks are documented with cle… | - | not-applicable — code style/tooling process |
| S2.2.A2 [SCSVS-CODE-2] | Verify that the structure of the smart contract is logical and organized to facilitate un… | - | not-applicable — code style/tooling process |
| S2.2.A3 [SCSVS-CODE-2] | Check that the smart contract documentation includes a high-level overview of its functio… | - | not-applicable — code style/tooling process |
| S2.2.A4 [SCSVS-CODE-2] | Ensure that smart contract code follows consistent naming conventions for variables, func… | - | not-applicable — code style/tooling process |
| S2.2.B1 [SCSVS-CODE-2] | Ensure that a code linting tool specific to smart contracts is integrated into the develo… | - | not-applicable — code style/tooling process |
| S2.2.B2 [SCSVS-CODE-2] | Verify that all smart contract code passes linting checks without errors or warnings befo… | - | not-applicable — code style/tooling process |
| S2.2.B3 [SCSVS-CODE-2] | Check that code formatting tools are applied to maintain consistent indentation, spacing,… | - | not-applicable — code style/tooling process |
| S2.2.B4 [SCSVS-CODE-2] | Ensure that the linting and formatting configurations are reviewed and updated regularly… | - | not-applicable — code style/tooling process |
| S2.2.B5 [SCSVS-CODE-2] | Verify that the linting and formatting tools are compatible with the development environm… | - | not-applicable — code style/tooling process |
| S2.3.A1 [SCSVS-CODE-3] | Verify that all critical functions in the smart contract have comprehensive unit tests th… | - | not-applicable — testing process (see EVM self-check) |
| S2.3.A2 [SCSVS-CODE-3] | Ensure that integration tests are implemented to validate the interactions between the sm… | - | not-applicable — testing process (see EVM self-check) |
| S2.3.A3 [SCSVS-CODE-3] | Check that automated tests are set up to run on each code commit to detect regressions an… | - | not-applicable — testing process (see EVM self-check) |
| S2.3.A4 [SCSVS-CODE-3] | Verify that test coverage tools are used to monitor and achieve a high percentage of cove… | - | not-applicable — testing process (see EVM self-check) |
| S2.3.A5 [SCSVS-CODE-3] | Ensure that the testing framework supports mocking and simulating external dependencies t… | - | not-applicable — testing process (see EVM self-check) |
| S2.3.B1 [SCSVS-CODE-3] | Verify that the test suite for the smart contract includes security-specific tests design… | - | not-applicable — testing process (see EVM self-check) |
| S2.3.B2 [SCSVS-CODE-3] | Ensure that the security tests validate proper implementation of access controls and perm… | - | not-applicable — testing process (see EVM self-check) |
| S2.3.B3 [SCSVS-CODE-3] | Check that fuzz testing is conducted to uncover unexpected behaviors and potential securi… | - | not-applicable — testing process (see EVM self-check) |
| S2.3.B4 [SCSVS-CODE-3] | Verify that the smart contract's response to invalid inputs and edge cases is thoroughly… | - | not-applicable — testing process (see EVM self-check) |
| S3.1.A1 [SCSVS-GOV-1] | Ensure that the withdrawal process implements a pull-based approach rather than a push-ba… | W3-39 | covered |
| S3.1.A2 [SCSVS-GOV-1] | The rate of cbETH to ETH can decrease, impacting users who hold or interact with cbETH. E… | W3-15, proto-staking | covered |
| S3.1.A3 [SCSVS-GOV-1] | Validators on the Ethereum 2.0 Beacon Chain can be penalized or slashed for misbehavior,… | proto-staking | covered |
| S3.1.A4 [SCSVS-GOV-1] | The conversion rate between ETH and rETH might change over time based on the rewards accr… | W3-15, proto-staking | covered |
| S3.2.A1 [SCSVS-GOV-2] | Ensure that Merkle trees do not contain duplicate proofs, as this can lead to vulnerabili… | W3-25 | covered |
| S3.2.A2 [SCSVS-GOV-2] | Verify that DeFi protocols account for tokens with negative rebase mechanisms, ensuring t… | W3-57 | covered |
| S3.2.A3 [SCSVS-GOV-2] | Verify that reward claims are correctly implemented to ensure users receive their correct… | W3-24 | covered |
| S3.2.A4 [SCSVS-GOV-2] | Verify that tokens do not have vulnerabilities such as incorrect fee application or unexp… | W3-56, W3-59 | covered |
| S3.2.A5 [SCSVS-GOV-2] | Verify that all claimable addresses are included in the hashing process for Merkle tree l… | proto-airdrop (invariants) | covered |
| S3.3.A1 [SCSVS-GOV-3] | Check for edge cases in loop control structures to prevent unexpected behaviors due to br… | - | gap — loop break/continue skipping updates |
| S3.3.A2 [SCSVS-GOV-3] | Ensure that scenarios where sender and recipient are the same are considered to prevent u… | W3-26 | covered |
| S3.3.A3 [SCSVS-GOV-3] | Ensure that the `NonReentrant` modifier is applied before other modifiers in functions to… | - | gap — nonReentrant modifier ordering |
| S3.3.A4 [SCSVS-GOV-3] | Verify that the check-effect-interaction pattern is implemented to prevent reentrancy att… | EVM-01 | covered |
| S3.3.A5 [SCSVS-GOV-3] | Ensure that function calls with arbitrary user input and low-level calls are handled secu… | W3-06, EVM-16 | covered |
| S3.3.B1 [SCSVS-GOV-3] | Ensure that functions intended to be unique per parameter set are not callable multiple t… | W3-25 | covered |
| S3.3.B2 [SCSVS-GOV-3] | Verify that state changes in functions, such as withdraw and deposit, are symmetrically h… | Audit perspective 5 | covered |
| S4.1.A1 [SCSVS-AUTH-1] | Ensure that the visibility modifier for all functions is appropriate, preventing unnecess… | W3-01 | covered |
| S4.1.B1 [SCSVS-AUTH-1] | Validate that unexpected addresses do not result in unintended behaviors, particularly wh… | W3-43 | partial — protocol's own contracts passed as user address |
| S4.1.B2 [SCSVS-AUTH-1] | Verify that functions like ecrecover handle all potential null addresses properly to avoi… | EVM-21 | covered |
| S4.1.C1 [SCSVS-AUTH-1] | Use msg.sender instead of tx.origin for authorization to avoid potential abuse from malic… | EVM-13, EVM-38 | covered |
| S4.1.C2 [SCSVS-AUTH-1] | Certain addresses might be blocked or restricted from receiving tokens (e.g., LUSD). Ensu… | W3-59 | covered |
| S4.1.C3 [SCSVS-AUTH-1] | Ensure that Guard’s hooks (e.g., checkTransaction(), checkAfterExecution()) are executed… | - | gap — Safe module/guard hooks |
| S4.1.C4 [SCSVS-AUTH-1] | Ensure that access controls are implemented correctly to determine who can use certain fu… | W3-01 | covered |
| S4.2.A1 [SCSVS-AUTH-2] | Verify that the contract uses msg.sender for authorization instead of tx.origin to avoid… | EVM-13 | covered |
| S4.2.A2 [SCSVS-AUTH-2] | Implement and verify appropriate access controls for functions that modify contract state… | W3-01 | covered |
| S4.2.B1 [SCSVS-AUTH-2] | Ensure that msg.sender validation is properly implemented when using Merkle trees to main… | proto-airdrop #3 | covered |
| S4.2.B2 [SCSVS-AUTH-2] | Use whitelisting to restrict interactions to a specific set of addresses, providing addit… | W3-43 | covered |
| S4.2.B3 [SCSVS-AUTH-2] | Ensure that functions modifying the contract state or accessing sensitive operations have… | W3-01 | covered |
| S4.3.A1 [SCSVS-AUTH-3] | Verify that the smart contract for handling DIDs adheres to the latest standards and best… | - | not-applicable — DID registries out of pack scope |
| S4.3.A2 [SCSVS-AUTH-3] | Ensure that the DID management contract includes mechanisms to prevent unauthorized modif… | - | not-applicable — DID registries out of pack scope |
| S4.3.A3 [SCSVS-AUTH-3] | Check that DID documents managed by the smart contract are securely stored and can be ret… | - | not-applicable — DID registries out of pack scope |
| S4.3.A4 [SCSVS-AUTH-3] | Verify that the smart contract supports reliable DID resolution and includes mechanisms f… | - | not-applicable — DID registries out of pack scope |
| S4.3.A5 [SCSVS-AUTH-3] | Ensure that the smart contract maintains the privacy and confidentiality of DID-related i… | - | not-applicable — DID registries out of pack scope |
| S4.3.B1 [SCSVS-AUTH-3] | Verify that the smart contract manages verifiable credentials in a way that ensures their… | - | not-applicable — verifiable-credential contracts out of scope |
| S4.3.B2 [SCSVS-AUTH-3] | Ensure that the issuance process of verifiable credentials by the smart contract includes… | - | not-applicable — verifiable-credential contracts out of scope |
| S4.3.B3 [SCSVS-AUTH-3] | Check that the smart contract supports cryptographic proofs to verify the validity of cre… | - | not-applicable — verifiable-credential contracts out of scope |
| S4.3.B4 [SCSVS-AUTH-3] | Verify that the smart contract includes a secure process for revoking verifiable credenti… | - | not-applicable — verifiable-credential contracts out of scope |
| S4.3.B5 [SCSVS-AUTH-3] | Ensure that the smart contract’s handling of verifiable credentials complies with relevan… | - | not-applicable — verifiable-credential contracts out of scope |
| S5.1.A1 [SCSVS-COMM-1] | Ensure that calls to inherited functions from LzApp use recommended approaches (e.g., _lz… | - | gap — LayerZero _lzSend vs endpoint.send |
| S5.1.A2 [SCSVS-COMM-1] | Ensure that when interacting with external contracts, the msg.sender remains consistent t… | EVM-14, EVM-06 | covered |
| S5.1.A3 [SCSVS-COMM-1] | Manage untrusted external contract calls to prevent unexpected results such as multiple w… | EVM-01, W3-43 | covered |
| S5.1.A4 [SCSVS-COMM-1] | Missing verification of interacting pools can introduce risks. Ensure that all pools are… | W3-43, W3-68 | covered |
| S5.1.A5 [SCSVS-COMM-1] | Verify that the low-level .delegatecall() is properly managed, acknowledging that it conv… | EVM-16 | covered |
| S5.1.B1 [SCSVS-COMM-1] | Verify that the smart contract minimizes its trusted surface by only interacting with oth… | - | not-applicable — architecture/design process guidance |
| S5.1.B2 [SCSVS-COMM-1] | Ensure that the smart contract includes checks to validate the trustworthiness and authen… | W3-43 | covered |
| S5.1.B3 [SCSVS-COMM-1] | Check that the smart contract's interactions are designed to avoid dependencies on extern… | - | not-applicable — architecture/design process guidance |
| S5.1.B4 [SCSVS-COMM-1] | Verify that the contract handles failures or unexpected behaviors from external interacti… | W3-41 | covered |
| S5.1.B5 [SCSVS-COMM-1] | Ensure that interactions with other contracts are monitored and audited to detect and add… | - | not-applicable — off-chain monitoring |
| S5.2.A1 [SCSVS-COMM-2] | Verify that the smart contract uses oracles that provide secure and tamper-proof data fee… | W3-12, EVM-40 | covered |
| S5.2.A2 [SCSVS-COMM-2] | Ensure that the smart contract validates the data received from oracles to prevent malici… | W3-12, EVM-40 | covered |
| S5.2.A3 [SCSVS-COMM-2] | Check that the smart contract includes fallback mechanisms in case of oracle failure or u… | W3-16, EVM-43 | covered |
| S5.2.A4 [SCSVS-COMM-2] | Verify that the integration with oracles follows best practices for data security, includ… | - | not-applicable — off-chain transport security |
| S5.2.A5 [SCSVS-COMM-2] | Ensure that the smart contract's oracle integration is designed to handle any potential d… | W3-16 | covered |
| S5.2.B1 [SCSVS-COMM-2] | Verify that the smart contract uses decentralized oracles to enhance data reliability and… | W3-16 | covered |
| S5.2.B2 [SCSVS-COMM-2] | Ensure that the smart contract includes mechanisms to validate the consensus or majority… | W3-16 | covered |
| S5.2.B3 [SCSVS-COMM-2] | Check that the smart contract accounts for potential latency or delays in data from decen… | W3-12 | partial — oracle latency / update front-running |
| S5.2.B4 [SCSVS-COMM-2] | Verify that the smart contract includes checks to prevent manipulation or collusion among… | - | not-applicable — oracle-network internal collusion |
| S5.2.B5 [SCSVS-COMM-2] | Ensure that the decentralized oracle integration adheres to standards for security and re… | - | not-applicable — standards conformance |
| S5.3.A1 [SCSVS-COMM-3] | Ensure that parameters for Chainlink VRF (Verifiable Random Function) are thoroughly vali… | EVM-26 | partial — VRF request parameter/callback validation |
| S5.3.A2 [SCSVS-COMM-3] | Implement robust security checks for cross-chain messaging to ensure correct permissions… | W3-52 | covered |
| S5.3.A3 [SCSVS-COMM-3] | Verify that contracts created using the CREATE opcode handle block reorganizations secure… | - | gap — CREATE-address change on reorg |
| S5.3.A4 [SCSVS-COMM-3] | Ensure robust cross-chain messaging security checks to prevent replay attacks where signa… | W3-29 | covered |
| S5.3.B1 [SCSVS-COMM-3] | Verify that the smart contract supports atomic swaps with robust mechanisms to ensure tha… | - | gap — HTLC/atomic-swap hashlock-timelock |
| S5.3.B2 [SCSVS-COMM-3] | Ensure that the smart contract includes checks to validate the atomic swap conditions and… | - | gap — HTLC/atomic-swap conditions |
| S5.3.B3 [SCSVS-COMM-3] | Check that the smart contract handles potential failures or disputes in atomic swaps secu… | - | gap — HTLC refund/dispute paths |
| S5.3.B4 [SCSVS-COMM-3] | Verify that the atomic swap functionality is tested thoroughly to cover various scenarios… | - | not-applicable — testing process |
| S5.4.A1 [SCSVS-COMM-4] | Verify that the smart contract for cross-chain transactions includes robust mechanisms fo… | W3-52, proto-bridge | covered |
| S5.4.A2 [SCSVS-COMM-4] | Ensure that the smart contract prevents double-spending and replay attacks in cross-chain… | W3-53 | covered |
| S5.4.A3 [SCSVS-COMM-4] | Check that the cross-chain transaction contract handles communication and data integrity… | W3-54 | covered |
| S5.4.A4 [SCSVS-COMM-4] | Verify that the smart contract includes fallback and recovery mechanisms for handling fai… | W3-53 | partial — failed cross-chain message recovery/refund path |
| S6.1.A1 [SCSVS-CRYPTO-1] | Verify that the ecrecover() function handles malformed inputs correctly and does not retu… | EVM-21 | covered |
| S6.1.A2 [SCSVS-CRYPTO-1] | Ensure that signature verification mechanisms are robust against signature malleability a… | EVM-22, W3-28 | covered |
| S6.1.A3 [SCSVS-CRYPTO-1] | Verify that SignatureChecker.isValidSignatureNow handles edge cases properly and does not… | EVM-25, EVM-50 | partial — OZ SignatureChecker advisory not listed |
| S6.1.A4 [SCSVS-CRYPTO-1] | Ensure that all signatures are checked thoroughly to prevent unauthorized transactions or… | W3-28..31 | covered |
| S6.1.A5 [SCSVS-CRYPTO-1] | Validate that signature protection mechanisms are up-to-date and resistant to signature m… | EVM-22, EVM-50 | covered |
| S6.1.B1 [SCSVS-CRYPTO-1] | Verify that multi-signature wallets require a predefined number of signatures before exec… | proto-multisig, W3-05 | covered |
| S6.1.B2 [SCSVS-CRYPTO-1] | Ensure that the multi-signature wallet logic is resistant to replay attacks. | proto-multisig, W3-28 | covered |
| S6.1.B3 [SCSVS-CRYPTO-1] | Verify that the process of adding or removing signatories from the multi-signature wallet… | proto-multisig, W3-66 | covered |
| S6.2.A1 [SCSVS-CRYPTO-2] | Ensure that cryptographic algorithms used for signature verification are secure and follo… | - | not-applicable — general crypto best practice |
| S6.2.B1 [SCSVS-CRYPTO-2] | Verify that ECDSA signature handling functions, such as ECDSA.recover and ECDSA.tryRecove… | EVM-22 | covered |
| S6.3.A1 [SCSVS-CRYPTO-3] | Ensure that random number generation follows best practices and uses secure sources of en… | EVM-26 | covered |
| S6.3.A2 [SCSVS-CRYPTO-3] | Verify that any random number generation is resistant to manipulation and prediction. | EVM-26 | covered |
| S7.1.A1 [SCSVS-ORACLE-1] | Verify that explicit type casting does not lead to overflow or underflow issues. | EVM-28 | covered |
| S7.1.A2 [SCSVS-ORACLE-1] | Verify that integer arithmetic operations do not exceed their bounds to prevent integer o… | EVM-29, EVM-30 | covered |
| S7.1.A3 [SCSVS-ORACLE-1] | Ensure that operations involving time units and other expressions handle potential overfl… | EVM-28 | partial — time-unit literal small-type overflow |
| S7.1.A4 [SCSVS-ORACLE-1] | Verify that division by zero is correctly handled and causes a transaction revert to prev… | W3-21 | partial — division-by-zero on empty state not explicit |
| S7.1.A5 [SCSVS-ORACLE-1] | Ensure that variables are managed within their bounds to prevent reverts due to exceeding… | W3-21 | covered |
| S7.1.A6 [SCSVS-ORACLE-1] | Ensure that arithmetic operations within the unchecked{} block are carefully managed to p… | EVM-29 | covered |
| S7.1.A7 [SCSVS-ORACLE-1] | Confirm that inline assembly operations handle division by zero and overflow/underflow ac… | - | gap — inline-assembly arithmetic semantics |
| S7.1.A8 [SCSVS-ORACLE-1] | Implement checks to handle cases where operations might introduce unintended precision is… | W3-17, W3-18 | covered |
| S7.1.B1 [SCSVS-ORACLE-1] | Verify that fixed-point arithmetic operations are performed safely to prevent overflow, u… | W3-17, W3-21 | covered |
| S7.2.A1 [SCSVS-ORACLE-2] | Ensure that price or rate calculations derived from asset balances are protected from man… | W3-11, W3-23 | covered |
| S7.2.A2 [SCSVS-ORACLE-2] | Ensure that the use of structs and arrays does not lead to data corruption or incorrect v… | EVM-50 | covered |
| S7.2.A3 [SCSVS-ORACLE-2] | Avoid operations that could lead to unintended data type conversions or precision loss by… | W3-17, EVM-28 | covered |
| S7.2.A4 [SCSVS-ORACLE-2] | Enforce a minimum transaction amount to prevent attackers from clogging the network with… | W3-40 | covered |
| S7.2.A5 [SCSVS-ORACLE-2] | Validate that financial operations respect associative properties, ensuring consistent ou… | Audit perspective 2 | partial — split-vs-aggregate equivalence test |
| S7.2.A6 [SCSVS-ORACLE-2] | Implement proper rounding direction for calculations where accounting relies on user shar… | W3-18 | covered |
| S7.2.A7 [SCSVS-ORACLE-2] | Validate that inequalities and comparisons are correctly implemented to handle edge value… | - | gap — boundary comparison off-by-one |
| S7.2.A8 [SCSVS-ORACLE-2] | Ensure that abi.decode adheres to the type limits to avoid reverts due to overflow of tar… | EVM-35 | partial — abi.decode revert on out-of-range values |
| S7.2.A9 [SCSVS-ORACLE-2] | Ensure that logical operators such as `==`, `!=`, `&&`, ` | W3-66 | partial — wrong &&/|| / negation logic |
| S7.2.B1 [SCSVS-ORACLE-2] | Ensure that multiplication is performed before division to maintain precision in calculat… | W3-17 | covered |
| S7.2.B2 [SCSVS-ORACLE-2] | Ensure that the request confirmation number is high enough to mitigate risks associated w… | EVM-26 | partial — VRF confirmations vs reorg depth |
| S7.2.B3 [SCSVS-ORACLE-2] | Verify that off-by-one errors are avoided in loops and iterations, ensuring correct handl… | - | gap — loop off-by-one |
| S7.2.B4 [SCSVS-ORACLE-2] | Verify that unsigned integers are not used to represent negative values, as this can lead… | EVM-28 | covered |
| S7.2.B5 [SCSVS-ORACLE-2] | Verify that calculations with multiple terms handle all possible edge cases for min/max v… | W3-21 | covered |
| S8.1.A1 [SCSVS-BLOCK-1] | Ensure that contracts are protected against insufficient gas griefing attacks by carefull… | EVM-34 | covered |
| S8.1.A2 [SCSVS-BLOCK-1] | Ensure that systems like the RocketDepositPool contract handle failures in functions like… | W3-41 | covered |
| S8.1.A3 [SCSVS-BLOCK-1] | Verify that gas usage in functions and loops is efficient to avoid out-of-gas errors. | W3-38 | covered |
| S8.1.A4 [SCSVS-BLOCK-1] | Implement mechanisms to prevent denial of service attacks due to block gas limits, ensuri… | W3-38 | covered |
| S8.1.B1 [SCSVS-BLOCK-1] | Ensure that try/catch blocks are provided with adequate gas to avoid failures and unexpec… | EVM-35 | covered |
| S8.2.A1 [SCSVS-BLOCK-2] | Avoid using blocking mechanisms that could lead to a Denial-of-Service (DoS) attack. | W3-41 | partial — blocking cross-chain channel DoS |
| S8.2.A2 [SCSVS-BLOCK-2] | Protect against potential DoS in functions like supportsERC165InterfaceUnchecked() by han… | EVM-50 | partial — OZ ERC165Checker advisory not listed |
| S8.2.A3 [SCSVS-BLOCK-2] | Ensure that assertions do not lead to denial of service or unexpected contract reverts, e… | W3-42 | covered |
| S8.2.A4 [SCSVS-BLOCK-2] | Verify that return values from external function calls are checked to prevent issues rela… | EVM-16 | covered |
| S8.2.A5 [SCSVS-BLOCK-2] | Ensure that contract functions are protected against denial of service due to unexpected… | W3-41 | covered |
| S8.2.A6 [SCSVS-BLOCK-2] | Ensure that functions such as supportsERC165InterfaceUnchecked() in ERC165Checker.sol han… | EVM-50 | partial — OZ ERC165Checker advisory not listed |
| S9.1.A1 [SCSVS-BRIDGE-1] | Ensure that payable functions in contracts handle all ETH passed in msg.value and provide… | EVM-33 | covered |
| S9.1.A2 [SCSVS-BRIDGE-1] | Verify that deleting a variable of a nested structure correctly resets all nested level f… | EVM-36 | covered |
| S9.1.A3 [SCSVS-BRIDGE-1] | Verify that storage structs and arrays with types shorter than 32 bytes are handled corre… | EVM-50 | covered |
| S9.1.A4 [SCSVS-BRIDGE-1] | Verify that storage arrays containing structs or other statically-sized arrays are proper… | EVM-50 | covered |
| S9.1.A5 [SCSVS-BRIDGE-1] | Ensure that copying bytes arrays from memory or calldata to storage handles empty arrays… | EVM-50 | covered |
| S9.1.B1 [SCSVS-BRIDGE-1] | Verify that global state updates are correctly handled when working with memory copies to… | EVM-39 | covered |
| S9.2.A1 [SCSVS-BRIDGE-2] | Ensure that private data marked in contracts is protected from unauthorized access throug… | EVM-37 | covered |
| S9.2.B1 [SCSVS-BRIDGE-2] | Verify that zero-knowledge proofs are implemented to ensure privacy without revealing any… | - | gap — ZK verifier soundness/public-input binding |
| S9.2.B2 [SCSVS-BRIDGE-2] | Validate the correctness of proof generation and verification processes to prevent any po… | - | gap — ZK proof generation/verification correctness |
| S9.2.B3 [SCSVS-BRIDGE-2] | Ensure that zero-knowledge proofs are integrated seamlessly with the blockchain to mainta… | - | gap — ZK verifier integration |
| S9.2.C1 [SCSVS-BRIDGE-2] | Verify that private transaction mechanisms (e.g., zk-SNARKs, zk-STARKs) are correctly imp… | - | gap — privacy-pool nullifier/commitment checks |
| S9.2.C2 [SCSVS-BRIDGE-2] | Ensure that private transactions maintain the integrity and validity of the blockchain. | - | gap — privacy-pool integrity |
| S9.2.D1 [SCSVS-BRIDGE-2] | Verify that confidential contracts use cryptographic techniques to hide contract state an… | - | not-applicable — confidential-execution platforms outside EVM |
| S9.2.D2 [SCSVS-BRIDGE-2] | Ensure that only parties with appropriate permissions can access data within confidential… | - | not-applicable — confidential-execution platforms outside EVM |
| S9.3.A1 [SCSVS-BRIDGE-3] | Verify that events are emitted properly, especially for critical changes to ensure tracea… | W3-51 | covered |
| S9.3.A2 [SCSVS-BRIDGE-3] | Verify that the contract’s event logging correctly reflects critical changes to ensure tr… | W3-51 | covered |
| S9.3.B1 [SCSVS-BRIDGE-3] | Implement tools and processes for analyzing event logs to detect anomalies or unauthorize… | - | not-applicable — off-chain monitoring |
| S9.3.B2 [SCSVS-BRIDGE-3] | Set up alerts for unusual patterns or discrepancies in logged events. | - | not-applicable — off-chain monitoring |
| S9.4.A1 [SCSVS-BRIDGE-4] | Ensure that data stored on decentralized platforms like IPFS or Arweave is encrypted and… | - | not-applicable — off-chain storage (IPFS/Arweave) |
| S9.4.A2 [SCSVS-BRIDGE-4] | Implement mechanisms for data redundancy and backup to ensure data availability. | - | not-applicable — off-chain storage availability |
| S10.1.A1 [SCSVS-DEFI-1] | Implement best practices for optimizing gas consumption to ensure cost-effective and effi… | - | not-applicable — gas-only |
| S10.1.B1 [SCSVS-DEFI-1] | Verify that transaction confirmation numbers are chosen appropriately to mitigate risks r… | W3-55 | covered |
| S10.2.A1 [SCSVS-DEFI-2] | Explore and integrate Layer 2 scaling solutions (e.g., rollups, state channels) to improv… | - | not-applicable — scaling design advice |
| S10.2.A2 [SCSVS-DEFI-2] | Verify the security and reliability of Layer 2 solutions before integration. | EVM-27, EVM-42, EVM-49 | partial — L2 integration review (aliasing, forced inclusion) |
| S11.1.A1 [SCSVS-COMP-1] | Verify that the totalSupply value is consistent during token minting operations, ensuring… | EVM-03, EVM-04 | covered |
| S11.1.A2 [SCSVS-COMP-1] | Some tokens have multiple addresses associated with them, which can introduce vulnerabili… | - | gap — double-entrypoint tokens |
| S11.1.A3 [SCSVS-COMP-1] | Verify that tokens handle zero amount transfers properly to prevent issues in integration… | W3-59 | covered |
| S11.1.A4 [SCSVS-COMP-1] | Verify that tokens handle zero amount transfers properly to prevent issues in integration… | W3-59 | covered |
| S11.1.A5 [SCSVS-COMP-1] | Some tokens revert on the transfer of a zero amount, which can cause issues in certain in… | W3-59 | covered |
| S11.1.A6 [SCSVS-COMP-1] | Not all ERC20 tokens comply with the EIP20 standard; some may not return a boolean flag o… | EVM-18, W3-58 | covered |
| S11.2.A1 [SCSVS-COMP-2] | Implement standards and best practices for NFT creation, management, and transfer to prev… | proto-nft | covered |
| S11.2.A2 [SCSVS-COMP-2] | Ensure proper metadata integrity and prevent unauthorized minting or transfers. | proto-nft | partial — metadata/tokenURI integrity |
| S11.2.A3 [SCSVS-COMP-2] | Safeguard against potential exploits related to royalty payments or token burns. | proto-nft #5 | covered |
| S11.3.A1 [SCSVS-COMP-3] | Address potential overhead issues associated with withdrawing stETH or wstETH, including… | W3-57 | partial — stETH withdrawal-queue delay/limits |
| S11.3.A2 [SCSVS-COMP-3] | Handle conversions between stETH and wstETH carefully to avoid potential issues due to th… | W3-15, W3-57 | covered |
| S11.4.A1 [SCSVS-COMP-4] | Verify that mechanisms for detaching sfrxETH from frxETH are robust to prevent discrepanc… | W3-15 | partial — sfrxETH/frxETH reward detachment |
| S11.4.A2 [SCSVS-COMP-4] | Monitor potential future changes in the sfrxETH/ETH rate and ensure users are adequately… | W3-15 | covered |
| S11.5.A1 [SCSVS-COMP-5] | [WIP/Will be removed] | - | not-applicable — WIP placeholder in source |
| S11.6.A1 [SCSVS-COMP-6] | Verify the correct usage of Uniswap’s TickMath and FullMath libraries to ensure proper ha… | EVM-29, EVM-30 | covered |

Totals: covered 111, partial 23, gap 18, n-a 68 (of 220).

### A3. OWASP Smart Contract Top 10 (2025) and SCWE

Source: github.com/OWASP/www-project-smart-contract-top-10 `2025/en/src`. **License: CC-BY-NC-SA-4.0** (LICENSE.md; non-commercial — link only, do not copy). A 2026 edition now exists in the same repo (`2026/en/src`) and is mapped below for reference (not counted).

| source id | short title | covered by (EVM-/W3- ids) | status |
|---|---|---|---|
| SC01:2025 | Access Control | W3-01..05, W3-07, EVM-07, EVM-09, EVM-13, EVM-15 | covered |
| SC02:2025 | Price Oracle Manipulation | W3-11..16, EVM-40..45 | covered |
| SC03:2025 | Logic Errors | W3-17..27, W3-61..69, proto-*, Audit perspectives | covered |
| SC04:2025 | Lack of Input Validation | W3-04, W3-27, W3-30, W3-43, W3-64 | covered |
| SC05:2025 | Reentrancy | EVM-01..05 | covered |
| SC06:2025 | Unchecked External Calls | EVM-16..18, W3-58, EVM-35 | covered |
| SC07:2025 | Flash Loan Attacks | W3-11, W3-22, EVM-51, W3-45, proto-governance #1 | covered |
| SC08:2025 | Integer Overflow and Underflow | EVM-28..30, W3-21 | covered |
| SC09:2025 | Insecure Randomness | EVM-26 | covered |
| SC10:2025 | Denial of Service | W3-38..42, EVM-34 | covered |

Reference — Top 10 2026 (not counted):

| source id | short title | covered by (EVM-/W3- ids) | status |
|---|---|---|---|
| SC01:2026 | Access Control Vulnerabilities | W3-01..06, EVM-13..15 | covered |
| SC02:2026 | Business Logic Vulnerabilities | W3-17..27, W3-61..69, proto-* | covered |
| SC03:2026 | Price Oracle Manipulation | W3-11..16, EVM-40..45 | covered |
| SC04:2026 | Flash-Loan-Facilitated Attacks | W3-11, W3-22, EVM-51 | covered |
| SC05:2026 | Lack of Input Validation | W3-04, W3-27, W3-43 | covered |
| SC06:2026 | Unchecked External Calls | EVM-16..18, W3-58 | covered |
| SC07:2026 | Arithmetic Errors (precision/rounding) | W3-17..21, W3-69 | covered |
| SC08:2026 | Reentrancy Attacks | EVM-01..05 | covered |
| SC09:2026 | Integer Overflow and Underflow | EVM-28..30 | covered |
| SC10:2026 | Proxy and Upgradeability Vulnerabilities | EVM-06..12, W3-07..10 | partial — beacon-proxy upgrade authorization not covered |

### OWASP SCWE (Smart Contract Weakness Enumeration) — category level

SCWE exists: github.com/OWASP/owasp-scs `docs/SCWE/<category>/SCWE-NNN.md`, 156 entries (SCWE-001…156) in 11 SCSVS categories. **License: CC-BY-SA-4.0.** Mapped per category; numbers in the status column are the SCWE ids not covered.

| source id | short title | covered by (EVM-/W3- ids) | status |
|---|---|---|---|
| SCSVS-ARCH (19) | Architecture, proxies, CREATE2, inheritance, init | EVM-06..12, EVM-48, W3-07..10 | partial — beacon upgrade auth (118), shared admin key (119) |
| SCSVS-AUTH (15) | Authorization, tx.origin, signatures, timelocks, ownership | W3-01..05, W3-09, W3-28..31, EVM-13..15, EVM-20 | covered |
| SCSVS-BLOCK (6) | Block variables, randomness, hard-coded gas | EVM-26, EVM-27, EVM-05 | partial — EIP-1559 basefee/gasprice assumptions (127) |
| SCSVS-BRIDGE (8) | Cross-chain messaging, chain split, bridge decimals | W3-52..55, proto-bridge | partial — payload size (087), LZ gas limit (094), NFT burn (096) |
| SCSVS-CODE (42) | Code quality, casting, assembly, ABI, compiler, rounding | EVM-16, EVM-24, EVM-28..30, EVM-35, EVM-36, EVM-50, W3-18 | partial — assembly/free-mem-ptr (039,123), calldata/returndata length (120,122,154), shadowing (010,069) |
| SCSVS-COMM (14) | External calls, delegatecall, hooks, multicall, approvals | EVM-01..06, EVM-14, EVM-17, EVM-19, W3-39 | covered |
| SCSVS-COMP (5) | Token composability: FoT, rebasing, ERC4626, edge cases | W3-56, W3-57, EVM-46, W3-21 | partial — arbitrary storage write (057) |
| SCSVS-CRYPTO (11) | Hashing, signature malleability/replay, VRF, keys | EVM-21..24, W3-28, W3-29, W3-48, EVM-26 | partial — aggregate-signature domain separation (131); VRF callback (115) |
| SCSVS-DEFI (11) | Gas griefing, slippage, supply caps, health checks, queues | W3-33, W3-38, W3-61, EVM-34, proto-lending, proto-staking | partial — rate limiting / outflow caps (077) |
| SCSVS-GOV (16) | Governance, multisig, fallback, ETH handling, MEV | proto-governance, proto-multisig, W3-09, W3-50, EVM-05, EVM-32, EVM-33 | partial — unbounded proposal execution gas (136) |
| SCSVS-ORACLE (9) | Oracle manipulation, staleness, min/max, decimals, TWAP | W3-11..16, EVM-40..45, W3-46 | covered |

Uncovered/partly covered individual SCWE ids (for the gap list): 005/118/119 (beacon & shared admin key), 006/064 (inheritance order), 010/069 (shadowing), 039/123 (inline assembly, free memory pointer), 040 (storage packing), 043 (fallback), 057 (arbitrary storage write), 066 (bitwise ops), 076 (RTLO char), 077 (rate limiting), 087 (cross-chain payload size), 089 (vulnerable libraries), 094 (LZ gas limit), 095 (destination address size), 096 (NFT burn on cross-chain withdrawal), 114 (ECDSA nonce reuse, off-chain), 115 (VRF callback), 120/122/154 (return/calldata length), 127 (basefee), 131 (aggregate-signature domain separation), 136 (proposal execution gas), 145 (constructor params), 152 (custom errors). Pure code-hygiene ids (002, 003, 007, 015, 062, 093) are n-a.

Totals (Top 10 2025 + 11 SCWE categories): covered 13, partial 8, gap 0, n-a 0 (of 21).

### A4. coinspect/learn-evm-attacks

Source: github.com/coinspect/learn-evm-attacks `test/<Category>/<Case>/README.md` frontmatter (master). **License: MIT.** 45 cases; 6 are excluded as smoke targets and were not read.

| source id | short title | covered by (EVM-/W3- ids) | status |
|---|---|---|---|
| Access_Control/DAOMaker | Unprotected init → owner → emergencyExit | W3-01, W3-07 | covered |
| Access_Control/MBCToken | Public swapAndLiquify moves price | W3-01, W3-33, W3-11 | covered |
| Access_Control/PunkProtocol | Proxy re-initialization | W3-07, EVM-07 | covered |
| Access_Control/Rikkei | Unprotected oracle setter | W3-01 | covered |
| Access_Control/Sandbox | Public burn of others' NFTs | W3-01 | covered |
| Access_Control/TempleDao | Spoofed old staking contract in migration | W3-43 | covered |
| Bad_Data_Validation/1inch | — | — | excluded: smoke target |
| Bad_Data_Validation/Bad_Guys_NFT | Whitelist mint amount not bound/checked | W3-27, W3-30, proto-airdrop (leaf binds amount) | covered |
| Bad_Data_Validation/Bond_OlympusDAO | Arbitrary token param in redeem | W3-43 | covered |
| Bad_Data_Validation/LyraDepositWrapper | — | — | excluded: smoke target |
| Bad_Data_Validation/Multichain_Permit | Phantom permit via fallback token | EVM-20, W3-43 | covered |
| Bad_Data_Validation/Superfluid | Forged serialized ctx impersonates user | W3-30, W3-44, EVM-14 | partial — caller-built context/identity blob not authenticated |
| Bridges/ArbitrumInbox | Re-initializable bridge after upgrade | W3-07, W3-10, EVM-07 | covered |
| Bridges/NomadBridge | Zero trusted root accepts any message | proto-bridge #4, W3-10 | covered |
| Bridges/PolyNetworkBridge | Cross-chain call hits keeper admin (selector brute force) | proto-bridge #5, EVM-11 | covered |
| Bridges/RoninBridge | Validator keys compromised | proto-bridge #1, W3-48 | covered |
| Bridges/Wormhole | Uninitialized implementation takeover | EVM-07, W3-07 | covered |
| Business_Logic/Balancer_V2_Pools | — | — | excluded: smoke target |
| Business_Logic/Bunni | — | — | excluded: smoke target |
| Business_Logic/Bvaults | Price from manipulable pair | W3-11 | covered |
| Business_Logic/Compound | TUSD double-entrypoint bypasses sweep | W3-46, W3-59 | partial — double-entrypoint token bypassing sweep exclusion |
| Business_Logic/Cork_Finance | — | — | excluded: smoke target |
| Business_Logic/EarningFarm | Unauthenticated flash-loan callback | EVM-51, W3-45 | covered |
| Business_Logic/Fantasm_Finance | Native collateral amount never checked | EVM-33, W3-60 | covered |
| Business_Logic/FourMeme | Pool pre-created before graduation migration | proto-airdrop #5, W3-08 | covered |
| Business_Logic/Furucombo | Delegatecall to attacker-set implementation | EVM-06, W3-06 | covered |
| Business_Logic/Futureswap | Unit mismatch in fee calculation | W3-14, W3-20 | covered |
| Business_Logic/MobiusDAO | Double 1e18 scaling of price | W3-14, W3-20 | covered |
| Business_Logic/OneRingFinance | Share price from reserves | W3-11, W3-15 | covered |
| Business_Logic/OnyxProtocol | Empty-market exchange-rate manipulation | W3-22, proto-lending #3 | covered |
| Business_Logic/Polter_Finance | Lending oracle from spot pool | W3-11, proto-lending #1 | covered |
| Business_Logic/Seaman | Forced swaps on transfer at manipulated price | W3-33, W3-37 | covered |
| Business_Logic/SIRTrading | — | — | excluded: smoke target |
| Business_Logic/Team_Finance | Migration with attacker token / params | W3-43, W3-33 | covered |
| Business_Logic/TornadoCash_Governance | Proposal target replaced (metamorphic) | EVM-48, proto-governance #3 | covered |
| Business_Logic/Uranium | AMM K-check constant mismatch | W3-69 | covered |
| Business_Logic/Usds | isContract false during construction | EVM-38 | covered |
| Business_Logic/VesperRariFuse | Low-liquidity TWAP manipulation | W3-13 | covered |
| Reentrancy/CreamFinance | Cross-contract ERC777 (AMP) hook reentrancy | EVM-04, EVM-02 | covered |
| Reentrancy/CurvePoolOracle | Read-only reentrancy on virtual price | EVM-03 | covered |
| Reentrancy/DFXFinance | Deposit inside flash callback repays loan | EVM-02, W3-23 | covered |
| Reentrancy/FeiProtocol | Cross-function reentrancy in Compound fork | EVM-01, EVM-02 | covered |
| Reentrancy/HundredFinance | ERC667 transferAndCall hook reentrancy | EVM-04 | partial — ERC677/transferAndCall hooks not named |
| Reentrancy/Paraluni | Malicious token reenters deposit | W3-43, EVM-01 | covered |
| Reentrancy/RevestFinance | ERC1155 callback reentrancy | EVM-04 | covered |

Totals: covered 36, partial 3, gap 0, n-a 0, excluded 6 (of 45).

