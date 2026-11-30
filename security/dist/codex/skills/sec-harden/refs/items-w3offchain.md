# Web3 off-chain services

Items `HW3S-01`…`HW3S-37`. Format: [index.md](index.md). Default levels follow [prioritization.md](prioritization.md).

### HW3S-01 Keep self-hosted node JSON-RPC/WS/GraphQL ports off the public internet · default Must
- **Tags**: `rpc-node`
- **Do**: Bind node RPC (for example Geth 8545/8546, or the equivalent Reth ports) only to 127.0.0.1 or a private subnet, and expose only the P2P port (for example 30303 TCP/UDP) externally. Business services reach the node through the internal network or an authenticated reverse proxy. Expose the Engine API (authrpc, 8551) only to the local consensus client and enable the JWT secret.
- **Breaks**: Cuts the attack chain where internet scanners call node RPC directly to cause denial of service, request forged signatures or read internal state.
- **Applies when**: The project runs any EVM or non-EVM full node, archive node or validator node itself
- **AWS**: Put nodes in a private subnet. Security Groups allow only the P2P port, plus the business SG to the RPC port. Do not attach a public NLB/EIP to the RPC port
- **GCP**: Use VPC firewall rules by network tag so only business service accounts/subnets can reach the RPC port. Nodes have no external IP and egress through Cloud NAT
- **Alibaba Cloud**: Security groups allow only the P2P port. Open the RPC port only to the internal VPC CIDR. Do not bind an EIP to the RPC port
- **Self-hosted**: Start with --http.addr 127.0.0.1 / --ws.addr 127.0.0.1. The host firewall (nftables/ufw) denies the RPC ports by default
- **Verify**: From outside, nmap -p 8545,8546,8551 <public IP> should show all ports filtered. Check startup config in the repo with grep -rE 'http.addr|--http.addr 0.0.0.0|ws.addr|rpcaddr'
- **Incident**: The Geth docs explicitly advise against exposing API endpoints publicly. Around 2018, many nodes that exposed 8545 with unlocked accounts were mass-scanned and drained.
- **Source**: go-ethereum Docs: Security; Ethereum.org: Run a node; Reth Book: JSON-RPC

### HW3S-02 Disable admin/debug/personal/txpool RPC namespaces; keep no unlocked accounts on nodes · default Must
- **Tags**: `rpc-node`, `evm`
- **Do**: Set --http.api to only the namespaces the business needs, such as eth,net,web3. Do not open admin, debug, personal, miner, txpool or engine to business subnets. The node process holds no signing keys (no --unlock, no keystore); all signing goes through a separate signing service.
- **Breaks**: Even if an attacker reaches RPC by moving laterally inside the network, they cannot move funds via personal_sign/eth_sendTransaction or control the node via admin_addPeer/debug_*.
- **Applies when**: Self-hosted EVM nodes (Geth, Reth, Erigon, Nethermind, Besu)
- **Self-hosted**: Geth: --http.api eth,net,web3. Reth: --http.api eth,net,web3. Add a method-name denylist at the reverse proxy as a second layer
- **Verify**: Run grep -rE 'http.api|ws.api|--unlock|allow-insecure-unlock' over deploy scripts/compose/helm. Ops runs curl -X POST -d '{"jsonrpc":"2.0","method":"admin_nodeInfo","params":[],"id":1}' <rpc>; it should return method not found
- **Incident**: Exposed personal/eth_sendTransaction endpoints combined with unlocked accounts were scanned and drained (multiple security vendor reports since 2018).
- **Source**: go-ethereum Docs: JSON-RPC Server; go-ethereum Docs: Security; Reth Book: JSON-RPC

### HW3S-03 Route business node access through an RPC proxy with method allowlist, limits and rate limiting · default Should
- **Tags**: `rpc-node`
- **Do**: Put an RPC gateway (for example Nginx/Envoy/eRPC/dshackle) in front of nodes and allow only the methods the business uses. Limit JSON-RPC batch size, request body size, eth_getLogs block range and eth_call gas. Rate-limit and log per caller.
- **Breaks**: Reduces the impact of a compromised internal service or a caller with a leaked key using expensive queries to overload the node and make the indexer/deposit system fall behind the chain head.
- **Applies when**: Several off-chain services share one set of nodes, or nodes serve partners/frontends
- **AWS**: ALB/API Gateway + WAF rate-based rule. Put the node group in a Target Group with private access
- **GCP**: Internal HTTP(S) LB + Cloud Armor rate limiting
- **Alibaba Cloud**: Internal SLB/ALB + WAF/API Gateway rate limiting
- **Self-hosted**: Method filtering with Envoy/Nginx Lua. Use eRPC or dshackle for method routing and quotas
- **Verify**: Check the gateway config for a method allowlist and batch/getLogs limits. A load test with a full-range eth_getLogs request should be rejected
- **Source**: go-ethereum Docs: Security

### HW3S-04 Cross-check critical reads across multiple RPC sources (block hash, balance, receipt) · default Should
- **Tags**: `custody`, `oracle`, `bridge`, `rpc-node`
- **Do**: For deposit crediting, pre-withdrawal balance checks and critical oracle/bridge decisions, read the block hash and result for the same block number from at least two independent sources (self-hosted node plus a different provider). On mismatch, pause and alert; do not pick one automatically.
- **Breaks**: If a single RPC provider is compromised, DNS is hijacked or forked-chain data is returned, the off-chain system does not book entries or release funds based on it.
- **Applies when**: Off-chain systems make fund or permission decisions based on RPC responses
- **Self-hosted**: Wrap quorum reads in the RPC client: query at a fixed blockNumber and compare blockHash/receipt. Use ethers FallbackProvider (quorum parameter) or build your own
- **Verify**: Run grep -rE 'FallbackProvider|quorum|RPC_URL' to see whether there is only a single RPC_URL. Check that a mismatch alert exists
- **Source**: ethers.js Docs: FallbackProvider; SEAL Frameworks: Infrastructure

### HW3S-05 Split third-party RPC/API keys by environment, restrict origin, alert on quota; separate frontend and backend keys · default Should
- **Tags**: `web3`, `dapp-frontend`
- **Do**: Split Infura/Alchemy/QuickNode keys by environment and service. Bind frontend-exposed keys to an Origin/contract address/method allowlist; bind backend keys to egress IPs and store them in a secrets manager. Set daily quota caps and usage-spike alerts, and rotate keys regularly.
- **Breaks**: A leaked key cannot be used by others to exhaust the quota and cause an outage, and a backend key cannot be used to call high-privilege methods.
- **Applies when**: Uses third-party RPC/indexing/data APIs
- **AWS**: Store backend keys in Secrets Manager. Use a fixed NAT EIP as the provider IP allowlist entry
- **GCP**: Secret Manager + Cloud NAT static egress IP
- **Alibaba Cloud**: KMS Secrets Manager + NAT Gateway with a fixed EIP
- **Self-hosted**: Store keys in Vault/SOPS. Configure the allowlist and spend limit in the provider console
- **Verify**: Scan the repo and frontend build output for RPC keys with gitleaks/trufflehog. Check that the provider console has an allowlist and quota set
- **Source**: Alchemy Docs: Allowlists; Infura Docs: Secure your API key

### HW3S-06 Handle reorgs in indexers/event listeners via the block hash chain, with rollback · default Must
- **Tags**: `indexer`
- **Do**: Store number, hash and parentHash for every processed block. When a new block's parentHash does not match, walk back to the common ancestor and roll back the events and derived balances written in that range. Expose pending/safe/finalized states separately; fund logic reads only finalized (or the chain's equivalent finality).
- **Breaks**: Cuts the path where reorg ghost events are permanently booked, wrong balances are shown, or wrong downstream actions fire.
- **Applies when**: Any custom indexer, event listener or subgraph consumer
- **Self-hosted**: Use the finalized/safe block tag. Keep a block_hash column in tables with rollback logic. Enable reorg handling in frameworks such as The Graph/Ponder/Subsquid
- **Verify**: Run grep -rE 'parentHash|block_hash|reorg|finalized' over indexer code. Create a reorg on a test chain (anvil/hardhat) to verify rollback
- **Source**: Ethereum.org: Proof-of-stake finality; The Graph Docs: Subgraph reorgs

### HW3S-07 Reconcile indexer data against on-chain state regularly · default Should
- **Tags**: `indexer`
- **Do**: On a schedule, sample accounts (and check large holders/contract vaults in full) by reading balanceOf/contract state via RPC at a fixed block number, and compare with indexer-derived values. If drift exceeds a threshold, alert and mark the data untrusted; rebuild from chain if needed.
- **Breaks**: Detects early the wrong public balances caused by missed blocks, double processing, logic bugs or database tampering.
- **Applies when**: Shows balances, points or positions publicly, or drives settlement from indexer data
- **AWS**: EventBridge Scheduler runs the reconciliation job; results go to CloudWatch metrics
- **GCP**: Cloud Scheduler + Cloud Run Job, with Cloud Monitoring alerts
- **Alibaba Cloud**: Function Compute timer trigger + CloudMonitor
- **Self-hosted**: cron/K8s CronJob reconciliation script + Prometheus alerts
- **Verify**: Check that a reconciliation job and alert rules exist. Change one balance in a test database by hand and confirm the alert fires
- **Source**: SEAL Frameworks: Monitoring

### HW3S-08 Give indexer DB write access only to the ingest process; API uses read-only accounts; audit changes · default Should
- **Tags**: `indexer`, `postgres`
- **Do**: Only the ingest service holds the write account. Public APIs and admin backends use read-only replica accounts. Ops must not UPDATE balance tables directly; corrections go through auditable scripts. Enable database audit logs.
- **Breaks**: SQL injection in the API layer or a leaked admin account cannot directly tamper with balance/state data, and any tampering is traceable.
- **Applies when**: An off-chain database holds publicly shown data such as user balances, positions or verification results
- **AWS**: Separate roles with RDS IAM authentication. Give the API a read replica. Enable Database Activity Streams/pgaudit
- **GCP**: Cloud SQL IAM database users + read replica. Enable pgaudit
- **Alibaba Cloud**: Separate RDS account privileges + SQL audit (Database Audit)
- **Self-hosted**: PostgreSQL GRANT per role + pgaudit
- **Verify**: Check whether the DB user configured for the API service has INSERT/UPDATE privileges (\dp). Confirm audit logging is on
- **Source**: PostgreSQL Docs: GRANT; pgaudit

### HW3S-09 Manage relayer/keeper nonces with a single persisted writer · default Should
- **Tags**: `relayer`, `signer`
- **Do**: Each sending address has exactly one nonce allocator (a single instance, or a distributed lock plus a database sequence). Persist nonces and pending transactions. Replace stuck transactions with a higher fee (same nonce) per policy. Do not let multiple instances each call getTransactionCount(pending) and send concurrently.
- **Breaks**: Avoids nonce conflicts that drop replaced transactions, execute twice or block the queue forever, and stops attackers from disabling the keeper with stuck transactions.
- **Applies when**: Relayers, keepers, bots or withdrawal services that send transactions automatically from the backend
- **AWS**: Allocate nonces with DynamoDB conditional writes or RDS row locks
- **GCP**: Firestore transactions / Cloud SQL row locks
- **Alibaba Cloud**: RDS row locks / Tair distributed locks
- **Self-hosted**: An OpenZeppelin Defender Relayer-style solution or a custom nonce manager. Use Redis Redlock with caution
- **Verify**: Run grep -rE 'getTransactionCount|nonce' over sending code and confirm no replicas fetch nonces without a lock. Check Deployment replicas
- **Source**: OpenZeppelin Docs: Relayers; Ethereum.org: Transactions

### HW3S-10 Cap gas price, per-transaction and daily spend for auto-sending services; alert on balance · default Should
- **Tags**: `relayer`, `signer`, `hot-wallet`
- **Do**: Configure caps on maxFeePerGas/maxPriorityFeePerGas and on per-transaction gasLimit. Track daily gas spend per address and stop sending when it exceeds the limit. Fund hot wallets with only what operations need and alert on low balance.
- **Breaks**: Prevents gas spikes, maliciously triggered transaction floods or logic loops from draining relayer funds (gas griefing).
- **Applies when**: Relayers, meta-tx gas sponsoring, keepers, liquidation bots
- **AWS**: CloudWatch custom metrics + alarms
- **GCP**: Cloud Monitoring
- **Alibaba Cloud**: CloudMonitor
- **Self-hosted**: Export gas spend and balance metrics to Prometheus
- **Verify**: Run grep -rE 'maxFeePerGas|gasLimit|gasPrice' to check for hard-coded caps. Check the spend alert rules
- **Source**: OpenZeppelin Docs: Relayers

### HW3S-11 Relayers sign only allowlisted target contract + function selector calldata, simulated first · default Must
- **Tags**: `relayer`, `signer`
- **Do**: Sponsoring/relay services validate the to address, function selector and key parameter ranges (amount, recipient) of user requests. Reject arbitrary calldata, delegatecall, and approve/permit to unknown addresses. Before signing, simulate with eth_call and check balance changes.
- **Breaks**: Cuts the path where an attacker tricks the relayer into using its privileged address or sponsor balance for arbitrary calls (moving assets out, granting approvals to the attacker).
- **Applies when**: Meta-transaction relayers, ERC-4337 bundlers/paymasters, generic backend tx submission APIs
- **Self-hosted**: Policy-layer allowlist + Tenderly/anvil fork simulation. Keep the Paymaster's validatePaymasterUserOp consistent with the off-chain policy
- **Verify**: Run grep -rE 'sendTransaction|signTransaction' to find signing entry points and confirm a to/selector allowlist check and simulation precede them
- **Source**: OpenZeppelin Docs: Relayers; ERC-4337

### HW3S-12 Send liquidation, arbitrage and large ops transactions via private channels, not the public mempool · default Should
- **Tags**: `evm`, `relayer`, `signer`, `onchain-admin`
- **Do**: For transactions prone to front-running (liquidations, oracle updates, large swaps, contract initialization/upgrades), use Flashbots Protect, MEV-Share or the chain's private submission channel. Set slippage and deadline.
- **Breaks**: Reduces the impact of front-running, sandwich attacks and front-running initialize in the public mempool.
- **Applies when**: Keepers/bots/deploy scripts on EVM mainnet or any chain with a public mempool
- **Self-hosted**: Flashbots Protect RPC, MEV Blocker. Deploy scripts complete initialize in the same transaction as deploy
- **Verify**: Check whether the RPC URL used to send transactions is a private channel. Grep deploy scripts for a separate initialize call after deploy
- **Source**: Flashbots Docs: Protect; Flashbots Docs: MEV-Share

### HW3S-13 Aggregate price feeds from multiple sources with a minimum valid source count · default Must
- **Tags**: `oracle`
- **Do**: Use at least 3 independent sources (different exchanges/aggregators). Take the median, or weight after removing outliers. If valid sources fall below the minimum, do not push a price; do not fall back to a single remaining source.
- **Breaks**: Manipulating one exchange's price or compromising one API cannot write directly into the on-chain price.
- **Applies when**: The project operates its own oracle/price-feed keeper
- **Self-hosted**: Prefer decentralized feeds such as Chainlink. For custom builds, implement median + minSources
- **Verify**: Read the feed code to confirm the minimum source count and median logic. Disconnect two sources and test whether pushing stops
- **Incident**: Mango Markets 2022 price manipulation (a single market's price was pumped and then used for collateral valuation).
- **Source**: Chainlink Docs: Data Feeds; Chainlink Docs: Selecting Quality Data Feeds

### HW3S-14 Price deviation circuit breaker and staleness checks (pusher and consumer) · default Must
- **Tags**: `oracle`
- **Do**: Pusher: if a new price deviates from the previous round or a reference source beyond a threshold, pause and require manual confirmation. Consumer (off-chain services reading on-chain feeds): check that updatedAt is within the feed's heartbeat plus a buffer and that answer>0; on L2, check the sequencer uptime feed first.
- **Breaks**: Stops wrong or stale prices from driving liquidations, withdrawal valuation or settlement.
- **Applies when**: Off-chain services push or consume prices
- **Self-hosted**: Configure heartbeat/deviation per feed; do not hard-code one shared value
- **Verify**: Run grep -rE 'latestRoundData|updatedAt|heartbeat' to confirm a staleness check exists. Check alerts
- **Source**: Chainlink Docs: Selecting Quality Data Feeds; Chainlink Docs: L2 Sequencer Uptime Feeds

### HW3S-15 Isolate the price-fetching process from the feed signing key · default Should
- **Tags**: `oracle`, `signer`
- **Do**: The process that fetches external APIs holds no signing key; it only hands structured prices to a separate signing service. The signing service re-checks range/deviation before signing. The key lives in KMS/HSM and the signing service has no internet egress.
- **Breaks**: If the fetching process is compromised while parsing external data, the attacker cannot get the feed key to sign arbitrary prices.
- **Applies when**: Custom signed price feeds (push or pull oracles)
- **AWS**: The signing service uses a KMS asymmetric key (ECC_SECG_P256K1); grant kms:Sign only to that service's IAM role
- **GCP**: Cloud KMS secp256k1 + a dedicated service account
- **Alibaba Cloud**: KMS asymmetric key + a dedicated RAM role
- **Self-hosted**: HSM/Vault Transit. Run the two processes on different hosts, or under different UIDs with network policies
- **Verify**: Check whether the fetching service's IAM/environment variables contain a private key or kms:Sign permission
- **Source**: Chainlink Docs: Data Feeds; SEAL Frameworks: Wallet Security

### HW3S-16 No single organization may control the bridge/validator signing threshold; expire temporary grants · default Must
- **Tags**: `bridge`, `custody`
- **Do**: Distribute signers across independent organizations and people so that no entity (including the project itself) holds threshold-many keys, and set the threshold to at least 2/3. Give every delegated signing, allowlist or temporary delegation an expiry and revoke it automatically on expiry. Audit the signer list quarterly.
- **Breaks**: Cuts the attack chain where breaching one company's internal network yields enough threshold signatures (the Ronin and Harmony pattern).
- **Applies when**: Cross-chain bridges, multisig validator sets, MPC custody
- **Self-hosted**: Document the signer list (organization, person, device, location). Compare the on-chain threshold with the list regularly
- **Verify**: Read the on-chain validator/multisig config and count the signers each organization controls. Check for unrevoked temporary grants
- **Incident**: Ronin 2022: Sky Mavis controlled 4 of 9 validators, and a temporary signing grant from Axie DAO was never revoked; the attacker reached 5/9 and stole about $620M. Harmony 2022: the Horizon bridge 2-of-5 multisig was compromised for about $100M.
- **Source**: Ronin Network: Back to Building: Ronin Security Breach Postmortem (2022); Harmony Horizon Bridge incident 2022; SEAL Frameworks: Multisig for Protocols

### HW3S-17 Diversify validator/signer infrastructure; no single cloud, account or person in control · default Should
- **Tags**: `bridge`, `custody`
- **Do**: Spread validator nodes and signing keys across different cloud providers, cloud accounts and regions, and assign ops access to different people. No single person or admin of one cloud account may reach all MPC/multisig shares.
- **Breaks**: Losing one cloud account to takeover, or one person going missing or being coerced, does not take out all signers or all availability at once.
- **Applies when**: Bridges, validator networks, MPC custody
- **AWS**: Put different nodes in different AWS Organizations accounts and restrict cross-account access with SCPs
- **GCP**: Different projects/organizations with separate admins
- **Alibaba Cloud**: Different main accounts / Resource Directory member accounts
- **Self-hosted**: Hybrid cloud + own data center; client diversity
- **Verify**: List the cloud account, region and admins of each signing node and confirm there is no single point
- **Incident**: Multichain 2023: the MPC nodes and keys were in practice controlled by the CEO alone. After he was detained, about $126M in assets moved abnormally and the service stopped.
- **Source**: Multichain incident 2023; SEAL Frameworks: Infrastructure

### HW3S-18 Monitor bridge/vault outflows in real time and pause automatically on anomalies · default Must
- **Tags**: `bridge`, `custody`
- **Do**: Monitor large contract outflows, cumulative outflows over short windows and changes to the signer set. Past a threshold, automatically call pause (with a dedicated guardian key) and page on-call. Do not rely on user reports for detection.
- **Breaks**: Cuts detection time after a theft from days to minutes and limits the size of the loss.
- **Applies when**: Bridges, vaults and custody contracts holding user funds
- **Self-hosted**: OpenZeppelin Monitor/Forta/Hypernative or similar + PagerDuty. The guardian key has only pause permission
- **Verify**: Check alert rules and pause drill records. Run one automatic pause drill on testnet
- **Incident**: Ronin 2022: the theft was discovered only 6 days later, when a user's withdrawal failed.
- **Source**: Ronin Network: Back to Building: Ronin Security Breach Postmortem (2022); SEAL Frameworks: Monitoring; SEAL Frameworks: Incident Management

### HW3S-19 Credit deposits by chain finality and amount tier; keep credits reversible · default Must
- **Tags**: `custody`
- **Do**: Configure a confirmation count per chain or use the finalized tag, with more confirmations for large amounts. Store the block hash with each credit and reverse it if a reorg is detected. Funds cannot be withdrawn before confirmation.
- **Breaks**: Cuts the attack chain where a reorg or double spend turns an unfinalized deposit into withdrawable balance.
- **Applies when**: Backend deposit systems for exchanges, wallets, payments, games and similar
- **Self-hosted**: Maintain confirmations per chain in a config table. Reuse the indexer rollback logic for reorg detection
- **Verify**: Run grep -rE 'confirm|CONFIRMATIONS|finalized' over deposit code and confirm each chain is configured separately
- **Incident**: Ethereum Classic 2019/2020: several 51% attacks led to double-spent deposits at exchanges.
- **Source**: Ethereum.org: Proof-of-stake finality

### HW3S-20 Recognize deposits only by official contract address, success status and expected event · default Must
- **Tags**: `custody`
- **Do**: Identify token deposits by token contract address, not symbol. Check that the receipt has status=1. Check the emitter address of the parsed Transfer event. For native-coin internal transfers, use traces and reconcile them. Do not credit failed transactions or fake tokens.
- **Breaks**: Cuts the attack chain where fake token contracts, failed transactions or forged events create fake deposit balances.
- **Applies when**: Backend deposit systems
- **Self-hosted**: Token allowlist table (chainId + contract address)
- **Verify**: Run grep -rE 'symbol|receipt.status|log.address' to check the recognition logic. Test that a deposit of a same-named fake token is not credited
- **Incident**: In 2018-2019, several exchanges were hit by "fake deposit" attacks on EOS/USDT and others (disclosed by SlowMist and others).
- **Source**: SlowMist: Exchange fake deposit vulnerability reports

### HW3S-21 Withdrawal risk controls: limits, new-address cooldown, two-person review for large amounts · default Must
- **Tags**: `custody`, `hot-wallet`
- **Do**: Set limits per transaction, per day and per user. Put new withdrawal addresses on a cooldown (for example 24h) with a second verification. Send amounts over a threshold to manual review that two different people must approve. Re-check risk rules in the signing service, not only at the API layer.
- **Breaks**: If an account is stolen or the admin backend is breached, the attacker cannot empty the hot wallet in one go.
- **Applies when**: Centralized withdrawal systems, custodial wallets
- **Self-hosted**: A policy engine verifies the approval record signatures before signing
- **Verify**: Check whether the signing service independently verifies limits and approvals. Try to call the signing service directly, bypassing the API
- **Source**: SEAL Frameworks: Wallet Security

### HW3S-22 Continuously reconcile on-chain balances with the internal ledger; freeze withdrawals on mismatch · default Must
- **Tags**: `custody`
- **Do**: At least hourly, compare hot/cold wallet on-chain balances with the balances the ledger expects (including in-flight amounts). If the difference exceeds a threshold, pause withdrawals automatically and alert.
- **Breaks**: Stops losses early when the ledger is tampered with, deposits are double-credited or the hot wallet is stolen from.
- **Applies when**: Any funds system with an internal ledger
- **Self-hosted**: Reconciliation job + alerts + withdrawal switch
- **Verify**: Check the reconciliation schedule and its link to the switch. Simulate a mismatch and see whether withdrawals freeze
- **Source**: SEAL Frameworks: Monitoring

### HW3S-23 Make contract compile/verify services reproducible and record every input · default Must
- **Tags**: `build-service`, `ci`
- **Do**: Pin build images by digest (including Rust/solc toolchain versions), use Cargo.lock/lockfiles with --locked, and lock source by commit and content hash. Artifact metadata records the image digest, toolchain, command line, lockfile hash and source hash, so a third party can replay the build and get the same Wasm/bytecode.
- **Breaks**: Lets anyone independently reproduce or refute verification results, and reduces the impact of a compromised build service forging results.
- **Applies when**: Source verification, build-as-a-service, CI publishing contract artifacts
- **AWS**: Enable tag immutability on ECR and reference images by digest
- **GCP**: Artifact Registry immutable tags
- **Alibaba Cloud**: ACR Enterprise Edition immutable images
- **Self-hosted**: docker pull image@sha256:...; cargo build --locked
- **Verify**: Run grep -rE 'FROM .*:latest|image: .*:[a-z]' to find images not pinned by digest; grep '--locked'
- **Source**: Reproducible Builds: Definition; SLSA: Build Requirements; Stellar SEP-0055: Contract build verification

### HW3S-24 Build cache/result keys cover every input and canonical encoding preserves semantic order · default Must
- **Tags**: `build-service`
- **Do**: Serialize source hash, lockfile, image digest, toolchain, all build options and environment deterministically into the cache key. Sort only collections that are semantically unordered; keep order-sensitive parameters (cargo arguments other than feature order, RUSTFLAGS, profile overrides, multi-value options) in their original order. On a cache hit, still record and publish the actual requested recipe.
- **Breaks**: Stops different recipes from mapping to the same cache entry and the wrong build recipe being published.
- **Applies when**: Build/verification services with caching or deduplication
- **Self-hosted**: key = sha256(canonical_json(inputs)), with unit tests: changing any input must change the key
- **Verify**: Run grep -rE 'sort\(|sorted\(' over cache key generation code. Write property tests: change parameter order/values and assert the key matches the result recipe
- **Incident**: This project's OtterSec audit, High: the build cache key sorted options, which led to publishing the wrong recipe.
- **Source**: SLSA: Provenance

### HW3S-25 Do not share private-source builds across tenants via dedup; result visibility follows the requester · default Must
- **Tags**: `build-service`, `multi-tenant`
- **Do**: Include tenant/submitter identity and source visibility in the dedup key. Private-source builds are visible only to their owner; public results require the owner to publish explicitly. Before attaching a new request to an existing build, check that the requester has access to the source.
- **Breaks**: Cuts the path where an attacker submits the same hash/recipe, attaches to someone else's private-source build and exposes its source.
- **Applies when**: Multi-tenant builds, source verification, compile-as-a-service
- **AWS**: S3 per-tenant prefixes + IAM conditions/ABAC isolation
- **GCP**: GCS per-tenant buckets/prefixes + IAM Conditions
- **Alibaba Cloud**: OSS per-tenant prefixes + RAM policies
- **Self-hosted**: Row-level security in the database layer (PostgreSQL RLS)
- **Verify**: Submit the same private source from two test tenants and confirm the second cannot read the first's source or results
- **Incident**: This project's OtterSec audit, High: build deduplication let an attacker attach to another user's private-source build and make it public.
- **Related**: HW3S-36, HW3S-37 (uploads and public records across the same tenant boundary)
- **Source**: OWASP: Multi-Tenant Security Cheat Sheet

### HW3S-26 Build nodes running user code hold no result signing/publishing rights; an independent verifier signs · default Must
- **Tags**: `build-service`, `untrusted-code`
- **Do**: Build workers only write artifacts to isolated storage. An independent verifier (which runs no user code) recomputes the Wasm hash, compares it with the on-chain code hash, signs an attestation with a KMS key only the verifier can use, and writes it to the results store. Build nodes have no write access to the results store, no ECR push permission and no access to that KMS key.
- **Breaks**: Even if a build container escapes and obtains host and instance credentials, it cannot forge verified results or push malicious images.
- **Applies when**: Source verification services, any service that publishes build conclusions
- **AWS**: The Batch/ECS build task role can write only to this job's artifact prefix. The verifier uses a separate account/role holding kms:Sign and results-table write access. Only the CI role can push to ECR
- **GCP**: Use different service accounts/projects for build and verification
- **Alibaba Cloud**: Different RAM roles/accounts
- **Self-hosted**: Sign attestations with in-toto/Sigstore cosign. Run verifier and workers on different hosts
- **Verify**: Check whether the build task IAM role policy includes kms:Sign, dynamodb/rds writes or ecr:PutImage. An attempt to write the results store from a build node should fail
- **Incident**: This project's OtterSec audit, Critical: a build-chain escape via docker.sock obtained EC2 root, IMDS and ECR credentials and could forge verification results.
- **Source**: SLSA: Build Requirements (isolated, provenance unforgeable); in-toto Specification; Sigstore Docs: cosign attest

### HW3S-27 Presigned upload URLs: one key per job, short expiry, never visible to user code · default Must
- **Tags**: `build-service`, `untrusted-code`, `object-storage`
- **Do**: A runner outside the build container uploads artifacts. Restrict presigned URLs to a single object key, method, Content-Type and size, with an expiry in minutes. Do not pass them via environment variables or arguments into containers that run user code, and redact them from logs.
- **Breaks**: Even if user code reads the environment or logs, it cannot get upload credentials that overwrite others' results or arbitrary prefixes.
- **Applies when**: Build/verification services that return results through object storage presigned URLs
- **AWS**: Set ExpiresIn and a Content-Length condition on S3 presigned PUTs, or use a presigned POST policy restricting key and content-length-range
- **GCP**: Set expiration and x-goog-content-length-range on GCS V4 signed URLs
- **Alibaba Cloud**: Set a short Expires on OSS signed URLs; restrict key and size with a PostObject policy
- **Self-hosted**: Same for MinIO presigned URLs
- **Verify**: Run grep -rE 'presign|generate_presigned|signedUrl|ExpiresIn' to check expiry and how URLs are passed. Inside the build container, env | grep -i url should return nothing
- **Incident**: This project's OtterSec audit, High: --env=NAME inherited runner environment variables and leaked the presigned upload URL.
- **Source**: AWS Docs: Sharing objects with presigned URLs; Google Cloud Docs: Signed URLs; Alibaba Cloud OSS Docs: Signed URLs

### HW3S-28 Build API env options accept only explicit NAME=VALUE with allowlisted names · default Must
- **Tags**: `build-service`, `untrusted-code`
- **Do**: Reject the --env=NAME form, which inherits the value from the runner. Allow only predefined names (for example a restricted subset of RUSTFLAGS). The request must supply the value explicitly, and it is included in the cache key and the public recipe.
- **Breaks**: Stops users from reading credentials, URLs and internal config in the runner process through build parameters.
- **Applies when**: Build services that turn user parameters into docker run/cargo arguments
- **Self-hosted**: Allowlist in the argument parsing layer + reject env entries without an equals sign
- **Verify**: Run grep -rE '\-\-env|-e |env=' over build argument assembly code. Submitting --env=AWS_ACCESS_KEY_ID should be rejected
- **Incident**: This project's OtterSec audit, High: --env=NAME inherited the runner environment and leaked the presigned URL.
- **Related**: HUNT-16 (same control seen from another layer; report it once and reference the others)
- **Source**: Docker Docs: docker run --env

### HW3S-29 Bind verification results to on-chain code/Wasm hash and observed height; re-verify after upgrades · default Must
- **Tags**: `build-service`
- **Do**: Key verified records by (network, contract address, Wasm hash, observed ledger/block), and compare with the current on-chain hash at display time. Within one verification, read the deployed code once at a single ledger and derive **every** check from that snapshot: the build-environment and source-binding metadata, the Wasm hash the rebuild is compared with, and the hash the result is published under. If the contract's executable changes between submission and publication, discard the run and start again. Listen for upgrade events (Soroban instance executable change, EVM Upgraded event) and withdraw old results when the hash changes.
- **Breaks**: Stops a verified result for old source from being wrongly attached to new code during or after a contract upgrade.
- **Applies when**: Source verification, block explorers, audit result displays
- **Self-hosted**: Do the comparison as the last step before publishing, and read the on-chain hash once at submission and once at publication
- **Verify**: Grep the results table schema for wasm_hash/ledger. Trace each on-chain read in the pipeline (metadata, source binding, verdict, publish) and confirm they use the same snapshot or ledger sequence, not separate fresh reads. Upgrade a contract on testnet between submission and verdict and confirm the job is restarted or rejected, and that an upgrade after publication makes the verified badge disappear. Partial credit is not-met: keying results by Wasm hash alone does not cover checks that read the deployment at different times
- **Incident**: This project's OtterSec audit: a contract upgrade in progress caused verification results to be bound to the wrong source.
- **Source**: Stellar Docs: Upgrading Wasm bytecode for a deployed contract; EIP-1967: Proxy Storage Slots

### HW3S-30 Off-chain signature authorization APIs check domain, chain ID, nonce and expiry · default Must
- **Tags**: `web3`, `api`
- **Do**: EIP-712 messages include chainId and verifyingContract. SIWE (EIP-4361) checks domain, uri, chainId, nonce and expirationTime. The server generates nonces that are single-use and short-lived. Signed messages must not carry generic authorization (permit) semantics that can be repurposed.
- **Breaks**: Stops cross-site, cross-chain and cross-contract signature replay and reuse of expired signatures.
- **Applies when**: Wallet login, off-chain orders, off-chain authorization credentials
- **Self-hosted**: siwe library verify({domain, nonce}). Store nonces in Redis with a TTL and delete them atomically
- **Verify**: grep -rE 'verifyTypedData|SiweMessage|nonce|expirationTime'. Replaying the same signature should fail
- **Source**: EIP-712; EIP-4361: Sign-In with Ethereum

### HW3S-31 Tiered API gateway rate limits by address/IP/key; separate quotas for expensive endpoints · default Should
- **Tags**: `web3`, `api`
- **Do**: Set per-identity quotas and concurrency caps on endpoints that trigger on-chain simulation, builds, signing or notifications, with stricter limits for unauthenticated requests. When a quota runs out, return 429 and alert.
- **Breaks**: Reduces the impact of attackers using request floods to exhaust RPC quota, build compute or relayer funds.
- **Applies when**: Public off-chain APIs
- **AWS**: API Gateway usage plans + WAF rate-based rules
- **GCP**: API Gateway/Apigee quotas + Cloud Armor
- **Alibaba Cloud**: API Gateway throttling + WAF
- **Self-hosted**: Kong/Envoy rate limit
- **Verify**: Check the gateway config for separate quotas on build/simulation endpoints. Load-test to confirm 429
- **Source**: OWASP API Security Top 10 2023: API4 Unrestricted Resource Consumption

### HW3S-32 Base critical decisions on on-chain state; pause dependent services on upgrade/permission events · default Should
- **Tags**: `onchain-admin`, `build-service`, `indexer`
- **Do**: Before releasing funds, unlocking or granting permissions, read live on-chain state instead of trusting only off-chain caches. Subscribe to Upgraded/AdminChanged/OwnershipTransferred events (for Soroban, the equivalent upgrade and admin-change events). When one fires, pause related automation and manually confirm ABI/logic compatibility.
- **Breaks**: Prevents off-chain services from continuing on old assumptions after a contract upgrade or permission change and releasing funds wrongly.
- **Applies when**: Off-chain services depend on upgradeable contracts
- **Self-hosted**: Event monitoring + service kill switch
- **Verify**: Check that upgrade events are subscribed and wired to a kill switch. Run an upgrade drill on testnet
- **Source**: EIP-1967: Proxy Storage Slots; SEAL Frameworks: Monitoring

### HW3S-33 Harden dApp frontend domain/DNS/CDN accounts and monitor frontend artifact changes · default Should
- **Tags**: `dapp-frontend`
- **Do**: Use a registrar lock, DNSSEC, hardware MFA on DNS/CDN accounts and least-privilege API tokens. Monitor frontend build artifact hashes and enforce CSP to detect injected wallet-draining scripts.
- **Breaks**: Cuts the attack chain where hijacked DNS or CDN injects malicious approval requests into the user-facing frontend.
- **Applies when**: The project has a user-facing dApp frontend
- **AWS**: Route 53 domain lock + DNSSEC. CloudFront + S3 Object Lock versions
- **GCP**: Cloud DNS DNSSEC
- **Alibaba Cloud**: Alibaba Cloud DNS DNSSEC + domain security lock
- **Self-hosted**: Cloudflare API tokens scoped per zone with least privilege. External monitoring compares page script hashes
- **Verify**: Check whois for clientTransferProhibited; dig +dnssec; check the scope of CDN token permissions
- **Incident**: BadgerDAO 2021: an abused Cloudflare API key was used to inject a malicious script, about $120M lost. Curve 2022: DNS hijack.
- **Source**: SEAL Frameworks: Infrastructure (DNS); BadgerDAO incident 2021; Curve Finance DNS hijack 2022

### HW3S-34 Do not use addresses from weak-randomness vanity tools such as Profanity; migrate existing ones now · default Must
- **Tags**: `web3`
- **Do**: Generate ops, treasury, deployer and bot addresses only with standard wallets/HSMs. Inventory existing addresses for ones generated by Profanity or similar tools; if found, move assets and permissions and retire them.
- **Breaks**: Cuts the attack chain of brute-forcing private keys from public keys.
- **Applies when**: The project uses vanity addresses
- **Self-hosted**: Document the address generation process
- **Verify**: Inventory how and when every operational address was generated. Search the repo with grep -ri profanity
- **Incident**: Wintermute 2022: the private key of a Profanity-generated vanity admin address was recovered, about $160M lost.
- **Source**: 1inch: A vulnerability disclosed in Profanity (2022); Wintermute incident 2022

### HW3S-35 Contract upgrade/initialization ops: fork simulation, two-person review, post-upgrade invariant monitoring · default Should
- **Tags**: `onchain-admin`
- **Do**: For every upgrade, run the same transaction on a mainnet fork and run invariant checks (for example trusted root, owner, key parameters). A second person reviews the transaction data and simulation results. Increase monitoring for 24h after go-live.
- **Breaks**: Reduces the risk of a routine upgrade misconfiguring a key parameter so that anyone can withdraw.
- **Applies when**: The project operates upgradeable contracts
- **Self-hosted**: Foundry/anvil fork, Tenderly simulation. Safe transaction review
- **Verify**: Check the upgrade runbook and the simulation record of the most recent upgrade
- **Incident**: Nomad 2022: a routine upgrade set the trusted root to 0x00, so every message was treated as proven, and about $190M was drained by a crowd.
- **Source**: Nomad Bridge incident 2022; SEAL Frameworks: Multisig for Protocols

### HW3S-36 Bind uploads and staged objects to the submitter; check ownership on every reuse · default Must
- **Tags**: `build-service`, `multi-tenant`, `api`
- **Do**: Record the submitter (account or API key) and the visibility on every upload, staged archive and upload ID when it is created. Any later request that references an upload ID, staged object or rebuild must come from the same submitter, and must not widen its visibility (private to public). Treat upload IDs as handles, not as secrets: knowing one must not grant access.
- **Breaks**: Stops a leaked or guessed upload ID from being reused in a new job that marks another user's private source as public and publishes it.
- **Applies when**: Services that accept uploads and refer to them later by ID (build and verification services, file processing, multi-step submissions)
- **AWS**: Store owner and visibility as S3 object tags or in the database row keyed by the upload ID; deny cross-owner reuse in the service, not only through presigned URL secrecy
- **Self-hosted**: Same rule in the application database: uploads(id, owner, visibility, created_at); check owner on every lookup
- **Verify**: Grep the job-creation path for upload or staged-object lookups and confirm each one compares the owner with the caller. As a second user, submit a job that references the first user's private upload ID and expect a rejection
- **Incident**: This project's OtterSec audit (suggestion): uploads were not bound to the submitter, so a leaked upload ID could be reused in a new job that published the private source.
- **Related**: HW3S-25 (same tenant boundary on rebuild deduplication)
- **Source**: OWASP API Security Top 10 2023 API1:2023 Broken Object Level Authorization; OWASP Authorization Cheat Sheet

### HW3S-37 Keep private submissions' source location and credentials out of public records · default Should
- **Tags**: `build-service`, `multi-tenant`, `pii`
- **Do**: When a submission is private, do not write its source URL, repository path, branch, presigned links or any credential-bearing URL into public reports, status records, logs that users can read, or archives. Store them only where the submitter and operators can read them, and strip userinfo and query strings from any URL that must be shown.
- **Breaks**: Stops the public result from leaking where the private source lives, including access tokens embedded in URLs.
- **Applies when**: Services that publish results for submissions that may be private
- **Self-hosted**: A single serializer for public records with an allowlist of fields; a test that a private submission's public record contains no source location
- **Verify**: Submit a private job with a source URL that contains a token and a query string; check the public report, the status API and the build log for any part of that URL
- **Incident**: This project's OtterSec audit (suggestion): the public report and status record disclosed the submitted source location regardless of the privacy setting.
- **Related**: HW3S-25, HW3S-36
- **Source**: OWASP API Security Top 10 2023 API3:2023 Broken Object Property Level Authorization; OWASP Logging Cheat Sheet
