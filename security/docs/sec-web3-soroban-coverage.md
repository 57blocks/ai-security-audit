# sec-web3-soroban v2 coverage matrix

Date: 2026-11-12. Maps every vulnerability class found in the four research passes (platform, audit reports, repository fixes, web/detectors) and the four user-named sources to SOR / W3 items, or records why it was not added. Plan: [sec-web3-soroban-checklist-plan.md](sec-web3-soroban-checklist-plan.md).

## Platform (host, SDK, CAPs, advisories)

| Class | Item |
|---|---|
| Signed auth entry matched at any frame, not revocable (auth.rs) | SOR-49 |
| `require_auth` on a C-address runs `__check_auth` | SOR-50 |
| `__check_auth` self re-entry after instance storage is persisted (frame.rs SelfAllowed) | SOR-59 |
| Cross-account replay of legacy credentials (CAP-71-02) | SOR-55 |
| Executable references (CAP-85) | SOR-66; SOR-07 (`ExternalRef` context) |
| Factory salt squatting, SAC pre-deploy | SOR-64 |
| SAC balance is not spendable; issuer `i64::MAX`; CAP-73 | SOR-78 |
| Footprint / budget griefing; uncatchable errors | SOR-76, SOR-32 |
| Ledger time (CAP-88, CAP-70) | SOR-73 |
| SDK 28 tolerant struct decoding | SOR-72, SOR-13 |
| Validator freeze of entries (CAP-77) | SOR-79 (trust assumption), SOR-36 |
| Poseidon V1 collisions (GHSA-g2p6); `poseidon_permutation` reduces inputs mod p | SOR-85, SOR-83 |
| `secp256k1_recover` digest; ML-DSA (CAP-87) | SOR-87, SOR-60 |
| `#[contractimpl]` name collision (GHSA-4chv) | SOR-68 |
| `Fr` equality without reduction (GHSA-x2hw) | SOR-83 |
| Implicit invoker auth, self/mutual delegation (GHSA-jpg9) | SOR-51 |
| MuxedAddress / memo (CAP-67, CAP-84, GHSA-3p8h, GHSA-pm4j) | SOR-80 |
| `slice` / `gen_range` overflow (GHSA-96xm) | SOR-27, SOR-44, SOR-47 |
| Twelve corrections to v1 text (re-entry, replay, decoding, archival, TTL clamps, limits, PRNG, events, try_ nesting) | Platform table, noise list, SOR-12, 13, 19~24, 32, 34, 44, 46, PoC guide |

## Audit reports (39 reports)

| Class | Item |
|---|---|
| `__check_auth` trusts unsigned signature fields | SOR-58 |
| Signer canonicalization, malleability, duplicates | SOR-60 |
| Smart-account rule / signer / policy lifecycle | SOR-61, SOR-62 |
| TTL desync between coupled entries | SOR-69 |
| Auth-tree overreach under a signed root | SOR-52 |
| Deployer-address squatting | SOR-64 |
| Factory deploys caller-supplied WASM | SOR-65 |
| Deferred write-back caches | SOR-70, W3-95 |
| Per-ledger memoization | SOR-73 |
| Cross-contract ABI drift | SOR-77 |
| Sub-invocation auth bound to live state | SOR-53 |
| Address kind confusion, `exists()` vs `executable()` | SOR-81 |
| Macro guards doing less than they appear | SOR-67 |
| About 35 supplementary checks | "Also check" bullets on SOR-01~47 and W3 items |

## Repository fixes (78 commits)

| Class | Item |
|---|---|
| `invoke_contract::<()>` return-type trap | SOR-77 |
| Residual allowance before an arbitrary call | SOR-56 |
| Non-canonical signer encodings | SOR-60 |
| Protocol-owned address as the user argument | W3-97, SOR-81 |
| Mutated struct never written back | SOR-70, W3-95 |
| Irrecoverable inbound cross-chain messages | SOR-88 |
| Protocol-type patterns | `refs/proto-*.md` |

## Web, detectors, incidents

| Class | Item |
|---|---|
| Unsigned rule selection (OZ v0.7 H-01, Moonlight) | SOR-58 |
| Fee-sponsor / relayer via source-account credentials | SOR-54 |
| Simulation-signed auth phishing | SOR-52 |
| Unsatisfiable nested auth, duplicate `require_auth` | SOR-53 |
| ABI mismatch | SOR-77 |
| Predictable salts | SOR-64 |
| `Map` ordering and set semantics | SOR-71 |
| Non-injective hash encoding | SOR-86 |
| `__check_auth` storage hazards (P25 host fixes) | SOR-59 |
| Ledger-count vs wall-clock units | SOR-73 |
| Macro access-control pitfalls | SOR-67 |
| Forced callbacks to unauthenticated receivers | SOR-57 |
| Event size limit | SOR-75 |
| Detector catalogs (Scout, XOXNO fork, OZ detectors SDK, Soroban-Linter) | Mapped in research; no detector without an item |
| YieldBlox 2026-02 | SOR-82, W3-13 supplement |
| P23 archival post-mortem (stale restored values) | SOR-22 / SOR-21 supplement |

## User-named sources

| Source | Result |
|---|---|
| stellar/stellar-dev-skill | Pin moved to `fb63412`; five stale facts fixed (SOR-12, 32, 34, 40, 42), issuer lock (SOR-79), ZK pitfalls (SOR-84) |
| mariaelisaaraya/stellar-security-guide | W3-96, SOR-35 parallel `Vec`; its `initialize` example and reentrancy explanation are wrong and not used |
| verified-skill.com stella/security-audit | Not Soroban (web audit skill); no items |
| skillsdirectory sickn33 soroban-contract-audit | Finding-register template; its "reentrancy" and "gas" classes are listed as noise |

## Not added

| Class | Reason |
|---|---|
| W3-98 thin-liquidity collateral | Already W3-13; added as an "Also check" there, Soroban form is SOR-82 |
| Key squatting / first-writer-wins as its own item | Covered by SOR-64 (addresses) and SOR-25 supplement (keys) |
| Client-side checks (network passphrase, simulate before sign, SEP-8 revised transactions, `sendTransaction` statuses) | Not contract code; wallet and web packs |
| Validator / node hardening | Infrastructure, out of scope |
| Holdout material (OpenZeppelin v0.6 audit, DeFindex, Code4rena 2026-04 K2, Comet) | Benchmark isolation |
