# sec-wallet-dapp

Security knowledge pack for wallets, DApp frontends and Web3 backends (ID prefix `WAL-`). The AI loads it when writing wallet apps, wallet-connected frontends, signing/login flows, and relayer/indexer/deposit-withdrawal/key-custody services; during an audit it checks from four perspectives.

**Coverage** (55 items, WAL-01 to WAL-55)
- Keys and mnemonics: entropy, client/mobile/backend storage, memory, logs and telemetry, clipboard, screenshots, backup export, hot-wallet limits, rotation, test keys committed to the repo, private keys in frontend env, extension/embedded wallet message boundaries (WAL-01–14)
- Signing and authorization: blind signing, EIP-712 domain, `eth_sign`, Permit/Permit2, unlimited approvals, SIWE, Solana signIn, Stellar SEP-10/45/53, TON Connect proof, cross-chain replay, backend signature verification, ERC-1271/6492, request origin and WalletConnect (WAL-15–27)
- DApp frontend: wallet state and network, parameter tampering, simulation, untrusted contract addresses, RPC trust and keys, dependency poisoning, CSP/SRI, DNS/hosting, clickjacking, XSS, address poisoning/ENS, IPFS hosting (WAL-28–41)
- Backend: relayer, gas sponsorship, nonce races, confirmation depth and reorgs, memo/tag, fake-token deposits, withdrawal risk controls, webhooks, prices, signing service (WAL-42–51)
- Account abstraction: ERC-4337 accounts and paymasters, session keys, EIP-7702, Safe modules/guards/delegatecall (WAL-52–55)
- `refs/signing-standards.md`: EIP-191/712/2612/Permit2/4361/1271/6492/4337/7702, SEP-10/45/53, TON Connect proof, Solana signMessage/signIn, brief notes on Sui/Aptos
- `refs/incidents.md`: Ledger Connect Kit, BadgerDAO, Atomic Wallet, Slope, Bybit/Safe, Radiant, address poisoning, Profanity, Milk Sad, Curve/Galxe DNS, Permit phishing

**Not covered**
- Contract internals (contract side of signature replay, permit implementation, oracles) → `sec-web3-common`, `sec-web3-evm`, `sec-web3-soroban`, etc.; this pack only references them.
- General Web (XSS, CSRF, JWT, dependency-scanning details) → `sec-web`.
- Native mobile (jailbreak detection, certificate pinning, IPC) → `sec-mobile`.
- Cryptographic correctness of MPC/TSS protocols themselves, hardware wallet firmware, exchange compliance (KYC/AML, Travel Rule).

## Upstream sources

| Source | commit | License | Parts used |
|---|---|---|---|
| [stellar/stellar-dev-skill](https://github.com/stellar/stellar-dev-skill) | `313832e9` | Apache-2.0 | `skills/smart-contracts/security.md` "Client-side" checklist (network passphrase, simulation, display, contract address verification); `skills/dapp/SKILL.md` (wallet connection, Transaction UX Checklist, network mismatch); `skills/dapp/smart-accounts.md` (passkey smart accounts, relayer sponsorship); `skills/standards/SKILL.md` (SEP index). Rewritten |
| [affaan-m/ECC](https://github.com/affaan-m/ECC) | `b38be6a7` | MIT | `skills/security-review/SKILL.md` "Blockchain Security (Solana)" (wallet signature verification, transaction verification, no blind signing); `skills/llm-trading-agent-security/SKILL.md` (limits, simulate before sending, wallet isolation); `skills/agent-payment-x402/SKILL.md` (spending policy set by the orchestrator). Rewritten, with added requirements upstream does not cover such as nonce/domain |
| [cloudflare/security-audit-skill](https://github.com/cloudflare/security-audit-skill) | `c1c8a8c1` | MIT | `skills/security-audit/CLIENT-SIDE.md` (postMessage, browser storage, extension trust); `SUPPLY-CHAIN-AND-RELEASE.md` (release authorization, root of trust); `CLOUD-AND-DEPLOYMENT.md` (workload identity / IAM). Rewritten |
| [mukul975/Anthropic-Cybersecurity-Skills](https://github.com/mukul975/Anthropic-Cybersecurity-Skills) | `54a79883` | Apache-2.0 | `skills/detecting-malicious-npm-packages` (install scripts, obfuscation, typosquatting heuristics, guarddog); `skills/implementing-secrets-management-with-vault` (centralized custody approach). Rewritten |
| [pashov/skills](https://github.com/pashov/skills) | `eacfc09b` | MIT | `x-ray/references/threats.md` (residual approvals on deprecated contracts). Rewritten |
| EIP-155/191/712/1271/2612/4337/4361/6492/7201/7702, ERC-7562, ERC-2771, EIP-1193, EIP-55, ENSIP-15, BIP-39, SEP-10/29/45/53, TON Connect, Solana Wallet Standard, Permit2 docs, WalletConnect Verify docs, OWASP MASVS / Cheat Sheets, CWE | — | Public standards (OWASP is CC-BY-SA, referenced by name only) | Referenced by name/number |
| [slowmist/Knowledge-Base](https://github.com/slowmist/Knowledge-Base) | — | No license | **Link only**, not rewritten into the pack |
| [MetaMask/eth-phishing-detect](https://github.com/MetaMask/eth-phishing-detect) | — | NOASSERTION | **Link only**, not rewritten into the pack |

Rewriting principle: every item was rewritten by the pack author in their own words; no large blocks of upstream text were pasted; attribution for Apache-2.0 sources is retained here as that license requires. Incident details and field constants in `refs/incidents.md` and `refs/signing-standards.md` were compiled from the author's memory, and the file headers note that they need verification.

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
- Uneven multi-chain coverage: EVM is the most detailed, Solana/Stellar/TON medium, Sui/Aptos only briefly in refs; chain SDK API names change across versions (e.g. Stellar Wallets Kit v2 moving to JSR, wagmi v2/v3 differences), so check code examples against the project's actual versions.
- Signing-standard fields and constants (Permit2 address, ton_proof prefix, SEP-53 prefix) were compiled from memory and are flagged in refs as needing verification against the original text.
- Incident amounts and root causes were written from memory and serve only as a lessons index.
- Many risks live outside the repo (domains, hosting accounts, KMS policies, Safe settings, signer devices); reading code alone can only yield "needs-verification".
- semgrep community rules do not understand wallet semantics (blind signing, approval display, deposit confirmation depth); groups B/C/D rely mainly on manual/AI reasoning.
