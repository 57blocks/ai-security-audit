# sec-web3-evm

Solidity / EVM-specific security knowledge pack (ID prefix `EVM-`). Load it when writing or auditing contracts in `.sol`, `foundry.toml`, or `hardhat.config.*` projects; it must be used together with `sec-web3-common` (chain-agnostic W3-xx and protocol type pages).

**Coverage** (51 items, EVM-01 ~ EVM-51)
- Reentrancy: classic, cross-function, read-only, ERC777/721/1155 hooks, the 2300 gas myth (EVM-01~05)
- delegatecall and proxies: controllable delegatecall, unprotected initialization, storage collisions, UUPS/Transparent pitfalls, initializer chains (EVM-06~12)
- Identity: `tx.origin`, ERC-2771 + Multicall, overrides dropping guards (EVM-13~15)
- External calls: low-level call return values, codeless addresses, non-standard ERC20, approve, phantom permit (EVM-16~20)
- Signatures: `ecrecover` zero address, malleability, EIP-712 encoding, `encodePacked` collisions, ERC-1271 (EVM-21~25)
- Block properties and randomness, L2 time semantics (EVM-26~27)
- Arithmetic: unsafe casts, `unchecked`, <0.8 (EVM-28~30)
- Native coin: `msg.value` reused in loops, forced ETH, inconsistent payable (EVM-31~33)
- gas griefing / returnbomb / try-catch blind spots (EVM-34~35)
- Storage: delete/arrays, private is not private, EOA checks and EIP-7702, storage/memory (EVM-36~39)
- Oracles: Chainlink validation, min/max circuit breakers, L2 sequencer, revert DoS, Uniswap slot0, TWAP implementation (EVM-40~45)
- ERC4626 inflation and spec deviations (EVM-46~47)
- Metamorphic contracts, multi-chain deployment differences, compiler bugs, flash loan callback validation (EVM-48~51)
- PoC guide: a minimal skeleton in SKILL.md + full templates in `refs/poc-foundry.md` (local, fork, attacker contract, invariant tests)

**Not covered**
- Chain-agnostic economic/protocol design issues → `sec-web3-common`.
- Vyper language details (only known compiler bugs are covered); in-depth audits of hand-written Huff/Yul contracts.
- Frontend/wallet signing UX, RPC node security.

## Upstream sources
| Source | commit | License | Parts used |
|---|---|---|---|
| pashov/skills | `eacfc09b` | MIT | solidity-auditor: hacking-agents (access-control, boundary, economic-security, execution-trace, math-precision, periphery, trust-gap), senior-auditor-sop; x-ray: references/threats.md. All rewritten |
| affaan-m/ECC | `b38be6a7` | MIT | skills/defi-amm-security (CEI, TWAP, slippage, audit tool commands), skills/evm-token-decimals. Rewritten |
| mukul975/Anthropic-Cybersecurity-Skills | `54a79883` | Apache-2.0 | skills/auditing-foundry-smart-contract-security (toolchain, fuzz/invariant, keystore deployment). Rewritten |
| stellar/stellar-dev-skill | `313832e9` | Apache-2.0 | Not used directly in this pack (chain-agnostic ideas went into sec-web3-common) |
| cloudflare/security-audit-skill | `c1c8a8c1` | MIT | Reviewed; no contract-related content, not used |
| SWC Registry, EIP-150/712/1271/1822/1967/2535/3855/4626/6780/7201/7702, OpenZeppelin docs and security advisories, Chainlink / Uniswap / Aave docs, Solidity docs | — | Public standards/docs | Referenced by name |
| trailofbits/skills, crytic/building-secure-contracts (CC-BY-SA), SlowMist Knowledge-Base, softstack audits (no license) | — | — | **Link only**, see Further reading in SKILL.md; not rewritten into this pack |

## Required audit tools
| Tool | Install | Run | Notes |
|---|---|---|---|
| Foundry (required) | `curl -L https://foundry.paradigm.xyz \| bash && foundryup` | `forge build`; `forge test -vvv`; `forge test --fuzz-runs 10000`; `forge coverage --report summary`; `forge inspect <C> storageLayout` | PoC, fuzz/invariant, storage layout comparison |
| Slither (required) | `pipx install slither-analyzer` (or `pip install slither-analyzer`, preferably in a virtualenv); needs `solc-select` to match the compiler version | `slither . --json slither.json`; excluding dependencies: `slither . --exclude-dependencies --json slither.json` | Results are leads; they must be confirmed manually before being written up as findings |
| Aderyn (optional) | `cargo install aderyn` or `npm i -g @cyfrin/aderyn` | `aderyn . -o aderyn.json` | Complements Slither |
| OZ Upgrades validation (upgradeable projects) | `npm i -D @openzeppelin/upgrades-core` or `openzeppelin-foundry-upgrades` | `npx @openzeppelin/upgrades-core validate` | Storage layout and initialization checks |
| gitleaks (recommended) | See the official install instructions | `gitleaks detect --no-banner` | Checks for committed private keys/mnemonics |

Safety note: run analysis only on a trusted checkout or in an isolated environment; do not analyze untrusted code on a machine with an unlocked funded wallet; keep RPC URLs and private keys out of command history and reports (deploy with a `cast wallet import` encrypted keystore).

## Known limitations
- Default severities describe the typical case; adjust per `severity.md` based on funds at risk and exploit conditions, and state the reason.
- Chainlink, OZ, and Uniswap behavior follows their 2026 documentation; recheck after version updates (e.g. API differences between OZ v5 and v4).
- L2/multi-chain difference items list only common pitfalls; before launching on a new chain, check that chain's official "differences from Ethereum" documentation.
- Static analysis tools cannot find economic vulnerabilities; PoCs and invariant tests are a necessary complement.
