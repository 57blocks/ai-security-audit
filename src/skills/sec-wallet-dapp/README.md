# sec-wallet-dapp

Security knowledge pack for wallets, DApp frontends and Web3 backends (ID prefix `WAL-`). The AI loads it when writing wallet apps, wallet-connected frontends, signing/login flows, and relayer/indexer/deposit-withdrawal/key-custody services; during an audit it checks from four perspectives.

**Coverage** (88 items, WAL-01 to WAL-88; items live in `refs/items-*.md`, indexed from SKILL.md)
- Keys and mnemonics: entropy, client/mobile/backend storage, memory, logs and telemetry, clipboard, screenshots, backup export, hot-wallet limits, rotation, test keys committed to the repo, private keys in frontend env, extension/embedded wallet message boundaries, keys overwritten or left behind (WAL-01–14, WAL-88)
- Signing and authorization: blind signing, EIP-712 domain, `eth_sign`, Permit/Permit2, unlimited approvals, SIWE, Solana signIn, Stellar SEP-10/45/53, TON Connect proof, cross-chain replay, backend signature verification, ERC-1271/6492, request origin and WalletConnect, requester-controlled prompt text (WAL-15–27, WAL-85)
- DApp frontend: wallet state and network, parameter tampering, simulation, untrusted contract addresses, RPC trust and keys, dependency poisoning, CSP/SRI, DNS/hosting, clickjacking, XSS, address poisoning/ENS, IPFS hosting (WAL-28–41)
- Backend: relayer, gas sponsorship, nonce races, confirmation depth and reorgs, memo/tag, fake-token deposits, withdrawal risk controls, webhooks, prices, signing service, custody/multisig change-request display, signer-set independence (WAL-42–51, WAL-84, WAL-86)
- Account abstraction: ERC-4337 accounts and paymasters (EntryPoint v0.8/v0.9, ERC-7562, ERC-7677), session keys and ERC-7715 permissions, EIP-7702 (chainId 0 replay, `0xef0100` detection), Safe modules/guards/delegatecall (WAL-52–55)
- Wallet client: release and store-publish pipeline, in-app browser / WebView bridge, deep links, injected-provider hijack (EIP-6963), extension vault and UI hardening, attacker-controlled token/NFT/chain metadata, hardware-wallet integration, plugin/Snap platforms (WAL-56–62, WAL-87, `refs/items-wallet-client.md`)
- Cryptography and key services: embedded/social-login key shares, MPC/TSS proofs, reusable nonce material, multi-party abort semantics, signing-library versions and constant time, passkeys/WebAuthn, HD derivation, DKG and key-refresh dealer validation (WAL-63–69, WAL-83, `refs/items-crypto-libs.md`)
- Non-EVM signing: Solana authority changes, durable nonces, fee-payer co-signing, Bitcoin PSBT/sighash, Solana Actions/Blinks, Telegram Mini App `initData`, TON Connect `sendTransaction`/`signMessage`/`signData`, Sui/Aptos wallet-standard outputs (WAL-70–77, `refs/items-non-evm-signing.md`)
- New interaction standards: EIP-5792 batch display, ERC-7730 / selector metadata trust, trusting simulation results (WAL-78–80, `refs/items-signing.md`)
- Agent payments: x402 resource-server/facilitator verification, agent-wallet spending policy (WAL-81–82, `refs/items-agent-payments.md`)
- `refs/signing-standards.md`: EIP-191/712/2612/Permit2/4361/1271/6492/4337/5792/7677/7702/7715, ERC-7730, EntryPoint versions, SEP-10/45/53, TON Connect proof/sendTransaction/signMessage/signData, Solana signMessage/signIn/durable nonces/Actions, Bitcoin PSBT, Telegram `initData`, x402, Sui/Aptos
- `refs/incidents.md`: dated incidents with sources: @solana/web3.js (2024-12), Bybit/Safe (2025-02), 7702 batch drainer (2025-05), chalk/debug (2025-09), $50M address poisoning and Trust Wallet extension (2025-12), Fearless Wallet, x402 advisories, fake deposits, Web3Auth/Keplr (2026-11), Radiant, Ledger Connect Kit, Atomic, Milk Sad, Profanity, Curve DNS, Slope, BadgerDAO, Permit phishing

**Not covered**
- Contract internals (contract side of signature replay, permit implementation, oracles) → `sec-web3-common`, `sec-web3-evm`, `sec-web3-soroban`, etc.; this pack only references them.
- General Web (XSS, CSRF, JWT, dependency-scanning details) → `sec-web`.
- Native mobile (jailbreak detection, certificate pinning, IPC) → `sec-mobile`.
- Formal security proofs of MPC/TSS protocols (implementation flaws are covered by WAL-63–66), hardware wallet firmware, exchange compliance (KYC/AML, Travel Rule).

## Upstream sources

| Source | commit | License | Parts used |
|---|---|---|---|
| [stellar/stellar-dev-skill](https://github.com/stellar/stellar-dev-skill) | `313832e9` | Apache-2.0 | `skills/smart-contracts/security.md` "Client-side" checklist (network passphrase, simulation, display, contract address verification); `skills/dapp/SKILL.md` (wallet connection, Transaction UX Checklist, network mismatch); `skills/dapp/smart-accounts.md` (passkey smart accounts, relayer sponsorship); `skills/standards/SKILL.md` (SEP index). Rewritten |
| [affaan-m/ECC](https://github.com/affaan-m/ECC) | `b38be6a7` | MIT | `skills/security-review/SKILL.md` "Blockchain Security (Solana)" (wallet signature verification, transaction verification, no blind signing); `skills/llm-trading-agent-security/SKILL.md` (limits, simulate before sending, wallet isolation); `skills/agent-payment-x402/SKILL.md` (spending policy set by the orchestrator). Rewritten, with added requirements upstream does not cover such as nonce/domain |
| [cloudflare/security-audit-skill](https://github.com/cloudflare/security-audit-skill) | `c1c8a8c1` | MIT | `skills/security-audit/CLIENT-SIDE.md` (postMessage, browser storage, extension trust); `SUPPLY-CHAIN-AND-RELEASE.md` (release authorization, root of trust); `CLOUD-AND-DEPLOYMENT.md` (workload identity / IAM). Rewritten |
| [mukul975/Anthropic-Cybersecurity-Skills](https://github.com/mukul975/Anthropic-Cybersecurity-Skills) | `54a79883` | Apache-2.0 | `skills/detecting-malicious-npm-packages` (install scripts, obfuscation, typosquatting heuristics, guarddog); `skills/implementing-secrets-management-with-vault` (centralized custody approach). Rewritten |
| [pashov/skills](https://github.com/pashov/skills) | `eacfc09b` | MIT | `x-ray/references/threats.md` (residual approvals on deprecated contracts). Rewritten |
| EIP-155/191/712/1271/2612/4337/4361/6492/7201/7702, ERC-7562, ERC-2771, EIP-1193, EIP-55, ENSIP-15, BIP-39, SEP-10/29/45/53, TON Connect, Solana Wallet Standard, Permit2 docs, WalletConnect Verify docs, OWASP MASVS / Cheat Sheets, CWE | — | Public standards (OWASP is CC-BY-SA, referenced by name only) | Referenced by name/number |
| [multiversx/mx-ai-skills](https://github.com/multiversx/mx-ai-skills) | `192c4c41` | MIT | `skills/mvx-dapp-audit/SKILL.md` (payload changes between UI and signer, preview requirements, access-token storage). Rewritten |
| [coinbase/x402](https://github.com/coinbase/x402) | `0e6e8c55` | Apache-2.0 | `specs/schemes/exact/scheme_exact_evm.md` (verification steps); GHSA-3j63, GHSA-qr2g. Rewritten |
| [ton-blockchain/ton-connect](https://github.com/ton-blockchain/ton-connect) | `5656a962` | Apache-2.0 | `spec/connect.md`, `spec/rpc.md`, `guides/wallet-guidelines.md`, `guides/sign-data.md`. Rewritten |
| [aptos-labs/wallet-standard](https://github.com/aptos-labs/wallet-standard) / [MystenLabs/ts-sdks](https://github.com/MystenLabs/ts-sdks) | `415c1b74` / `d579f39e` | Apache-2.0 | Aptos `signMessage`/`signIn` types and security remark; Sui wallet-standard feature list. Rewritten |
| EIP-5792/7702 (Final), ERC-7677/7715/7730 (Draft), MetaMask MIP-3, eth-infinitism EntryPoint releases, Solana Actions and durable-nonce docs, Telegram Mini App docs, Reown Verify docs, Unisat / Xverse `signPsbt` docs, BIP-174/322, Bitcoin Core PR #35977 | — | Public standards and vendor docs | Referenced by name/number; vendor docs paraphrased |
| [SEAL Security Frameworks](https://frameworks.securityalliance.org/) (security-alliance/frameworks) | `0c3ca483` | CC-BY-SA-4.0 | **Link only**: "Verifying EIP-7702", "Web3 supply-chain threats" |
| [OWASP MASVS](https://github.com/OWASP/masvs) | — | CC-BY-SA-4.0 | **Link only**, control IDs referenced by name |
| Papers and research notes: WalletRadar arXiv:2405.04332; "Five Attacks on x402" arXiv:2605.11781; CSA x402 research note (2026-10); Zellic "You're Probably Using WebViews Wrong" (2025-08) | — | Paper / blog | **Link only**; findings paraphrased, nothing copied |
| [slowmist/Knowledge-Base](https://github.com/slowmist/Knowledge-Base) | — | No license | **Link only**, not rewritten into the pack |
| [MetaMask/eth-phishing-detect](https://github.com/MetaMask/eth-phishing-detect) | — | NOASSERTION | **Link only**, not rewritten into the pack |

Rewriting principle: every item was rewritten by the pack author in their own words; no large blocks of upstream text were pasted; attribution for Apache-2.0 sources is retained here as that license requires.

**NOTICE (Apache-2.0 attribution)**: parts of this pack are adapted from stellar/stellar-dev-skill (commit 313832e9, Stellar Development Foundation), mukul975/Anthropic-Cybersecurity-Skills (commit 54a79883), coinbase/x402 (https://github.com/coinbase/x402 , commit 0e6e8c55; its NOTICE reads "Copyright 2026 x402 Foundation"), ton-blockchain/ton-connect (https://github.com/ton-blockchain/ton-connect , commit 5656a962, Copyright 2022 tonkeeper), aptos-labs/wallet-standard (https://github.com/aptos-labs/wallet-standard , commit 415c1b74, Copyright 2023 Aptos Foundation) and MystenLabs/ts-sdks (https://github.com/MystenLabs/ts-sdks , commit d579f39e, `packages/wallet-standard`, Mysten Labs), licensed under the Apache License 2.0. Changes: rewritten in our own words into WAL-numbered checklist items with added audit perspectives. Full text: https://www.apache.org/licenses/LICENSE-2.0 . MIT sources (affaan-m/ECC, cloudflare/security-audit-skill, pashov/skills, multiversx/mx-ai-skills © 2026 MultiversX) are credited in the table above and in [THIRD_PARTY_NOTICES.md](../../../THIRD_PARTY_NOTICES.md). `refs/incidents.md` now gives a date and a public source for every row; `refs/signing-standards.md` states which entries were checked against the primary text (2026-11-17) and which were not.

## Required audit tools

Same as `sec-web`; three are mandatory:

| Tool | Purpose | macOS | Linux |
|---|---|---|---|
| semgrep | Frontend/backend static scanning (XSS, dangerous APIs, hardcoded secrets) | `brew install semgrep` | `pipx install semgrep` |
| gitleaks | Private keys/mnemonics/API keys in source, git history and build artifacts | `brew install gitleaks` | Download the binary from [GitHub Releases](https://github.com/gitleaks/gitleaks/releases) |
| osv-scanner | Known vulnerabilities and known malicious packages (`MAL-` advisories) in npm and other dependencies | `brew install osv-scanner` | `go install github.com/google/osv-scanner/v2/cmd/osv-scanner@latest` |

```bash
semgrep scan --config p/javascript --config p/typescript --config p/react --config p/secrets
gitleaks git -v .                       # includes history
gitleaks dir -v .next/static            # build artifacts (same for dist/, build/) -- checks WAL-13
osv-scanner scan source -r .            # lockfiles; watch for the MAL- prefix
```

**Wallet-specific additions**
- gitleaks default rules cover "bare 64-hex private keys" and BIP39 mnemonics poorly; add custom rules in the project (`.gitleaks.toml`):
  ```toml
  [extend]
  useDefault = true
  [[rules]]
  id = "evm-private-key"
  regex = '''(?i)(priv(ate)?[_-]?key|secret|signer|mnemonic|seed)[\w-]*["'\s:=]{1,5}(0x)?[0-9a-f]{64}\b'''
  [[rules]]
  id = "bip39-mnemonic-12plus"
  regex = '''(?i)(mnemonic|seed|phrase)[\w-]*["'\s:=]{1,5}["']?([a-z]{3,8}\s){11,23}[a-z]{3,8}'''
  ```
  After a hit, manually exclude transaction hashes and test vectors; report Hardhat/Anvil default mnemonics appearing in production config under WAL-12.
- npm install-script review: `npm query ':attr(scripts, [postinstall])'` (npm >= 8.16). Optional [guarddog](https://github.com/DataDog/guarddog): `guarddog npm verify package.json` (malicious-package heuristics).
- To verify Safe multisig transactions (WAL-55), compute `safeTxHash` independently with a community tool (e.g. pcaversaccio/safe-tx-hashes-util; named from memory, evaluate it yourself before use).
- Out-of-repo configuration (DNS/registrar, KMS key policy, Safe modules/guards, RPC provider allowlist, webhook signing secrets) cannot be scanned by tools; list it as "pending client confirmation" in the audit.

## Known limitations
- Uneven multi-chain coverage: EVM is the most detailed; Solana, Bitcoin, TON, Telegram and Sui/Aptos signing have dedicated items (WAL-70–77) but fewer than EVM; Stellar is covered by WAL-22/46; chain SDK API names change across versions (e.g. Stellar Wallets Kit v2 moving to JSR, wagmi v2/v3 differences), so check code examples against the project's actual versions.
- Some signing-standard constants (Permit2 address, SEP-53 prefix) were not re-checked verbatim; `refs/signing-standards.md` lists what was checked.
- Incident amounts are as reported by the cited sources; several root causes (Atomic Wallet, Web3Auth/Keplr, early x402 advisories) are not public.
- Draft standards (ERC-7715, ERC-7730, ERC-7677) and x402 change quickly; re-check method names and versions against the spec before citing.
- Many risks live outside the repo (domains, hosting accounts, KMS policies, Safe settings, signer devices); reading code alone can only yield "needs-verification".
- semgrep community rules do not understand wallet semantics (blind signing, approval display, deposit confirmation depth); groups B/C/D rely mainly on manual/AI reasoning.
