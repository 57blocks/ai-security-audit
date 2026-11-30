# dApp frontends and domains

Items `HDAPP-01`…`HDAPP-26`. Format: [index.md](index.md). Default levels follow [prioritization.md](prioritization.md).

### HDAPP-01 Enable registry lock and registrar lock on core domains; use a registrar that supports registry lock · default Must
- **Tags**: `dapp-frontend`, `public-web`
- **Do**: Set clientTransferProhibited/clientUpdateProhibited/clientDeleteProhibited on the main domain, and request a registry lock such as serverUpdateProhibited from the registry (Verisign provides it for .com/.net; unlocking requires out-of-band manual verification through the registrar). Choose an enterprise registrar that supports registry lock (such as MarkMonitor, CSC, or Cloudflare Registrar Enterprise), not a retail-only registrar.
- **Breaks**: Stops DNS hijacks where a stolen or socially engineered registrar account changes NS records or transfers the domain.
- **Applies when**: All dApp frontends
- **AWS**: Enable transfer lock in Route 53 Domains (Route 53 does not offer registry lock; use a registrar that supports registry lock for core domains)
- **GCP**: Enable transfer lock in Cloud Domains
- **Alibaba Cloud**: Enable the transfer prohibition lock and update prohibition lock (security lock) on Alibaba Cloud domains
- **Self-hosted**: Enterprise registrars (MarkMonitor/CSC/SafeNames, etc.)
- **Verify**: whois <domain> | grep -i status and confirm it includes clientTransferProhibited plus serverUpdateProhibited/serverTransferProhibited/serverDeleteProhibited; or query the status field via RDAP.
- **Incident**: Curve Finance was DNS-hijacked twice, in 2022 and 2025, because of issues on the registrar iwantmyname's side (about $530K lost in 2022); Balancer was hijacked in September 2023 through social engineering of the registrar EuroDNS (about $238K).
- **Source**: SEAL Frameworks: Infrastructure - Domain and DNS Security (Registrar Security and Registry Locks); ICANN: EPP Status Codes; Verisign Registry Lock

### HDAPP-02 Use a dedicated email, hardware-key MFA, and few people for registrar and DNS accounts · default Must
- **Tags**: `dapp-frontend`, `public-web`, `team`
- **Do**: Bind registrar/DNS accounts to a dedicated company email that does not itself use the protected domain (to avoid a circular dependency), and enable FIDO2 hardware keys. Turn off SMS recovery. Give access to only 2-3 people and enable login and change notifications. Re-check MFA and recovery settings immediately after a registrar migration or acquisition.
- **Breaks**: Stops logins to the registrar account through phishing, SIM swaps, email takeover, or registrar migration flaws.
- **Applies when**: All dApp frontends
- **AWS**: Allow only a dedicated IAM role to modify the Route 53 hosted zone (grant route53:ChangeResourceRecordSets on the zone ARN to that role only) and enforce MFA
- **GCP**: Grant roles/dns.admin on Cloud DNS to only a few principals and enforce 2SV
- **Alibaba Cloud**: Use least-privilege RAM sub-accounts + MFA for Alibaba Cloud DNS
- **Verify**: Log in to the registrar and check the MFA type and recovery email; list accounts with access; use aws iam simulate-principal-policy to check who can ChangeResourceRecordSets.
- **Incident**: July 2024: after Google Domains migrated to Squarespace, MFA did not carry over, and attackers registered accounts first using the email addresses, hijacking domains of projects such as Compound, Celer, and Pendle.
- **Source**: SEAL Frameworks: Infrastructure - Domain and DNS Security; Squarespace domain hijacks 2024 (KrebsOnSecurity)

### HDAPP-03 Continuously monitor DNS records and NS changes, and alert · default Must
- **Tags**: `dapp-frontend`, `public-web`
- **Do**: Resolve NS, A/AAAA, CNAME, MX, and TXT from several locations on a schedule (every few minutes), compare with the expected config in Git, and alert the on-call channel on any drift. Manage DNS config with GitOps (such as OctoDNS/DNSControl/Terraform) and review changes through PRs.
- **Breaks**: Cuts DNS hijack detection time from hours to minutes and limits how long a phishing page is exposed.
- **Applies when**: All dApp frontends
- **AWS**: Alert on Route 53 changes via CloudTrail + EventBridge rules; Route 53 Health Checks
- **GCP**: Cloud DNS audit logs + log-based alerts
- **Alibaba Cloud**: Subscribe to Alibaba Cloud DNS change events in ActionTrail and alert
- **Self-hosted**: OctoDNS / DNSControl / Terraform; external monitoring scripts (compare dig @8.8.8.8 / @1.1.1.1).
- **Verify**: Compare dig +short NS <domain> with the expected value; check that a DNS monitoring job exists and review its alert history; check the repository for dnsconfig.js/octodns config.
- **Incident**: Curve, May 2025: after the DNS hijack, the malicious resolution lasted for hours.
- **Source**: SEAL Frameworks: Infrastructure - Domain and DNS Security (Monitoring, Alerts, and GitOps); SEAL Frameworks: Monitoring

### HDAPP-04 Enable DNSSEC · default Should
- **Tags**: `dapp-frontend`, `public-web`
- **Do**: Turn on DNSSEC signing at the DNS host and publish the DS record at the registrar. Monitor signing and DS status, and rehearse before KSK rotation. DNSSEC does not stop NS changes after a registrar account compromise, so combine it with registry lock.
- **Breaks**: Reduces the risk of DNS cache poisoning or tampered resolution paths sending users to a fake site.
- **Applies when**: All dApp frontends
- **AWS**: Enable Route 53 DNSSEC signing (the KSK uses a KMS asymmetric key in us-east-1)
- **GCP**: Enable DNSSEC on the Cloud DNS managed zone
- **Alibaba Cloud**: Enable DNSSEC in Alibaba Cloud DNS (depending on edition support)
- **Self-hosted**: Cloudflare DNSSEC; DNSViz checks.
- **Verify**: dig +dnssec <domain> returns RRSIG and the ad flag; dig DS <domain> @<TLD NS>; check the chain with dnsviz.net.
- **Source**: SEAL Frameworks: Infrastructure - Domain and DNS Security (DNSSEC, CAA, SMTP DANE and Email Security); RFC 4033 (DNSSEC)

### HDAPP-05 Configure CAA records and bind them to your CA account · default Should
- **Tags**: `dapp-frontend`, `public-web`
- **Do**: Let CAA allow issuance only from the CAs you actually use (issue and issuewild), and bind it to your ACME account with the RFC 8657 accounturi/validationmethods parameters. Add iodef to receive violation reports.
- **Breaks**: Reduces the risk that an attacker who briefly controls DNS or HTTP gets a valid certificate from another CA for MITM or phishing.
- **Applies when**: All dApp frontends
- **AWS**: Add CAA records in Route 53 (ACM uses values such as amazon.com)
- **GCP**: Add CAA records in Cloud DNS (Google Trust Services is pki.goog)
- **Alibaba Cloud**: Add CAA records in Alibaba Cloud DNS
- **Verify**: dig CAA <domain> +short and confirm only CAs in use are listed, with accounturi if the CA supports it.
- **Source**: RFC 8659 (CAA); RFC 8657 (CAA accounturi/validationmethods); SEAL Frameworks: Infrastructure - Domain and DNS Security

### HDAPP-06 Monitor Certificate Transparency (CT) for official and look-alike domains · default Should
- **Tags**: `dapp-frontend`, `public-web`
- **Do**: Subscribe to CT log monitoring and alert immediately on new certificates for the main domain and subdomains. Also monitor certificates for look-alike domains containing brand keywords as an early warning of phishing sites.
- **Breaks**: Detects unauthorized certificate issuance and look-alike phishing sites early after they go live.
- **Applies when**: All dApp frontends
- **Self-hosted**: crt.sh queries, SSLMate Cert Spotter, Facebook Certificate Transparency Monitoring, certstream.
- **Verify**: curl 'https://crt.sh/?q=%25.<domain>&output=json' and spot-check that recent certificates are all known issuances; confirm subscriptions such as Cert Spotter have an alert email configured.
- **Source**: RFC 9162 (Certificate Transparency 2.0); SEAL Frameworks: Monitoring

### HDAPP-07 Give frontend hosting and CDN accounts least privilege; scope and rotate API tokens · default Must
- **Tags**: `dapp-frontend`, `public-web`, `ci`
- **Do**: Enable hardware-key MFA and SSO on accounts such as Vercel/Netlify/Cloudflare. Grant API tokens least privilege on a single zone or project with an expiry, and disable the Global API Key. Audit account members and token lists regularly. Put features that can rewrite responses, such as Cloudflare Workers and page rules, under change approval.
- **Breaks**: Stops the attack chain where a leaked CDN/hosting account or API token injects malicious scripts into the frontend.
- **Applies when**: All dApp frontends
- **AWS**: Allow only CI via OIDC to assume the CloudFront/S3 deploy role; disable long-lived access keys
- **GCP**: Deploy to Cloud CDN/GCS with Workload Identity Federation and no long-lived keys
- **Alibaba Cloud**: Deploy to OSS/CDN with RAM roles + STS temporary credentials
- **Self-hosted**: Scoped Cloudflare API Tokens instead of the Global API Key; Vercel Team SSO.
- **Verify**: List API Tokens and members in the Cloudflare dashboard and confirm no Global API Key is in use; grep -rnE 'CF_API_KEY|CLOUDFLARE_API_KEY|X-Auth-Key' across the repo and CI; aws iam list-access-keys for the deploy user.
- **Incident**: BadgerDAO, December 2021: a Cloudflare account workflow flaw let an API key be stolen; the attacker used Workers to inject a malicious script that tricked users into unlimited approvals, with about $120M lost.
- **Source**: SEAL Frameworks: Infrastructure - Cloud Infrastructure; BadgerDAO front-end attack 2021 (postmortem with Mandiant)

### HDAPP-08 Grant write access on frontend asset buckets only to CI; enable versioning and object change auditing · default Must
- **Tags**: `dapp-frontend`, `object-storage`, `ci`
- **Do**: Allow only the deploy pipeline role to write to the S3/GCS/OSS frontend bucket; developers' personal credentials get no write access. Enable versioning and object lock/retention for rollback and forensics. Enable object-level data event logs and alert on writes not made by the pipeline.
- **Breaks**: Stops the attack chain where a stolen developer laptop or session token is used to rewrite production JS directly.
- **Applies when**: dApp frontends hosted on object storage + CDN
- **AWS**: S3 bucket policy allows s3:PutObject only for the deploy role; enable Versioning and CloudTrail S3 data events + EventBridge alerts on unexpected principals
- **GCP**: GCS IAM grants objectCreator only to the deploy service account; enable Object Versioning and Data Access audit logs
- **Alibaba Cloud**: OSS Bucket Policy restricted to the RAM role; enable versioning and OSS access logs/ActionTrail
- **Verify**: aws s3api get-bucket-policy / get-bucket-versioning; aws cloudtrail get-event-selectors to confirm S3 data events are included; list IAM principals with write access to the bucket.
- **Incident**: Bybit, February 2025: a Safe{Wallet} developer's macOS machine was compromised through social engineering and AWS session tokens were stolen. The attacker rewrote the frontend JS in S3 to tamper only with Bybit cold wallet transactions, with about $1.4-1.5B lost.
- **Source**: Bybit / Safe{Wallet} front-end compromise 2025 (Sygnia, Mandiant); SEAL Frameworks: Infrastructure - Cloud Infrastructure

### HDAPP-09 Deploy a strict CSP: no inline/eval, and restrict connect-src · default Must
- **Tags**: `dapp-frontend`, `public-web`
- **Do**: Use a nonce- or hash-based script-src (strict-dynamic) and disable 'unsafe-inline'/'unsafe-eval'. Allow connect-src only to your own APIs, RPC proxy, and the WalletConnect relay, and set frame-ancestors 'none' against clickjacking. Run in Report-Only first, then enforce, and configure report-to to collect violations.
- **Breaks**: Limits injected scripts' ability to load a remote drainer or exfiltrate data to attacker servers.
- **Applies when**: All dApp frontends
- **AWS**: Set CSP and other security headers with a CloudFront Response Headers Policy
- **GCP**: Cloud Load Balancing custom response headers / Firebase Hosting headers
- **Alibaba Cloud**: CDN custom HTTP response headers
- **Self-hosted**: Cloudflare Transform Rules; Next.js middleware injecting nonces.
- **Verify**: curl -sI https://<domain> | grep -i content-security-policy and check there is no unsafe-inline/unsafe-eval and no wildcard in connect-src; check with Google CSP Evaluator.
- **Source**: OWASP Content Security Policy Cheat Sheet; W3C Content Security Policy Level 3; OWASP HTTP Headers Cheat Sheet

### HDAPP-10 Self-host third-party scripts or add SRI; never load latest versions from a CDN · default Must
- **Tags**: `dapp-frontend`, `public-web`
- **Do**: Bundle wallet connection, analytics, and similar libraries from npm with pinned versions instead of loading them from a CDN at runtime. Add integrity and crossorigin attributes and pin exact versions for any script that must stay external. After the build, check with a script that every external script/link has SRI.
- **Breaks**: Stops the attack chain where a poisoned upstream CDN package reaches every dApp without a redeploy.
- **Applies when**: All dApp frontends
- **Self-hosted**: webpack-subresource-integrity; a custom post-build check script.
- **Verify**: grep -rnE '<script[^>]+src=.https?://' dist/ build/ and check every match has integrity; grep -rnE '@latest|unpkg.com|cdn.jsdelivr.net' in source.
- **Incident**: Ledger Connect Kit 2023 loaded the latest version dynamically from a CDN, so dApps could not pin a version. Lottie Player, October 2024: versions 2.0.5-2.0.7 were injected with a wallet drainer, and sites referencing it from a CDN without a pinned version were hit automatically.
- **Source**: W3C Subresource Integrity; Ledger Connect Kit incident 2023; LottieFiles lottie-player compromise 2024

### HDAPP-11 Minimize third-party scripts on transaction pages (analytics, support, chat, A/B testing) · default Should
- **Tags**: `dapp-frontend`, `public-web`
- **Do**: Inventory and remove unnecessary third-party scripts. Load required support/analytics widgets only on marketing pages, not on the app subdomain where wallets connect and sign. Otherwise isolate them in a sandboxed iframe with no access to window.ethereum or the page DOM.
- **Breaks**: Reduces the number of third parties that can run code on signing pages, and lowers the chance that one compromised vendor reaches user assets.
- **Applies when**: All dApp frontends
- **Self-hosted**: Separate domains for the marketing site and the app (such as www and app subdomains); iframe sandbox.
- **Verify**: Open DevTools Network on app pages and count third-party domains; grep -rnE 'gtag|intercom|crisp|hotjar|segment|tawk|zendesk' src/.
- **Source**: OWASP Third Party JavaScript Management Cheat Sheet; SEAL Frameworks: Supply Chain

### HDAPP-12 Lock frontend dependencies, add a cooldown, and detect poisoning · default Must
- **Tags**: `dapp-frontend`, `ci`
- **Do**: Enforce lockfile installs in CI. Wait a cooldown (such as 7 days) before upgrading to newly published versions. Add Socket/OSV scanning and npm audit signatures. Follow security advisories for key Web3 dependencies (ethers/viem/wagmi/@solana/web3.js/WalletConnect), and require human review of Dependabot auto-upgrades.
- **Breaks**: Reduces the risk that a poisoned dependency version enters the build and steals keys or replaces addresses in users' browsers.
- **Applies when**: All dApp frontends
- **AWS**: CodeArtifact proxy with approval of upstream packages
- **GCP**: Artifact Registry remote repository + vulnerability scanning
- **Alibaba Cloud**: Alibaba Cloud DevOps (Yunxiao) Packages proxy repository
- **Self-hosted**: Socket, osv-scanner, Renovate minimumReleaseAge, pnpm minimumReleaseAge.
- **Verify**: Check that CI uses npm ci or --frozen-lockfile; run osv-scanner -r . and npm audit signatures; grep renovate.json for minimumReleaseAge.
- **Incident**: @solana/web3.js, December 2024: versions 1.95.6/1.95.7 were injected with a backdoor that exfiltrated private keys (CVE-2024-54134), affecting dApps and bots that handle private keys directly.
- **Source**: @solana/web3.js compromise 2024 (CVE-2024-54134, GHSA-jcxm-7wvp-g6p5); npm chalk/debug compromise 2025; SEAL Frameworks: Supply Chain

### HDAPP-13 Make builds reproducible and publish artifact hashes and build provenance · default Should
- **Tags**: `dapp-frontend`, `external-audit`, `ci`
- **Do**: Pin Node and package manager versions so artifacts can be reproduced from a tag. For each release, publish the sha256 of index.html and the JS bundles, the IPFS CID, and SLSA provenance in the GitHub Release. The deploy pipeline deploys only artifacts with signed provenance.
- **Breaks**: Lets outsiders detect, by comparison, any artifact tampering that bypasses CI.
- **Applies when**: dApp frontends that need external audit or have high TVL
- **AWS**: CodeBuild with pinned images + AWS Signer artifact signing
- **GCP**: Cloud Build SLSA provenance
- **Alibaba Cloud**: Alibaba Cloud DevOps (Yunxiao) pipelines with pinned images and recorded artifact digests
- **Self-hosted**: GitHub actions/attest-build-provenance, Sigstore cosign.
- **Verify**: Check out the tag locally, build, and compare sha256 with production assets; gh attestation verify <artifact> --repo <org/repo>.
- **Incident**: Projects such as Uniswap Interface publish the IPFS CID in GitHub Releases so users can verify it.
- **Source**: SLSA v1.0; Reproducible Builds project

### HDAPP-14 Monitor production frontend integrity by comparing asset hashes on a schedule · default Must
- **Tags**: `dapp-frontend`, `public-web`
- **Do**: Fetch index.html and every JS/CSS file it references from several external locations on a schedule, hash them, and compare with the current release record; alert on any mismatch. Monitor the Service Worker script separately. CSP violation reports can serve as an extra tampering signal.
- **Breaks**: Cuts the time to detect injected frontend code from a post-incident review to minutes.
- **Applies when**: All dApp frontends
- **AWS**: CloudWatch Synthetics canary that fetches and compares hashes
- **GCP**: Cloud Monitoring Synthetic Monitoring
- **Alibaba Cloud**: CloudMonitor site monitoring + Function Compute comparison
- **Self-hosted**: Custom cron + curl + sha256sum; CSP reporting platforms such as Report URI.
- **Verify**: Check that an integrity monitoring job, an alert channel, and recent run records exist; manually curl the production bundle and compare with the release manifest hash.
- **Incident**: BadgerDAO: the malicious script was injected intermittently from November 10, 2021 without being detected. Bybit 2025: the tampered JS was swapped back to a clean version after the attack to hide traces.
- **Source**: Bybit / Safe{Wallet} front-end compromise 2025; BadgerDAO front-end attack 2021; SEAL Frameworks: Monitoring

### HDAPP-15 For IPFS/ENS hosting, announce CIDs and lock ENS management rights · default Nice
- **Tags**: `dapp-frontend`, `evm`, `onchain-admin`
- **Do**: Pin each release to several pinning services and announce the CID on official channels. Control ENS contenthash updates with a multisig (the ENS name owner/manager is the multisig) and monitor changes. Guide users to access via ENS plus gateways such as eth.limo, or to verify the CID with a local IPFS node.
- **Breaks**: Gives users a verifiable fallback entry when DNS/CDN is hijacked, and prevents a single private key from changing where ENS points.
- **Applies when**: dApp frontends that offer a decentralized hosted version
- **Self-hosted**: IPFS Kubo, multiple pinning services such as Pinata/Filebase; ENS name managed by a Safe multisig.
- **Verify**: ipfs add --only-hash -r dist/ and compare with the announced CID; check in the ENS app that contenthash owner/manager is the multisig.
- **Source**: SEAL Frameworks: ENS; ENSIP-7 (contenthash)

### HDAPP-16 Set a domain allowlist on the WalletConnect/Reown projectId and enable the Verify API · default Should
- **Tags**: `dapp-frontend`
- **Do**: In the Reown Dashboard, set the projectId Allowlist to only the production domains (an empty allowlist allows all origins). Keep AppKit metadata.url equal to the real domain so the wallet-side Verify API can recognize look-alike sites. Use separate projectIds for production and testing.
- **Breaks**: Reduces the risk that phishing sites reuse the project's projectId to impersonate the official dApp in connection and signing requests.
- **Applies when**: dApps that use WalletConnect/Reown AppKit
- **Verify**: grep -rnE 'projectId|NEXT_PUBLIC_WC|metadata' to confirm production and test are separate; log in to the Reown Dashboard and check the Allowlist is not empty; test that a connection from a non-allowlisted domain is rejected.
- **Source**: Reown Docs: Relay / Allowlist; Reown Docs: Domain verification (Verify API)

### HDAPP-17 Keep RPC and third-party API keys out of the frontend; proxy them with origin and quota limits · default Should
- **Tags**: `dapp-frontend`, `rpc-node`, `api`
- **Do**: Have the frontend call your own RPC proxy, with the server holding the Alchemy/Infura/QuickNode keys. For any key that must be exposed, enable the provider's domain/origin allowlist, method allowlist, and quota cap. Rate-limit at the proxy and allow only read-only methods and required ones such as eth_sendRawTransaction.
- **Breaks**: Reduces the risk that a stolen RPC key is abused to exhaust quota and cause outages, or to call expensive or debug methods.
- **Applies when**: All dApp frontends
- **AWS**: API Gateway + Lambda proxy, WAF rate rules
- **GCP**: API Gateway / Cloud Run proxy + Cloud Armor
- **Alibaba Cloud**: API Gateway + Function Compute proxy + WAF
- **Self-hosted**: Cloudflare Workers proxy; provider console allowlists (Alchemy Allowlists, Infura Allowlists).
- **Verify**: grep -rnE 'alchemy.com/v2/|infura.io/v3/|quiknode' in frontend source and dist/; check provider console allowlist settings; call with an unofficial Origin and confirm it is rejected.
- **Source**: OWASP Secrets Management Cheat Sheet; Alchemy Docs: Allowlists; Infura Docs: Allowlists

### HDAPP-18 Hardcode contract addresses in the frontend and verify them at build time and runtime · default Must
- **Tags**: `dapp-frontend`
- **Do**: Write contract addresses and chain IDs per network into a versioned config file, not fetched dynamically from backend APIs or URL parameters. Have CI check that addresses match deployment records and on-chain bytecode hashes. Before sending a transaction, check at runtime that the to address is allowlisted, and show the address in the UI so users can verify it on a block explorer.
- **Breaks**: Stops the attack chain where a tampered backend API or config makes the frontend approve or send user assets to an attacker contract.
- **Applies when**: All dApp frontends
- **Self-hosted**: Compare bytecode hashes in CI with cast code <addr> | keccak.
- **Verify**: grep -rnE '0x[a-fA-F0-9]{40}' src/ and check addresses live in a single config file; grep for code that reads spender/to from API responses; check that CI has an address verification step.
- **Source**: SEAL Frameworks: Wallet Security - Smart Contract Interaction Security

### HDAPP-19 Explain signature requests clearly in the dApp and use structured signing · default Should
- **Tags**: `dapp-frontend`, `evm`
- **Do**: Before requesting a signature, explain in readable text inside the dApp what the action does, the amount, and the counterparty. Prefer EIP-712 with a correct domain (name, chainId, verifyingContract). Default approvals to the exact amount, not unlimited. Use SIWE (EIP-4361) for login and validate the domain and nonce.
- **Breaks**: Reduces the risk that users are trained to blind-sign and then sign the same way on phishing sites.
- **Applies when**: All dApp frontends
- **Verify**: grep -rnE 'MaxUint256|type\(uint256\)\.max|2\*\*256|ethers.MaxUint256|maxUint256' to check unlimited-approval defaults; grep -rn 'personal_sign|eth_sign' to check use outside SIWE; check server-side SIWE nonce and domain validation.
- **Source**: EIP-712; EIP-4361 (Sign-In with Ethereum); SEAL Frameworks: Wallet Security - Signing & Verification

### HDAPP-20 Frontend incident readiness: one-click maintenance page, DNS switch runbook, regular drills · default Must
- **Tags**: `dapp-frontend`, `public-web`
- **Do**: Prepare a static maintenance page and CDN rules (such as a Cloudflare rule or CloudFront origin switch) that can replace the whole site within minutes. Document the contact path for a domain hijack (registrar emergency contacts, the registry lock out-of-band process) and the reporting channels for wallet and security vendor blocklists. Drill once per quarter.
- **Breaks**: Shortens the time to limit losses after a frontend or domain compromise and reduces the number of affected users.
- **Applies when**: All dApp frontends
- **AWS**: Pre-provision a CloudFront maintenance origin and origin failover; pre-provision Route 53 switch records
- **GCP**: Pre-provision a maintenance backend on Cloud CDN/load balancing
- **Alibaba Cloud**: Pre-provision CDN origin switching and a maintenance page
- **Self-hosted**: Pre-provisioned maintenance page via Cloudflare Rules; SEAL 911 emergency contact.
- **Verify**: Check that the runbook exists and includes the registrar emergency contacts; review the last drill record and duration.
- **Incident**: Curve, May 2025: the registrar did not respond for a long time, the malicious DNS lasted for hours, and the project eventually moved to the new domain curve.finance.
- **Source**: SEAL Frameworks: Incident Management; SEAL 911

### HDAPP-21 Publish official domains, contract addresses, and social accounts in one place, and monitor impersonation · default Should
- **Tags**: `dapp-frontend`, `public-web`
- **Do**: Maintain a single list of official links and contract addresses on the website, docs, and GitHub. Register common misspellings and similar TLDs to prevent squatting. Monitor look-alike domains (dnstwist + CT monitoring) and fake social accounts, and report them to wallet blocklists and platforms.
- **Breaks**: Lowers the chance that search ads, look-alike domains, and fake social accounts lead users to phishing sites.
- **Applies when**: All dApp projects
- **Self-hosted**: dnstwist, Cert Spotter, impersonation monitoring services such as ScamSniffer/ChainPatrol.
- **Verify**: Run dnstwist --registered <domain> to find registered look-alike domains; check that the website has an official links/contract addresses page.
- **Source**: SEAL Frameworks: Community Management; SEAL Frameworks: Monitoring

### HDAPP-22 Protect official X/Discord/Telegram accounts with hardware-key MFA, no SMS recovery, and tiered permissions · default Must
- **Tags**: `team`, `dapp-frontend`
- **Do**: Use security keys on X and remove phone-number recovery. On Discord, require 2FA for admins, restrict webhook and bot permissions (no bot gets Administrator), and stop new members from posting links. Enable two-step verification passwords for Telegram admins. Regularly clean up OAuth grants to social media management tools (such as scheduling tools).
- **Breaks**: Stops the attack chain where a stolen social account posts phishing links or fake airdrops under the official identity.
- **Applies when**: All dApp projects with community operations
- **Self-hosted**: FIDO2 hardware keys; the 2FA Requirement for moderation in Discord Server Settings.
- **Verify**: Check the 2FA method and linked phone number in each X account's security settings; in Discord server settings confirm Require 2FA is on and list roles and bots with Administrator; list third-party apps authorized on X.
- **Incident**: September 2023: Vitalik Buterin's X account was taken over via SIM swap and posted an NFT phishing link. January 2024: the US SEC's X account was taken over via SIM swap.
- **Source**: SEAL Frameworks: Community Management; SEAL Frameworks: Operational Security

### HDAPP-23 Control Service Worker and cache policy so malicious versions cannot persist · default Nice
- **Tags**: `dapp-frontend`, `public-web`
- **Do**: If you use a Service Worker, serve the script itself with Cache-Control: no-cache and keep an emergency unregister and Clear-Site-Data mechanism. Do not cache index.html for long; cache only hashed static assets for long periods. In an incident, use Clear-Site-Data to clear malicious versions already cached on users' devices.
- **Breaks**: Reduces the risk that malicious code from a tampered frontend stays cached in users' browsers and keeps running after the fix.
- **Applies when**: dApp frontends that use PWA/Service Worker or aggressive caching
- **AWS**: CloudFront Cache Policy with short TTLs for index.html and sw.js; CreateInvalidation in an incident
- **GCP**: Cloud CDN cache modes and invalidation
- **Alibaba Cloud**: CDN cache rules and refresh/prefetch
- **Verify**: curl -sI https://<domain>/ and /sw.js to check Cache-Control; grep -rn 'serviceWorker.register' src/ and check for unregister logic.
- **Source**: W3C Clear Site Data; MDN: Service Worker API

### HDAPP-24 Use short-lived credentials in the frontend deploy pipeline and isolate it from developer machines · default Must
- **Tags**: `dapp-frontend`, `ci`, `team`
- **Do**: Have CI get temporary cloud credentials via OIDC to deploy the frontend, and remove long-lived access keys. Developer machines hold no production deploy permission, and production deploys need approval. Run EDR on developer devices and train against social engineering (fake recruiting/interview take-home tests, malicious npm packages).
- **Breaks**: Stops the attack chain where a compromised developer machine uses its local credentials or sessions to modify the production frontend directly.
- **Applies when**: All dApp frontends
- **AWS**: GitHub OIDC + IAM role trust policy restricted to the repo and environment; short IAM Identity Center sessions
- **GCP**: Workload Identity Federation restricted by attribute.repository
- **Alibaba Cloud**: RAM role SSO + OIDC identity provider
- **Self-hosted**: GitHub Environments required reviewers; EDR.
- **Verify**: aws iam get-role and check that the trust policy sub condition is restricted to repo:org/repo:environment:production; grep -rnE 'AWS_ACCESS_KEY_ID|AWS_SECRET_ACCESS_KEY' .github/.
- **Incident**: Bybit 2025: the attacker stole AWS session tokens from a Safe{Wallet} developer machine, bypassed MFA, and rewrote the frontend.
- **Source**: Bybit / Safe{Wallet} front-end compromise 2025; SEAL Frameworks: Operational Security; SEAL Frameworks: DPRK IT Workers

### HDAPP-25 Security headers and HTTPS baseline: HSTS preload and clickjacking protection · default Should
- **Tags**: `dapp-frontend`, `public-web`
- **Do**: Enable HSTS (max-age of at least 1 year, includeSubDomains) and submit for preload. Set X-Content-Type-Options: nosniff, Referrer-Policy, and frame-ancestors. Force HTTPS on every subdomain, and remove dangling CNAMEs to prevent subdomain takeover.
- **Breaks**: Reduces the risk of downgrade attacks, clickjacking that tricks users into signing, and dangling subdomains being taken over to host phishing pages.
- **Applies when**: All dApp frontends
- **AWS**: CloudFront Response Headers Policy; regularly check Route 53 for CNAMEs pointing to deleted resources
- **GCP**: Load balancer custom response headers; check Cloud DNS for dangling records
- **Alibaba Cloud**: CDN response header config; check Alibaba Cloud DNS for dangling records
- **Self-hosted**: hstspreload.org; subjack/can-i-take-over-xyz for subdomain takeover checks.
- **Verify**: curl -sI https://<domain> | grep -iE 'strict-transport|x-content-type|frame-ancestors|referrer-policy'; export all DNS records and confirm each CNAME target still exists.
- **Source**: OWASP HTTP Headers Cheat Sheet; OWASP Clickjacking Defense Cheat Sheet; OWASP Web Security Testing Guide: Test for Subdomain Takeover

### HDAPP-26 Do not handle user private keys in the frontend; limit dApp-side key use · default Should
- **Tags**: `dapp-frontend`
- **Do**: Request signatures from the dApp frontend only through the wallet provider; never receive, generate, or store user private keys or mnemonics. If the frontend must generate a temporary key (such as a session key), keep it only in memory or encrypted storage with limited permissions. Keep keys used by bots and scripts out of the frontend codebase.
- **Breaks**: Leaves dependency-poisoning backdoors (such as private key exfiltration) with no keys to steal in the frontend, shrinking the impact.
- **Applies when**: All dApp frontends
- **Verify**: grep -rnE 'Keypair\.fromSecretKey|fromMnemonic|new Wallet\(|privateKey|secretKey' src/ to check whether the frontend handles keys; grep for key-related writes to localStorage.
- **Incident**: The 2024 @solana/web3.js backdoor specifically stole private keys handled through the library; non-custodial wallet users were not affected.
- **Source**: @solana/web3.js compromise 2024 (CVE-2024-54134); OWASP HTML5 Security Cheat Sheet (Local Storage)
