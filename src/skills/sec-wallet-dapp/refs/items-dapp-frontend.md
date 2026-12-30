# sec-wallet-dapp items: dApp frontend

Part of [sec-wallet-dapp](../SKILL.md). Its "Read first" section applies to every item here.

### WAL-28 Trusting cached wallet account and chain state · default P1
- **What to look for**: `address`/`chainId` recorded at connect time and never updated; no listener for `accountsChanged`/`chainChanged`; the current chain is not re-read before sending; the `address` returned by the wallet used directly as backend identity (no SIWE).
- **How to confirm**: after connecting, switch account or network in the wallet, then click "Submit".
- **False positives**: wagmi `useAccount`/`useChainId` reactive state, with a `switchChain` check before sending.
- **Fix**:
  ```ts
  const { chainId } = getAccount(config);
  if (chainId !== TARGET.id) await switchChain(config, { chainId: TARGET.id });
  await writeContract(config, { ...req, chainId: TARGET.id }); // wagmi asserts the chain matches
  ```
- **Source**: EIP-1193; stellar/stellar-dev-skill@313832e9 skills/dapp/SKILL.md (network mismatch handling)

### WAL-29 Missing network switching and per-chain address mapping · default P1
- **What to look for**: `ADDRESSES[chainId] ?? ADDRESSES[1]` falls back to a default chain; L2/testnet addresses mixed up; the same contract address on another chain may have been deployed by someone else (CREATE addresses are predictable).
- **How to confirm**: switch to an unsupported chain and see whether the DApp still allows sending.
- **False positives**: interaction is disabled outright on unsupported chains.
- **Fix**: `const addr = ADDRESSES[chainId]; if (!addr) throw new UnsupportedChain()`; type the address table `as const`.
- **Source**: EIP-155; compiled by this pack

### WAL-30 Transaction parameters decided only by the frontend and tamperable · default P1
- **What to look for**: `amount`/`recipient`/`slippage`/`minOut`/`deadline` read from URL query, `localStorage`, postMessage; the backend builds a transaction (e.g. a swap routing API returns calldata) and the frontend sends it to the wallet without checking `to`/`value`/`minOut`; conversely, the backend blindly signs parameters submitted by the frontend.
- **How to confirm**: change URL parameters or intercept the routing API response and inspect the final signing request.
- **False positives**: the wallet simulates and displays, and key fields come from hardcoded values.
- **Fix**: the frontend decodes backend-returned calldata and asserts `to ∈ allowlist`, `recipient === account`, `minOut >= quote*(1-slippageMax)`; hardcode a slippage cap (e.g. <= 5%).
- **Source**: W3-33/34; WEB-48

### WAL-31 No simulation and no asset-change display before sending · default P2
- **What to look for**: direct `writeContract`/`sendTransaction` without `simulateContract`; Solana without `simulateTransaction`; Stellar/Soroban submitted without simulating first; no readable error on failure.
- **How to confirm**: inspect the call chain before submission.
- **False positives**: the wallet already simulates (the DApp should still validate key outputs itself).
- **Fix**: `const { request } = await simulateContract(config, args); await writeContract(config, request);`; show the expected received amount and approval changes.
- **Source**: stellar/stellar-dev-skill@313832e9 security.md "Client-side" (simulated before submission); affaan-m/ECC@b38be6a7 llm-trading-agent-security (simulate before sending)

### WAL-32 Contract addresses / token lists / routing config from untrusted sources · default P0
- **What to look for**: `?contract=0x…`, `?spender=`, `?router=`; contract addresses editable in a CMS/admin panel; unsigned remote token lists; a `spender` returned by an API used directly in `approve`.
- **Also check**: wallet SDKs and signer iframes that let a query parameter or `postMessage` field choose the environment (production / staging / development) or the API base URL, which can point the signer at weaker checks or attacker-controlled config; fix the environment at build time per origin. Source: Halborn Crossmint Non-Custodial Signer (2025-10) HAL-02 https://www.halborn.com/audits/crossmint/non-custodial-signer-solution-d1f847
- **How to confirm**: modify parameters/CMS fields and see whether the approval target changes.
- **False positives**: display-only, with interaction addresses coming from code constants.
- **Fix**: make interaction addresses per-chainId constants in code, changed only through code review; use remote lists only for display and intersect them with the allowlist.
- **Source**: W3-43 (same issue on the contract side); stellar/stellar-dev-skill@313832e9 security.md (contract addresses verified against known deployments)

### WAL-33 Security decisions based on a single trusted RPC · default P2 (P0 when backend crediting depends on it, see WAL-45/47)
- **What to look for**: users may set a custom RPC and its results drive "safe" displays; the backend credits deposits based on a free public RPC; simulation, balances and allowances come from one provider only; the `chainId` returned by the RPC is not checked.
- **Also check**: a crediting or withdrawal backend running its own node inherits that client's bugs: pin the version and track advisories (a stale geth followed the minority chain at block 13107518, CVE-2021-39137); never expose `--http`, `--graphql`, `--ws` or admin namespaces to untrusted networks (CVE-2023-42319, CVE-2024-32972); give withdrawal broadcast a second path and rebroadcast, since peers can purge the txpool (CVE-2022-23328); cross-check finalized block hashes with a second client or provider before large credits. Source: GHSA-9856-9gg9-qcmq https://github.com/advisories/GHSA-9856-9gg9-qcmq ; GHSA-v9jh-j8px-98vq https://github.com/advisories/GHSA-v9jh-j8px-98vq ; GHSA-4xc9-8hmq-j652 https://github.com/advisories/GHSA-4xc9-8hmq-j652 ; GHSA-vmf7-hmh6-vv57 https://github.com/advisories/GHSA-vmf7-hmh6-vv57
- **How to confirm**: tamper with RPC responses through a proxy and observe UI/backend behavior.
- **False positives**: display-only with a clear notice.
- **Fix**: base security decisions on a self-hosted node or cross-check across multiple providers; check `eth_chainId`/genesis at startup; backend RPC over TLS without trusting HTTP redirects.
- **Source**: compiled by this pack; cloudflare/security-audit-skill@c1c8a8c1 SUPPLY-CHAIN-AND-RELEASE.md (root-of-trust approach)

### WAL-34 RPC / indexing API keys exposed in the frontend · default P2 (P1 when an exposed bundler or paymaster key can spend the sponsorship balance or uncapped paid usage)
- **What to look for**: paid Alchemy/Infura/Helius/QuickNode keys in `NEXT_PUBLIC_*` with no origin domain, contract or method allowlist; the exposed key is a write/admin key (e.g. a webhook management token).
- **Also check**: bundler and paymaster keys (e.g. a Pimlico or Alchemy AA key built into the client RPC URL) can draw on the project's sponsorship balance or paid usage; rate P1 when an exposed key spends money with no per-origin or spend cap, P2 when it only consumes a rate-limited quota. Source: Trail of Bits Gemini Smart Wallet (2025-08) TOB-GSW-4 https://github.com/trailofbits/publications/blob/master/reviews/2025-08-gemini-smartwallet-securityreview.pdf
- **How to confirm**: inspect the bundle; send requests with the key from another domain.
- **False positives**: the provider has a domain allowlist + quota set.
- **Fix**: set an allowlist and quota on frontend keys; route sensitive/paid calls through a rate-limited backend proxy; keep management tokens server-side only.
- **Source**: [WEB-33](../../sec-web/SKILL.md), WEB-54

### WAL-35 Frontend dependency supply chain (poisoned wallet libraries) · default P1 (P0 when a known malicious version is in the lockfile)
- **What to look for**: wallet connection libraries (wallet SDK, connect kit, web3modal, etc.) with `^`/`latest` version ranges; `@latest` loaded dynamically from a CDN at runtime (the cause of the Ledger connect-kit incident); no lockfile or CI uses `npm install`; dependencies with `postinstall` that can reach build-machine secrets.
- **Also check**: transitive utility packages, not only wallet SDKs: the 2025-09 chalk/debug hijack (chalk 5.6.1, debug 4.4.2, ansi-styles 6.2.2 and others; MAL-2025-46969, GHSA-4x49-vf9v-38px) shipped a browser payload that wrapped `window.ethereum.request`, `fetch` and XHR and swapped recipients for look-alike addresses, so any bundle built during the window is suspect; `@solana/web3.js` 1.95.6–1.95.7 (GHSA-jcxm-7wvp-g6p5, CVE-2024-54134, fixed 1.95.8) exfiltrated secret keys from backends and bots that load keys in the same process. Check lockfiles and build dates against both; dApps should keep the EIP-6963-selected provider reference rather than re-reading `window.ethereum` (WAL-59).
- **How to confirm**: `osv-scanner scan source -r .` (reports `MAL-` malicious-package advisories); `npm query ':attr(scripts, [postinstall])'`; search for dynamic `import()` of `cdn.jsdelivr|unpkg`.
- **False positives**: exact versions + lockfile + reviewed upgrades.
- **Fix**: pin wallet-related dependencies exactly and review the diff on upgrade; CI `npm ci --ignore-scripts` (allowlist when necessary); forbid loading remote scripts at runtime; monitor build artifact hashes.
- **Source**: WEB-55; mukul975/Anthropic-Cybersecurity-Skills@54a79883 detecting-malicious-npm-packages (install-script and obfuscation heuristics); Ledger connect-kit incident in [incidents](incidents.md)

### WAL-36 Third-party scripts, missing CSP and SRI · default P1
- **What to look for**: the DApp's main domain loads analytics, support chat, A/B or tag-manager scripts (tampering with any one can replace transaction parameters); no CSP or `script-src *`/`'unsafe-inline'`; CDN scripts without `integrity`; unrestricted `connect-src`, letting injected scripts exfiltrate data.
- **How to confirm**: inspect response headers and the `<script>` list.
- **False positives**: third-party scripts isolated in an iframe on a different origin.
- **Fix**:
  ```
  Content-Security-Policy: default-src 'self'; script-src 'self'; connect-src 'self' https://rpc.example.com wss://relay.walletconnect.org; frame-ancestors 'none'
  ```
  (Take WalletConnect and other domains from the official docs.) Add `integrity` + `crossorigin` to static third-party scripts.
- **Source**: WEB-31; W3C SRI; BadgerDAO incident in [incidents](incidents.md)

### WAL-37 Domain / DNS / hosting account hijacking · default P1
- **What to look for**: no registrar lock and 2FA at the registrar; DNS hosting and Vercel/Cloudflare/S3 accounts without 2FA or shared; no DNSSEC/CAA; no integrity monitoring of the live bundle; CI deploy tokens with excessive permissions.
- **How to confirm**: mostly outside the repo; mark as "needs-verification" in the audit and list what the client must confirm.
- **False positives**: none.
- **Fix**: registrar lock + hardware 2FA; least-privilege deploy tokens; monitoring that alerts when live JS hashes differ from build artifacts; prepare an announcement channel for domain compromise.
- **Source**: cloudflare/security-audit-skill@c1c8a8c1 SUPPLY-CHAIN-AND-RELEASE.md (release authorization); Curve/Galxe DNS incidents in [incidents](incidents.md)

### WAL-38 Clickjacking · default P2
- **What to look for**: the DApp can be embedded in an iframe by any site, luring clicks on "approve/sign" buttons.
- **Also check**: web and popup wallets (passkey or smart wallets opened by an SDK): the wallet's own approval page must refuse framing (`frame-ancestors 'none'`) and the SDK must open it only as a popup or tab, never in an iframe on the dApp page; otherwise the dApp overlays the real signing prompt and the separate-window false positive above does not apply; rate P1. Source: Trail of Bits Gemini Smart Wallet (2025-08) TOB-GSW-9 https://github.com/trailofbits/publications/blob/master/reviews/2025-08-gemini-smartwallet-securityreview.pdf ; Halborn Crossmint Non-Custodial Signer (2025-10) HAL-03 https://www.halborn.com/audits/crossmint/non-custodial-signer-solution-d1f847
- **How to confirm**: response headers lack `frame-ancestors`/`X-Frame-Options`.
- **False positives**: wallet signing pop-ups are separate windows, so clickjacking alone rarely completes a signature (hence default P2).
- **Fix**: `frame-ancestors 'none'`; when the DApp must be embedded (e.g. as a Safe App), allowlist the specific origins.
- **Source**: OWASP Clickjacking Defense Cheat Sheet (referenced only)

### WAL-39 XSS in a DApp equals wallet theft · default P0
- **What to look for**: token names/symbols, NFT metadata, ENS text records, user profiles or on-chain messages rendered with `dangerouslySetInnerHTML`/`v-html`/markdown without sanitization; NFT `image`/`animation_url` allows `javascript:` or inline SVG scripts.
- **Also check**: the same payloads rendered inside a wallet (extension popup, in-app browser, NFT gallery) run with wallet privileges; rate those under WAL-61 at P0. Every origin users or wallets trust for signing is in scope (connect or bridge pages, Verify/attestation services, popup hosts, documentation subdomains, old SDK versions still served under versioned paths such as `/connect/v5/`); XSS there passes origin checks and domain verification, so rate it like dApp XSS and remove unsupported versions. Source: Trezor Connect legacy XSS https://trezor.io/vulnerability/xss-in-trezor-connect-legacy-versions ; CertiK WalletConnect Verify XSS https://www.certik.com/blog/uncovering-and-resolving-a-cross-site-scripting-attack-in-a-popular-wallet
- **How to confirm**: deploy a token or NFT named `<img src=x onerror=…>` and see how the DApp renders it.
- **False positives**: interpolation escaped by the framework by default.
- **Fix**: treat on-chain/metadata content as untrusted input: render as plain text, DOMPurify, load SVG via `<img>`, allowlist URL schemes; treat XSS as P0 by default (it can directly trigger `eth_sendTransaction`/permit).
- **Source**: [WEB-29/30](../../sec-web/SKILL.md)

### WAL-40 Address display, address poisoning and ENS/homoglyph spoofing · default P1
- **What to look for**: only the first and last 4 characters shown as `0x1234…abcd`; one-click address copy from transaction history (poisoned addresses mixed in); zero-value/fake-token transfer records not filtered; checksum not verified; ENS resolved forward only and not normalized (ENSIP-15), allowing homoglyphs; Solana/Stellar/TON address formats not validated (TON bounceable/non-bounceable, Stellar muxed).
- **Also check**: wallet history lists that show zero-value `transferFrom` or dust transfers from look-alike addresses and let the user copy from them; the 2025-12 $50M USDT loss came from copying such a planted address (https://cointelegraph.com/news/address-poisoning-copy-paste-mistake-50m-usdt-loss). Wallet-side rendering of token metadata is in WAL-61.
- **How to confirm**: send the wallet a zero-value transfer from an address with the same prefix and suffix and check history and the address book.
- **False positives**: none.
- **Fix**: `isAddress(a, { strict: true })` + `getAddress`; show a longer middle segment or the full address; hide zero-value/non-allowlisted token transfers in history; resolve ENS names after `normalize()` and show the name only when reverse resolution matches; warn on the first transfer to a new address.
- **Source**: ENSIP-15; EIP-55; address poisoning incident in [incidents](incidents.md)

### WAL-41 IPFS / ENS-hosted frontends · default P2
- **What to look for**: access through path-style gateways (`gateway/ipfs/<cid>`), where multiple DApps share one origin's storage and permissions; ENS `contenthash` controlled by a single EOA; the frontend loads scripts at runtime from mutable IPNS/gateways.
- **How to confirm**: check the recommended access URL and the owner of the ENS record.
- **False positives**: subdomain gateways (`<cid>.ipfs.<gw>`) or access via a local node.
- **Fix**: use subdomain gateways or your own domain; ENS name and resolver controlled by a multisig; publish CIDs for users to verify.
- **Source**: IPFS docs (subdomain gateway / origin isolation); compiled by this pack

---
