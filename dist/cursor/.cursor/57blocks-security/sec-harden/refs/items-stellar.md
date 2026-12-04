# Stellar and Soroban operations

Items `HXLM-01`…`HXLM-30`. Format: [index.md](index.md). Default levels follow [prioritization.md](prioritization.md).

### HXLM-01 Set master key weight to 0 on issuer and treasury accounts; add signers first · default Must
- **Tags**: `stellar`
- **Do**: In order: add several signers and set thresholds, sign a test transaction successfully with the new signers, then set the master key weight to 0. Rehearse the whole sequence on testnet first.
- **Breaks**: A leak of the seed phrase/master key alone can no longer control the account.
- **Applies when**: Stellar issuing accounts, distribution accounts, treasuries, contract admin G accounts
- **Self-hosted**: Build Set Options with stellar-cli or Stellar Laboratory
- **Verify**: curl https://horizon.stellar.org/accounts/<G...> and check that signers show master key weight 0 plus the other signers
- **Source**: Stellar Docs: Signatures and Multisig

### HXLM-02 Threshold design: high requires multisig, low≤med≤high, signer changes go through high · default Must
- **Tags**: `stellar`
- **Do**: Set thresholds in low/med/high tiers (for example 1/2/3) so every single signer's weight is below med. Changing signers and thresholds (Set Options) is a high operation. Document the design and check the total weight cannot lock the account.
- **Breaks**: A single leaked signer cannot move funds or replace the signer set.
- **Applies when**: Multisig Stellar accounts
- **Verify**: Check thresholds and signer weights at Horizon /accounts/<G>, and compute which level any single stolen signer could reach
- **Source**: Stellar Docs: Signatures and Multisig; Stellar Docs: List of Operations

### HXLM-03 Assign multisig signers to different people and devices, prefer hardware wallets, keep signer count reasonable · default Should
- **Tags**: `stellar`
- **Do**: Each signer maps to a different owner and hardware wallet (Ledger or similar), never on the same machine or cloud account. Keep a signer list. Each added signer costs one base reserve, and a transaction can carry at most 20 signatures.
- **Breaks**: Compromising one device or one person does not reach the threshold.
- **Applies when**: Multisig Stellar accounts
- **Self-hosted**: Ledger + Stellar Laboratory/Freighter. Store the signer list in the repo
- **Verify**: Compare the signer list with the signers Horizon returns
- **Source**: Stellar Docs: Signatures and Multisig

### HXLM-04 Separate issuing and distribution accounts; keep the issuer offline for issuance and flags only · default Must
- **Tags**: `stellar`
- **Do**: Use the issuing account only to issue assets and set flags and home_domain. Do day-to-day transfers from the distribution account. Keep the issuing key offline and under multisig.
- **Breaks**: A breach of online business systems cannot mint more of the asset or change asset permissions.
- **Applies when**: Issues assets on Stellar
- **Verify**: Check business service config for the issuing account's private key. Check on Horizon that the issuer's recent operations are only issuance/settings
- **Source**: Stellar Docs: Issue an Asset; Stellar Docs: Asset Design Considerations

### HXLM-05 Decide AUTH_REQUIRED/AUTH_REVOCABLE/AUTH_CLAWBACK_ENABLED before issuance; put the keys under multisig · default Should
- **Tags**: `stellar`
- **Do**: Compliance assets enable as needed AUTH_REQUIRED (holding requires authorization), AUTH_REVOCABLE (can freeze) and AUTH_CLAWBACK_ENABLED (requires REVOCABLE as well and applies only to trustlines created afterwards). These flags let the issuer freeze or claw back user funds, so manage the thresholds and signers for these operations at the high level and disclose them publicly.
- **Breaks**: Prevents a single key from abusing issuer powers to freeze or claw back user assets, and avoids finding out after issuance that compliant freezing is impossible.
- **Applies when**: Stablecoin, RWA and regulated asset issuance
- **Verify**: Check flags at Horizon /accounts/<issuer>; check flags and trustline count at /assets?asset_code=
- **Source**: Stellar Docs: Controlling access to assets (Asset flags); Stellar CAP-0035: Asset Clawback

### HXLM-06 Lock issuer flags with AUTH_IMMUTABLE once the design is final (weigh that the account can never be deleted) · default Nice
- **Tags**: `stellar`
- **Do**: Once AUTH_IMMUTABLE is set, flags can no longer change and the account cannot be merged away. It suits assets whose permissions will never need to change, and it stops an attacker who breaches the issuer from turning on capabilities such as clawback.
- **Breaks**: Even after breaching the issuing account, an attacker cannot change the asset's authorization semantics.
- **Applies when**: The asset permission model is final
- **Verify**: Check flags.auth_immutable on Horizon
- **Source**: Stellar Docs: Controlling access to assets (Asset flags)

### HXLM-07 Harden stellar.toml (SEP-1) hosting and monitor content changes · default Must
- **Tags**: `stellar`
- **Do**: Point home_domain at a domain you own and serve stellar.toml over HTTPS at /.well-known/stellar.toml with CORS. SEP-1 files have no built-in signature, so use a registrar lock, minimize DNS/CDN/object storage write access, and alert on diffs to fields such as SIGNING_KEY, CURRENCIES.issuer, TRANSFER_SERVER and WEB_AUTH_ENDPOINT.
- **Breaks**: Cuts the attack chain where a tampered TOML sends users to fake SEP-10/SEP-24 services or a fake issuer, or swaps SIGNING_KEY.
- **Applies when**: Anchors, asset issuers, projects offering SEP services
- **AWS**: Host on S3+CloudFront; only the CI role can write the bucket, with versioning on. Route 53 domain lock
- **GCP**: GCS+Cloud CDN; only the deploy service account can write
- **Alibaba Cloud**: OSS+CDN; restrict write access with RAM and enable versioning
- **Self-hosted**: External scheduled curl that compares hashes
- **Verify**: Compare curl -s https://<domain>/.well-known/stellar.toml | sha256sum with the repo version. Check the bucket write policy
- **Source**: Stellar SEP-0001: stellar.toml; SEAL Frameworks: Infrastructure (DNS)

### HXLM-08 Have a written SIGNING_KEY rotation process; wallets/partners cache or pin the expected key · default Should
- **Tags**: `stellar`
- **Do**: Changing the SIGNING_KEY used for SEP-10/SEP-12 callbacks requires two-person approval, advance notice to partners and verification after the TOML is updated. Partners record the expected SIGNING_KEY at integration time and confirm changes manually instead of accepting them automatically.
- **Breaks**: If the TOML is tampered with, partners do not automatically trust the attacker's signing key.
- **Applies when**: Provides SEP-10/12/24/31 services, or integrates Anchors as a wallet
- **Verify**: Check whether integration code trusts the TOML SIGNING_KEY dynamically every time; grep -r SIGNING_KEY
- **Source**: Stellar SEP-0001: stellar.toml; Stellar SEP-0010: Stellar Web Authentication

### HXLM-09 Give Soroban contract upgrade rights to a multisig account or governance contract · default Must
- **Tags**: `stellar`, `onchain-admin`
- **Do**: The upgrade function that calls env.deployer().update_current_contract_wasm requires admin.require_auth(), where admin is a multisig G account (high threshold) or a timelocked governance contract, not the deployer hot wallet. Remove the upgrade entry point from contracts that do not need upgrades.
- **Breaks**: A single leaked deploy key cannot replace the contract with malicious Wasm.
- **Applies when**: Upgradeable Soroban contracts
- **Verify**: grep -r update_current_contract_wasm and check where the address in the preceding require_auth comes from. Read admin on-chain and check its signers on Horizon
- **Source**: Stellar Docs: Upgrading Wasm bytecode for a deployed contract; Stellar Docs: Authorization

### HXLM-10 Record the Wasm hash to source commit mapping for each deploy/upgrade and compare after go-live · default Should
- **Tags**: `stellar`
- **Do**: The release process outputs the Wasm sha256 from stellar contract build and records it in the release record (commit, toolchain, hash). After upload, fetch the on-chain Wasm with stellar contract fetch or RPC getLedgerEntries and compare its hash. Upgrade transactions may only use registered hashes.
- **Breaks**: Prevents mistaken upgrades or replacement with unaudited Wasm.
- **Applies when**: Deploys or upgrades Soroban contracts
- **Self-hosted**: Store release records in the repo as deployments/*.json
- **Verify**: stellar contract fetch --id <C...> -o x.wasm && sha256sum x.wasm, then compare with the registered value
- **Source**: Stellar Docs: Stellar CLI; Stellar Docs: Upgrading Wasm bytecode for a deployed contract

### HXLM-11 Move the Stellar Asset Contract admin to a multisig/admin contract; set_admin before locking the issuer · default Should
- **Tags**: `stellar`, `onchain-admin`
- **Do**: The SAC admin defaults to the issuing account and can be moved with set_admin to a multisig or an admin contract (which controls mint/clawback/set_authorized). If you plan to lock the issuing account, change the admin first; otherwise the admin can never be changed again.
- **Breaks**: SAC mint/clawback cannot be abused through one leaked key, and a wrong operation order cannot cause a permanent lockout.
- **Applies when**: Wraps Stellar assets with the SAC
- **Self-hosted**: OpenZeppelin Stellar Contracts SAC admin wrapper
- **Verify**: Call SAC admin() to read the current admin and check its signer configuration
- **Source**: Stellar Docs: Stellar Asset Contract; Stellar Docs: Custom SAC admin; OpenZeppelin Docs: Stellar Contracts SAC Admin Wrapper

### HXLM-12 Extend TTL of contract instance, Wasm code and key persistent entries on a schedule; monitor remaining TTL · default Must
- **Tags**: `stellar`
- **Do**: An ops job regularly extends the TTL of the contract instance, contract code and key persistent storage (stellar contract extend, or extend_ttl inside the contract). Alert when remaining ledgers fall below a threshold. Do not rely on user interactions to extend TTL as a side effect.
- **Breaks**: Prevents service outages from the contract or key state being archived.
- **Applies when**: Any production Soroban contract
- **AWS**: EventBridge Scheduler triggers the extension job
- **GCP**: Cloud Scheduler
- **Alibaba Cloud**: Scheduled tasks
- **Self-hosted**: cron + stellar contract extend --durability persistent --ledgers-to-extend N
- **Verify**: Use RPC getLedgerEntries to check the gap between liveUntilLedgerSeq and the current ledger. Check the extension job and alerts
- **Related**: HW3O-23, HXLM-13 (same control seen from another layer; report it once and reference the others)
- **Source**: Stellar Docs: State Archival; Stellar Docs: How to choose the right storage type

### HXLM-13 Prepare an archival restore runbook; keep critical state out of temporary storage · default Should
- **Tags**: `stellar`
- **Do**: Archived persistent/instance entries can be recovered with RestoreFootprint or the automatic restore from simulation; rehearse the restore and budget for its fees. Temporary entries are deleted permanently on expiry, so balances, permissions and other critical state must not live in temporary storage. Store a temporary entry's validity period in the data itself, because anyone can extend its TTL.
- **Breaks**: Reduces unrecoverable data loss and logic errors caused by expired state.
- **Applies when**: Production Soroban contracts
- **Self-hosted**: stellar contract restore
- **Verify**: grep -r 'temporary()' over contract code and confirm no critical state is there. Rehearse restore on testnet
- **Related**: HW3O-23, HXLM-12 (same control seen from another layer; report it once and reference the others)
- **Source**: Stellar Docs: State Archival; Stellar Docs: How to choose the right storage type

### HXLM-14 Monitor Soroban resource fees, simulation failures and budget caps · default Should
- **Tags**: `stellar`, `signer`
- **Do**: Before submitting, call simulateTransaction to get resources and fees, and set a maximum acceptable fee. Monitor failure reasons (resource limits exceeded, insufficient fee, archived entries) and fee trends, and alert on abnormal growth.
- **Breaks**: Prevents rising resource fees or griefing from draining the operating account's XLM or causing business transactions to keep failing.
- **Applies when**: The backend submits Soroban transactions automatically
- **AWS**: CloudWatch metrics
- **GCP**: Cloud Monitoring
- **Alibaba Cloud**: CloudMonitor
- **Self-hosted**: Prometheus
- **Verify**: Check whether submission code caps the simulated fee; grep -r simulateTransaction
- **Source**: Stellar Docs: Fees, resource limits, and metering; Stellar Docs: RPC simulateTransaction

### HXLM-15 Bind the stellar-core HTTP command port (default 11626) to localhost only · default Must
- **Tags**: `stellar`, `rpc-node`
- **Do**: This port has no authentication and offers admin commands such as submitting transactions, scheduling network upgrades and changing log levels. Do not set PUBLIC_HTTP_PORT=true. Other hosts that need access go through an authenticated reverse proxy.
- **Breaks**: Stops outsiders from running admin commands on the node directly or disrupting it.
- **Applies when**: Self-hosted stellar-core (including Horizon captive core and validator nodes)
- **AWS**: Security Groups do not allow 11626
- **GCP**: Firewall rules do not allow 11626
- **Alibaba Cloud**: Security groups do not allow 11626
- **Self-hosted**: Configure HTTP_PORT=11626, PUBLIC_HTTP_PORT=false
- **Verify**: grep -rE 'PUBLIC_HTTP_PORT|HTTP_PORT' stellar-core.cfg. From outside, nmap -p 11626 should show filtered
- **Source**: Stellar Docs: Validators Admin Guide: Commands; Stellar Docs: Validators Admin Guide: Prerequisites

### HXLM-16 Keep Stellar RPC and Horizon admin/metrics endpoints internal; rate-limit public interfaces · default Should
- **Tags**: `stellar`, `rpc-node`
- **Do**: Expose the Stellar RPC --admin-endpoint (metrics and more) and the Horizon admin port only to internal monitoring. Put public RPC/Horizon behind a rate-limiting gateway and block high-cost queries.
- **Breaks**: Keeps internal metrics and debug interfaces from being exposed, and reduces the impact of resource exhaustion on public interfaces.
- **Applies when**: Self-hosted Stellar RPC or Horizon
- **AWS**: Internal ALB reachable only from the Prometheus subnet
- **GCP**: Internal LB
- **Alibaba Cloud**: Internal SLB
- **Self-hosted**: Bind the admin endpoint to 127.0.0.1 or an internal address
- **Verify**: Check the bind address of the admin-endpoint startup parameter. Access to /metrics from outside should fail
- **Source**: Stellar Docs: RPC Admin Guide: Monitoring; Stellar Docs: Horizon Admin Guide

### HXLM-17 Build the stellar-core quorum set from trusted validators of several organizations; monitor quorum health · default Should
- **Tags**: `stellar`, `rpc-node`
- **Do**: Choose QUORUM_SET validators from several independent organizations (see the Tier 1 organizations), not just one organization or your own nodes. Regularly check quorum intersection and node sync state.
- **Breaks**: Prevents a few malicious or faulty validators from steering the node to a wrong view of the ledger.
- **Applies when**: Self-hosted stellar-core nodes
- **Self-hosted**: stellar-core http-command 'info' and 'quorum'; external observers such as Stellarbeat
- **Verify**: curl localhost:11626/info to check state and quorum. Check HOME_DOMAINS and VALIDATORS in the config
- **Source**: Stellar Docs: Validators Admin Guide: Configuring; Stellar Docs: Stellar Consensus Protocol

### HXLM-18 Configure network passphrase explicitly per environment; signers check the target network; no mainnet keys in test · default Must
- **Tags**: `stellar`, `signer`
- **Do**: Do not hard-code Public Global Stellar Network ; September 2015, Test SDF Network ; September 2015 or Test SDF Future Network ; October 2022 as defaults in shared code. The signing service checks the passphrase against an allowlist. Store mainnet and testnet keys separately.
- **Breaks**: Prevents test configuration from signing mainnet transactions by mistake and test environments from leaking mainnet keys.
- **Applies when**: All Stellar backends and signing services
- **AWS**: Separate accounts and Secrets Manager per environment
- **GCP**: Separate projects
- **Alibaba Cloud**: Separate accounts
- **Verify**: grep -rE 'Networks\.(PUBLIC|TESTNET)|Public Global Stellar Network|Test SDF' to find hard-coded values and defaults
- **Source**: Stellar Docs: Networks; Stellar Docs: Transaction signatures

### HXLM-19 Stellar RPC keeps limited history; event consumers run their own ingestion and cross-check · default Should
- **Tags**: `stellar`, `indexer`
- **Do**: Stellar RPC keeps transactions and events only for a limited window. Indexers/verification services cannot assume they can look back over arbitrary history. Ingest continuously (or use the Horizon/Galexie data lake) and check ledger hashes against a second source.
- **Breaks**: Prevents RPC node restarts or lag from dropping events, leaving off-chain state incomplete or misled by single-source bad data.
- **Applies when**: Off-chain services that depend on Soroban events
- **Self-hosted**: Self-hosted RPC + compare getLatestLedger with SDF/third-party RPC
- **Verify**: Check the indexer's resume-from-checkpoint logic and missing-data alerts
- **Source**: Stellar Docs: RPC getEvents; Stellar Docs: Galexie

### HXLM-20 Make the SEP-10 SIGNING_KEY dedicated and unfunded, separate from issuer/distribution, stored in KMS/HSM · default Must
- **Tags**: `stellar`
- **Do**: The SEP-10 service account only signs challenges. It holds no funds and is not a signer on any asset account. Keep the private key in KMS/HSM or a key service. Manage the JWT signing key separately from SIGNING_KEY.
- **Breaks**: A breach of the Web Auth service does not reach asset and fund accounts.
- **Applies when**: Provides SEP-10 or SEP-45 authentication
- **AWS**: Store the Ed25519 private key in Secrets Manager/CloudHSM, readable only by the service role
- **GCP**: Secret Manager / Cloud HSM
- **Alibaba Cloud**: KMS Secrets Manager
- **Self-hosted**: Vault
- **Verify**: Query Horizon for the SIGNING_KEY account balance and whether it appears in other accounts' signers
- **Source**: Stellar SEP-0010: Stellar Web Authentication; Stellar SEP-0001: stellar.toml

### HXLM-21 Implement SEP-10 challenge verification rule by rule; single-use nonce; short-lived JWT · default Must
- **Tags**: `stellar`
- **Do**: The server checks: source account is the service account, sequence=0, timebounds exist and are valid (15 minutes recommended), the first manage_data key is <home_domain> auth, web_auth_domain matches, all other operation sources are the service account, and client signature weight meets the threshold. Store the 48-byte random nonce and use it once. Keep JWT exp short and issue at most one JWT per challenge.
- **Breaks**: Cuts authentication bypasses via challenge replay, cross-domain challenge reuse, or getting a JWT with insufficient signature weight.
- **Applies when**: Provides a SEP-10 service
- **Self-hosted**: Prefer the official SDK readChallengeTx/verifyChallengeTxSigners or Anchor Platform
- **Verify**: grep -rE 'verifyChallengeTx|readChallengeTx|web_auth_domain'. Expired, repeated and wrong-domain challenges should be rejected in tests
- **Source**: Stellar SEP-0010: Stellar Web Authentication; Stellar Docs: Anchor Platform

### HXLM-22 Encrypt SEP-12/6/24/31 KYC data, isolate it per account, support deletion and audit access · default Must
- **Tags**: `stellar`, `pii`
- **Do**: Store KYC fields and ID documents encrypted. Staff access requires approval and is audited. Isolate data per SEP-10 account (including memo); another user's id returns 404. Implement DELETE /customer. Expire and clean up uploaded files.
- **Breaks**: Reduces PII exposure if the Anchor database or admin backend leaks, and supports compliance review.
- **Applies when**: Anchor/on-off ramp services
- **AWS**: S3 SSE-KMS + a dedicated KMS key, Macie scanning
- **GCP**: CMEK + DLP
- **Alibaba Cloud**: OSS KMS encryption + Sensitive Data Discovery and Protection
- **Self-hosted**: Field-level encryption + Vault Transit
- **Verify**: Requesting account B's customer id with account A's JWT should return 404. Check storage encryption config
- **Source**: Stellar SEP-0012: KYC API; Stellar SEP-0024: Hosted Deposit and Withdrawal; Stellar SEP-0031: Cross-Border Payments API

### HXLM-23 Sign and verify SEP callbacks: t.host.body, expected host, 1-2 minute window · default Should
- **Tags**: `stellar`
- **Do**: When sending a callback, sign <timestamp>.<host>.<body> with SIGNING_KEY and put it in the Signature header. The receiver rebuilds the payload with the expected host (not the Host request header), verifies it with the SIGNING_KEY from the sender's TOML, and rejects requests older than 1-2 minutes.
- **Breaks**: Stops forged or replayed KYC/transaction status callbacks.
- **Applies when**: Implements or receives SEP-12/SEP-24/SEP-31 callbacks
- **Verify**: grep -rE 'X-Stellar-Signature|Signature' over callback handling. Test that old timestamps and wrong hosts are rejected
- **Source**: Stellar SEP-0012: KYC API; Stellar SEP-0024: Hosted Deposit and Withdrawal

### HXLM-24 Set short timebounds on all transactions; manage sequence numbers with a single writer · default Must
- **Tags**: `stellar`, `signer`
- **Do**: Transactions built by the backend set maxTime (for example a few minutes). After expiry, retry with a new transaction instead of re-signing the old sequence number. A single allocator manages sequence numbers for each source account to avoid concurrent tx_bad_seq.
- **Breaks**: Stops signed transactions from being held and submitted at a bad moment, and stops concurrency from causing duplicates or losses.
- **Applies when**: The backend submits Stellar transactions automatically
- **Self-hosted**: SDK TransactionBuilder.setTimeout(n); TimeoutInfinite is not allowed
- **Verify**: grep -rE 'setTimeout\(0\)|TimeoutInfinite|timebounds' over transaction building code
- **Source**: Stellar Docs: Transactions (Preconditions); Stellar CAP-0021: Generalized transaction preconditions

### HXLM-25 Use channel accounts for high-concurrency submission; pay fees from a capped fee-bump account · default Should
- **Tags**: `stellar`, `signer`, `relayer`
- **Do**: Channel accounts act only as transaction sources that provide sequence numbers; funds stay in the main account. The fee bump (CAP-15) payer holds only limited XLM, and the signing service allowlists the maximum fee and the inner transaction source for fee bumps.
- **Breaks**: Concurrent submission does not expose the main fund account key, and abuse of the fee account has limited losses.
- **Applies when**: High-throughput payments, fee sponsoring
- **Verify**: Check channel account balances and signers. grep -r buildFeeBumpTransaction to check the fee cap
- **Source**: Stellar Docs: Channel Accounts; Stellar Docs: Fee-bump transactions; Stellar CAP-0015: Fee-Bump Transactions

### HXLM-26 Pin stellar-cli, soroban-sdk and Rust toolchain versions; make Wasm reproducible and compare with on-chain hash · default Must
- **Tags**: `stellar`, `ci`
- **Do**: Pin the version and wasm32 target in rust-toolchain.toml. Commit Cargo.lock and use an exact soroban-sdk version. CI runs stellar contract build in an image pinned by digest, and compares the artifact hash with the result of stellar contract fetch on chain.
- **Breaks**: Lets third parties reproduce and verify that on-chain code matches the audited source, and reduces toolchain drift and supply-chain substitution risk.
- **Applies when**: Soroban contract development and release
- **Self-hosted**: cargo build --locked; cargo-deny/cargo-audit
- **Verify**: ls rust-toolchain.toml Cargo.lock; grep soroban-sdk Cargo.toml for an exact = version; two builds in CI logs give the same hash
- **Source**: Stellar Docs: Stellar CLI; Stellar SEP-0055: Contract build verification

### HXLM-27 Verify contract source with SEP-55 build attestations/reproducible rebuilds, not admin or metadata as provenance · default Should
- **Tags**: `stellar`, `ci`, `build-service`
- **Do**: At release, CI (for example GitHub Actions) produces a build attestation and writes the source repo and commit into the Wasm metadata. Verifiers rely on the rebuilt Wasm hash matching the on-chain one; the attestation only proves where the build came from.
- **Breaks**: Prevents forged metadata or a tampered admin value from misleading auditors and users.
- **Applies when**: Projects that need to prove the source of on-chain contracts publicly
- **Self-hosted**: GitHub artifact attestations; stellar contract build metadata
- **Verify**: gh attestation verify x.wasm --repo <org/repo>; compare the rebuilt hash with on-chain
- **Source**: Stellar SEP-0055: Contract build verification; GitHub Docs: Artifact attestations

### HXLM-28 When building untrusted Soroban repos, override in-repo Cargo execution hooks and prefetch deps without credentials · default Must
- **Tags**: `stellar`, `build-service`, `untrusted-code`
- **Do**: The build service isolates with an explicit --config/CARGO_HOME. It rejects or strips credential-provider, registries, source replacement and target runner/linker from the user repo's .cargo/config.toml, and custom toolchain paths set in rust-toolchain.toml. Run cargo fetch in a separate container with no IMDS, no docker.sock, no cloud credentials and read-only source. Treat build.rs/proc-macro as arbitrary code execution.
- **Breaks**: Cuts the path where configs such as a Cargo credential provider run attacker code during dependency prefetch and escape to the runner.
- **Applies when**: Source verification or compile-as-a-service accepting user-submitted Soroban/Rust repos
- **AWS**: The ECS/Batch task role for prefetch and build has no permissions. Set IMDSv2 hop limit=1 or disable IMDS
- **Self-hosted**: Point CARGO_HOME at a read-only directory owned by the service; cargo --config 'registry.global-credential-providers=[]'
- **Verify**: Put a .cargo/config.toml in a test repo whose credential-provider points at a script, and confirm the build service does not run it. Grep build code for handling of .cargo/config
- **Incident**: This project's OtterSec audit, Critical: during dependency prefetch, a Cargo credential provider ran attacker code that eventually obtained EC2 root and IMDS/ECR credentials.
- **Related**: HUNT-10 (same control seen from another layer; report it once and reference the others)
- **Source**: The Cargo Book: Registry Authentication (credential providers); The Cargo Book: Configuration; The rustup book: Overrides (rust-toolchain.toml)

### HXLM-29 Monitor key accounts on Horizon in real time for Set Options, large payments and clawback · default Must
- **Tags**: `stellar`, `custody`
- **Do**: Subscribe to the Horizon operations stream for issuing, distribution, treasury, admin and SEP-10 accounts. Alert on changes to signers/thresholds/flags/home_domain, large payments, clawback and set_trust_line_flags.
- **Breaks**: Cuts the time to detect account takeover or operator error to minutes.
- **Applies when**: Operates fund or asset accounts on Stellar
- **Self-hosted**: Stream Horizon /accounts/<G>/operations?cursor=now + alerts
- **Verify**: Check the account list and alert rules of the monitoring service. Change a threshold on testnet and confirm the alert
- **Source**: Stellar Docs: Horizon API Streaming; Stellar Docs: List of Operations

### HXLM-30 Prepare with the Audit Readiness Checklist and run self-service security tools before applying to the SCF Audit Bank · default Nice
- **Tags**: `stellar`, `external-audit`
- **Do**: SCF-funded projects can apply to the Soroban Audit Bank. Prepare design docs, tests and the audit scope, run the required self-service security tools first and fix the findings, then go to the external audit. Collect evidence of off-chain service hardening as well so the auditor can assess it.
- **Breaks**: Reduces basic issues that would otherwise surface only during the external audit, and improves the audit outcome.
- **Applies when**: Stellar SCF-funded projects or projects planning to apply to the Audit Bank
- **Verify**: Tick off each item of the Audit Readiness Checklist in the SCF Handbook
- **Source**: Stellar: Soroban Audit Bank; SCF Handbook: Audit Bank; SCF Handbook: Audit Readiness Checklist
