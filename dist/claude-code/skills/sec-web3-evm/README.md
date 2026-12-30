# sec-web3-evm

Solidity / EVM-specific security knowledge pack (ID prefix `EVM-`). Load it when writing or auditing contracts in `.sol`, `foundry.toml`, or `hardhat.config.*` projects; it must be used together with `sec-web3-common` (chain-agnostic W3-xx and protocol type pages).

**Coverage** (124 items, EVM-01 ~ EVM-124; the index in SKILL.md lists them by file)
- Reentrancy, external calls, native coin, gas, transient storage (EIP-1153) — `refs/items-reentrancy-calls.md`
- Proxies, initialization, deployment, compilers, CREATE2 squatting, CPIMP, clones, Diamond — `refs/items-proxy-deploy.md`
- Identity, permissions and signatures — `refs/items-identity-signatures.md`
- EIP-7702 delegated EOAs, ERC-4337/7579 accounts and paymasters, ERC-6492/1271, Permit2 — `refs/items-accounts.md`
- Block properties, arithmetic, storage — `refs/items-math-storage.md`
- Inline assembly / Yul, calldata parsing, early exits that skip modifier tails, Vyper — `refs/items-assembly-vyper.md`
- Oracles, ERC4626, flash-loan callbacks — `refs/items-oracles-vaults.md`
- Uniswap v4 hooks and flash accounting, JIT liquidity, position NFTs, tick math, V2 forks — `refs/items-v4-amm.md`
- Tokens and NFTs (ERC721A, ERC1155, ERC6909, ERC7540, double-entrypoint, Merkle), foreign ids, external-protocol state — `refs/items-tokens-integrations.md`
- LayerZero OApp/OFT, CCIP, Arbitrum retryables, L1→L2 aliasing — `refs/items-crosschain.md`
- Audit perspectives: two method lenses (guard consistency and asymmetry; precision, boundaries and low-level code) and an item assignment per perspective; method pages `refs/method-*.md` (guard consistency, asymmetry, precision and boundaries, invariant fuzzing, Halmos, fork verification)
- PoC guide: a minimal skeleton in SKILL.md + full templates in `refs/poc-foundry.md` (local, fork, attacker contract, invariant tests)

**Not covered**
- Chain-agnostic economic/protocol design issues → `sec-web3-common`.
- In-depth audits of hand-written Huff contracts.
- Frontend/wallet signing UX, RPC node security.

## Upstream sources
| Source | commit | License | Parts used |
|---|---|---|---|
| pashov/skills | `749903d4` | MIT | solidity-auditor/references/attack-vectors (266 vectors, mapped in docs/sec-web3-evm-coverage.md); new items EVM-52~120 cite vector numbers or their own sources. Rewritten |
| pashov/skills | `eacfc09b` | MIT | solidity-auditor: hacking-agents (access-control, boundary, economic-security, execution-trace, math-precision, periphery, trust-gap), senior-auditor-sop; x-ray: references/threats.md. All rewritten |
| affaan-m/ECC | `b38be6a7` | MIT | skills/defi-amm-security (CEI, TWAP, slippage, audit tool commands), skills/evm-token-decimals. Rewritten |
| mukul975/Anthropic-Cybersecurity-Skills | `54a79883` | Apache-2.0 | skills/auditing-foundry-smart-contract-security (toolchain, fuzz/invariant, keystore deployment). Rewritten |
| stellar/stellar-dev-skill | `313832e9` | Apache-2.0 | Not used directly in this pack (chain-agnostic ideas went into sec-web3-common) |
| cloudflare/security-audit-skill | `c1c8a8c1` | MIT | Reviewed; no contract-related content, not used |
| SWC Registry, EIP-150/712/1271/1822/1967/2535/3855/4626/6780/7201/7702, OpenZeppelin docs and security advisories, Chainlink / Uniswap / Aave docs, Solidity docs | — | Public standards/docs | Referenced by name |
| Public audit reports: Sherlock Notional Exponent (2025-06), Code4rena Hybra Finance and Sequence (2025-10), Trail of Bits Otim Smart Wallet (2025-03) | — | None stated | Cited by link and finding id in EVM-49, 64, 65, 85, 88, 92, 116, 120~123; no report text copied |
| trailofbits/skills, crytic/building-secure-contracts (CC-BY-SA), SlowMist Knowledge-Base, softstack audits (no license) | — | — | **Link only**, see Further reading in SKILL.md; not rewritten into this pack |

## Required audit tools
| Tool | Install | Run | Notes |
|---|---|---|---|
| Foundry (required) | `brew install foundry` (Linux: pinned release checked with `gh attestation verify`, see sec-core `tools.yaml`) | `forge build`; `forge test -vvv`; `forge test --fuzz-runs 10000`; `forge coverage --report summary`; `forge inspect <C> storageLayout` | PoC, fuzz/invariant, storage layout comparison |
| Slither (required) | `pipx install slither-analyzer` (or `pip install slither-analyzer`, preferably in a virtualenv); needs `solc-select` to match the compiler version | `slither . --json slither.json`; excluding dependencies: `slither . --exclude-dependencies --json slither.json` | Results are leads; they must be confirmed manually before being written up as findings |
| Aderyn (recommended) | `npm i -g @cyfrin/aderyn` | `aderyn . -o aderyn.json` | Complements Slither |
| Halmos (recommended) | `uv tool install halmos` | `halmos --function check_<property> --loop 4` | Bounded proofs for specific arithmetic claims (`refs/method-halmos.md`) |
| Medusa (optional) | `brew install medusa` | `medusa fuzz` | Parallel invariant fuzzing; Foundry invariant tests are the default (`refs/method-invariant-fuzz.md`) |
| anvil (live mode) | part of Foundry | `anvil --fork-url "$ETH_RPC_URL" --fork-block-number <N> --host 127.0.0.1` | Local fork verification (`refs/method-fork.md`) |
| OZ Upgrades validation (upgradeable projects) | `npm i -D @openzeppelin/upgrades-core` or `openzeppelin-foundry-upgrades` | `npx @openzeppelin/upgrades-core validate` | Storage layout and initialization checks |
| gitleaks (recommended) | See the official install instructions | `gitleaks detect --no-banner` | Checks for committed private keys/mnemonics |

Safety note: run analysis only on a trusted checkout or in an isolated environment; do not analyze untrusted code on a machine with an unlocked funded wallet; keep RPC URLs and private keys out of command history and reports (deploy with a `cast wallet import` encrypted keystore).

## Known limitations
- Default severities describe the typical case; adjust per `severity.md` based on funds at risk and exploit conditions, and state the reason.
- Chainlink, OZ, and Uniswap behavior follows their 2026 documentation; recheck after version updates (e.g. API differences between OZ v5 and v4).
- L2/multi-chain difference items list only common pitfalls; before launching on a new chain, check that chain's official "differences from Ethereum" documentation.
- Static analysis tools cannot find economic vulnerabilities; PoCs and invariant tests are a necessary complement.
