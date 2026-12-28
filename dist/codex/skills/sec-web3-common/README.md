# sec-web3-common

Chain-agnostic smart contract security knowledge pack (ID prefix `W3-`). The AI loads it when writing contracts, reviewing DeFi designs, or auditing, together with the chain-specific knowledge packs (`sec-web3-evm`, etc.).

**Coverage** (119 items, W3-01 ~ W3-119; the index in SKILL.md lists them by file)
- Access control and privileged roles, confused deputy, role grant/revoke lifecycle (W3-01~06, W3-117)
- Upgrades and initialization (W3-07~10)
- Oracles and prices: spot price, TWAP, freshness, precision, derivative asset pricing, circuit breakers, pending exits valued at the live rate (W3-11~16, W3-116)
- Precision, rounding, decimals (W3-17~21)
- Accounting invariants: first-depositor inflation, donations, shares sized after the deposit is counted, checkpoints, double claims, self-transfers, mixed income and reserve buckets, slashing lifecycle (W3-22~27, W3-115, W3-118, W3-119)
- Signature replay: nonce, chainId/domain, parameter binding, expiry, permit front-running (W3-28~32)
- Front-running / MEV / slippage / deadline (W3-33~37)
- DoS: unbounded loops, push payments, dust griefing, dependency failure (W3-38~42)
- External call trust, callback validation (W3-43~45)
- Centralization and key management (W3-46~48), pause and emergency (W3-49~50), events (W3-51)
- Cross-chain message validation (W3-52~55), token compatibility (W3-56~60)
- Metering, configuration and boundary consistency: caps that miss pending amounts, charge vs delivery mismatch, gross/net mix-ups, setters that miss fields, piecewise curve discontinuities, collection dedup, remainder assigned to the last item, pool/market uniqueness, inconsistent scaling on the two sides of an invariant (W3-61~69)
- Exits and withdrawal queues, projected-rate redemptions, per-leg route checks, record overwrites, duplicate array entries, caps on every writer, lock bypasses, idle aggregator deposits, unclaimed external rewards, boundary errors (W3-70~72, W3-83~87, W3-89~90, W3-92); one record loaded twice and written back separately, overwrite instead of accumulate, protocol-owned addresses passed as the user (W3-95~97); per-call limits beaten by batching, read functions that write, value parked with no withdraw path, direct transfers that skip flow guards (W3-111~114)
- Lending and liquidation edge cases, terminal-state settlement, epochs, governance thresholds, timing, delegation and proposal mechanics, order pricing after creation, perp mark/funding, self-matching, auction sniping (W3-73~82, W3-91, W3-94)
- Bridge rate limits (W3-88), migration and deprecation (W3-93)
- Audit perspectives (permissions / funds flow / oracles and prices / state and upgrades / sibling-function diff table)
- Protocol type pages `refs/proto-*.md`: DEX/AMM, lending, vaults, staking, bridges, stablecoins, governance, airdrop/launchpad, NFT, multisig, restaking/LRT, perpetuals, intents/orderbooks, auctions, options, prediction markets, smart accounts, ZK verifiers/privacy pools

**Not covered**
- Language/VM details (concrete forms of reentrancy, proxy storage slots, `ecrecover`, etc.) → `sec-web3-evm`; Solana/Move/Soroban/TON see their own knowledge packs.
- Implementation security of wallets, frontends, backend APIs, and key custody services → `sec-wal-*` / `sec-web-*`.
- Business soundness of economic models/tokenomics.

## Upstream sources
| Source | commit | License | Parts used |
|---|---|---|---|
| pashov/skills | `eacfc09b` | MIT | solidity-auditor: hacking-agents (access-control, boundary, economic-security, execution-trace, math-precision, periphery, trust-gap), senior-auditor-sop; x-ray: references/threats.md (protocol threat profiles, lifecycle stages). All rewritten |
| stellar/stellar-dev-skill | `313832e9` | Apache-2.0 | Chain-agnostic parts of skills/smart-contracts/security.md (re-initialization, arbitrary contract calls, check-then-act, external return values, resource exhaustion). Rewritten |
| affaan-m/ECC | `b38be6a7` | MIT | skills/defi-amm-security, skills/evm-token-decimals. Rewritten |
| mukul975/Anthropic-Cybersecurity-Skills | `54a79883` | Apache-2.0 | skills/auditing-foundry-smart-contract-security (key hygiene, deployment process). Rewritten |
| cloudflare/security-audit-skill | `c1c8a8c1` | MIT | Reviewed; no contract-related content, not used |
| SWC Registry, Immunefi Severity v2.3, EIP-712/2612, OpenZeppelin docs | — | Public standards | Referenced by name |
| SlowMist Knowledge-Base, softstack audits, trailofbits/skills (building-secure-contracts) | — | No license / CC-BY-SA | **Link only**, see Further reading in SKILL.md; not rewritten into this pack |

**NOTICE (Apache-2.0 attribution)**: parts of this pack are adapted from stellar/stellar-dev-skill (https://github.com/stellar/stellar-dev-skill , commit 313832e9, Stellar Development Foundation) and mukul975/Anthropic-Cybersecurity-Skills (https://github.com/mukul975/Anthropic-Cybersecurity-Skills , commit 54a79883), licensed under the Apache License 2.0 (https://www.apache.org/licenses/LICENSE-2.0). Changes: rewritten in our own words into W3-numbered checklist items. MIT sources are credited in the table above and in [THIRD_PARTY_NOTICES.md](../../../THIRD_PARTY_NOTICES.md).

A source of the form `bench <target> <ref id>` refers to an answer entry in this repository's `bench/expected/` (the finding ID from a public audit report), and records which comparison test added the rule.

Incident names and summaries in the protocol pages come from public reporting (rekt.news, project post-mortems); only the incident name and a one-sentence cause are given.

## Required audit tools
This pack is chain-agnostic and does not mandate tools. When auditing, load the tools of the pack for the target chain (EVM: `slither`, `forge`, see `sec-web3-evm`). General helpers:
- `gitleaks detect` — check for private keys/mnemonics committed to the repo (W3-48).
- Block explorer / `cast` — verify owner, multisig threshold, timelock delay (W3-09, W3-46).

## Known limitations
- Default severities describe the "typical case"; adjust the actual severity per `severity.md` based on funds at risk and exploit conditions, and state the reason.
- Protocol type pages list only the most common patterns; newer mechanisms (intents, restaking, points systems, etc.) need manual threat modeling.
- Incident descriptions are simplified summaries; check the original post-mortem before citing.
- Example code is written in Solidity; rewrite it in the relevant language for non-EVM chains.
