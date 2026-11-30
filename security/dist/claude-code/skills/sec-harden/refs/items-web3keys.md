# Web3 signing keys

Items `HW3K-01`…`HW3K-20`. Format: [index.md](index.md). Default levels follow [prioritization.md](prioritization.md).

### HW3K-01 Never put on-chain private keys in env vars, code, config files, CI variables or images · default Must
- **Tags**: `web3`
- **Do**: Deployer, admin, hot wallet, relayer, keeper and oracle private keys or mnemonics must never exist as PRIVATE_KEY=0x... . Sign at runtime by calling a KMS/HSM/MPC signing service, and use a hardware wallet or KMS signer in deploy scripts.
- **Breaks**: Breaks the most common Web3 loss chain: host/container/CI compromised → env vars or files read → funds drained or contracts taken over directly.
- **Applies when**: Web3 projects
- **AWS**: Use an AWS KMS signer with ethers/viem (for example @aws-sdk/client-kms + a KMS signing adapter)
- **GCP**: Cloud KMS signer
- **Alibaba Cloud**: KMS asymmetric key signer
- **Self-hosted**: Foundry cast/forge --ledger or --trezor; Ledger plugin for Hardhat; Foundry keystore (cast wallet import, encrypted storage) for development only
- **Verify**: grep -rnE '(PRIVATE_KEY|MNEMONIC|SEED_PHRASE|DEPLOYER_KEY)\s*=|0x[a-fA-F0-9]{64}' --exclude-dir=node_modules .; grep -rn 'accounts:\s*\[process.env' hardhat.config.*; check whether any CI secret name contains PRIVATE_KEY
- **Source**: CCSS v9.0 Key Storage; CCSS v9.0 Key Usage; OWASP Secrets Management Cheat Sheet

### HW3K-02 Sign server-side with non-exportable secp256k1 keys in KMS/HSM · default Must
- **Tags**: `signer`, `hot-wallet`, `relayer`
- **Do**: Create secp256k1 signing keys in KMS for relayers, keepers and hot wallets. The application holds only kms:Sign permission and converts the DER signature to Ethereum r/s/v. Keys are generated inside the HSM and cannot be exported.
- **Breaks**: If the application host is compromised, the attacker can only borrow the signing capability until detected. They cannot copy the private key and control the address permanently.
- **Applies when**: Web3 projects with automated server-side signing
- **AWS**: AWS KMS KeySpec=ECC_SECG_P256K1, KeyUsage=SIGN_VERIFY; IAM grants only kms:Sign and kms:GetPublicKey on that key ARN
- **GCP**: Cloud KMS algorithm EC_SIGN_SECP256K1_SHA256, protection level HSM; grant roles/cloudkms.signer (on that key only)
- **Alibaba Cloud**: KMS asymmetric key KeySpec=EC_P256K, usage SIGN/VERIFY, on a dedicated KMS/HSM instance
- **Self-hosted**: HSM (YubiHSM/Thales/Utimaco) or Web3Signer with a Vault/HSM backend
- **Verify**: aws kms describe-key --key-id X --query 'KeyMetadata.[KeySpec,KeyUsage,Origin]'; gcloud kms keys describe K --keyring R --location L --format='value(versionTemplate.algorithm,versionTemplate.protectionLevel)'
- **Source**: AWS Web3 Blog: Use Key Management Service (AWS KMS) to securely manage Ethereum accounts: Part 1; AWS KMS documentation: Key spec reference (ECC_SECG_P256K1); Google Cloud KMS documentation: Key purposes and algorithms; CCSS v9.0 Key Storage

### HW3K-03 Scope KMS signing permissions tightly by key and identity; no broad key policies · default Must
- **Tags**: `signer`, `hot-wallet`, `relayer`
- **Do**: Each signing key allows only one signing service role to call Sign. Forbid kms:* and Principal "*". Application roles must not be able to change the key policy, import key material or schedule deletion.
- **Breaks**: If another service is compromised, it cannot borrow the hot wallet or admin key to sign.
- **Applies when**: Uses KMS signing
- **AWS**: Key policy lists only kms:Sign/kms:GetPublicKey for the signing service role ARN, optionally with an aws:SourceVpce condition; SCP restricting kms:PutKeyPolicy, kms:ScheduleKeyDeletion
- **GCP**: Put signing keys in a separate project and grant roles/cloudkms.signer at the key level; wrap KMS in VPC Service Controls
- **Alibaba Cloud**: KMS key policy + RAM policy limiting kms:AsymmetricSign to specific keys
- **Self-hosted**: Per-key access policies in Vault/Web3Signer
- **Verify**: aws kms get-key-policy --key-id X --policy-name default; gcloud kms keys get-iam-policy K --keyring R --location L
- **Source**: AWS KMS documentation: Key policies in AWS KMS; CCSS v9.0 Key Material Access; CCSS v9.0 Key Usage

### HW3K-04 Transfer contract owner/admin/upgrade rights to a multisig right after deployment · default Must
- **Tags**: `onchain-admin`
- **Do**: As the last step of the deploy script, transfer the Ownable owner, AccessControl DEFAULT_ADMIN_ROLE and proxy ProxyAdmin/UUPS upgrade rights to a Safe multisig, and revoke every role held by the deployer EOA. Assert this in tests or deploy checks.
- **Breaks**: A leaked deployer key (common on CI and developer machines) can no longer upgrade contracts or call privileged functions to drain funds.
- **Applies when**: Web3 projects deploying contracts with privileged roles
- **Self-hosted**: transferOwnership(safe); grantRole(DEFAULT_ADMIN_ROLE, safe) then renounceRole(DEFAULT_ADMIN_ROLE, deployer); with Ownable2Step, the multisig calls acceptOwnership
- **Verify**: cast call CONTRACT 'owner()(address)' should return the Safe address; cast call CONTRACT 'hasRole(bytes32,address)(bool)' 0x0000000000000000000000000000000000000000000000000000000000000000 DEPLOYER should return false; grep -rn 'transferOwnership\|renounceRole' script/ deploy/
- **Source**: Safe documentation (Safe Smart Account); OpenZeppelin Contracts documentation: Access Control; CCSS v9.0 Wallet Creation

### HW3K-05 Design multisig thresholds and signers: M-of-N, separate devices, separate people · default Must
- **Tags**: `onchain-admin`, `custody`
- **Do**: Production multisigs use at least 3/5 or 2/3 depending on the funds at stake. Signers use hardware wallets and are spread across different people and locations. Nobody may hold more than one signer key. Define the signing boundary between the customer and the contractor team at handover.
- **Breaks**: A single compromised signer device or a single bad actor cannot execute privileged transactions.
- **Applies when**: Uses a multisig to manage contracts or funds
- **Self-hosted**: Set the threshold in Safe{Wallet}; every signer is a hardware wallet address (Ledger/Trezor/Keystone or similar)
- **Verify**: cast call SAFE 'getThreshold()(uint256)'; cast call SAFE 'getOwners()(address[])' and check against the signer list
- **Source**: Safe documentation (Safe Smart Account / Safe{Wallet}); CCSS v9.0 Wallet Creation; CCSS v9.0 Key Material Access

### HW3K-06 Verify transaction data independently before signing multisig transactions (prevent blind signing / front-end tampering) · default Must
- **Tags**: `onchain-admin`, `custody`
- **Do**: Before signing each multisig transaction, check to/value/data and the safeTxHash on the hardware wallet screen, and cross-check with an independent tool (for example the safe-tx-hashes script or Safe transaction decoding). Require extra approval for delegatecall and for transactions that change owners, threshold, modules or guards.
- **Breaks**: Blocks the attack where a tampered signing front end or signer computer gets signers to blind-sign a malicious transaction (the pattern of the 2025 Bybit incident).
- **Applies when**: Uses a multisig
- **Self-hosted**: Enable clear signing on hardware wallets; compute the EIP-712 safeTxHash on a separate machine and compare
- **Verify**: Check that the operations runbook includes a signing verification procedure; audit the Safe for unknown Modules/Guards: cast call SAFE 'getModulesPaginated(address,uint256)' 0x0000000000000000000000000000000000000001 10
- **Related**: HW3O-14 (same control seen from another layer; report it once and reference the others)
- **Source**: Safe documentation (Safe Smart Account: Modules / Guards); CCSS v9.0 Key Usage

### HW3K-07 Put privileged operations behind a timelock to give the community and monitoring time to react · default Should
- **Tags**: `onchain-admin`
- **Do**: Route upgrades, parameter changes and role grants through a TimelockController (for example a 24-72 hour delay), with the multisig as proposer and the option to cancel before execution. Give emergency pause rights to a separate low-delay guardian multisig that can only pause and cannot move funds.
- **Breaks**: Even if the multisig is compromised, a malicious upgrade becomes visible before execution and can be cancelled.
- **Applies when**: Upgradeable contracts or key governance parameters
- **Self-hosted**: OpenZeppelin TimelockController minDelay; PROPOSER_ROLE = multisig, CANCELLER_ROLE = security multisig
- **Verify**: cast call TIMELOCK 'getMinDelay()(uint256)'; confirm the ProxyAdmin owner is the timelock
- **Source**: OpenZeppelin Contracts documentation: Governance (TimelockController); Safe documentation

### HW3K-08 Cap hot wallet balances, top up automatically, and tier cold/hot wallets · default Must
- **Tags**: `hot-wallet`, `relayer`, `custody`
- **Do**: Relayer, keeper and withdrawal hot wallets hold only the gas and funds needed for N hours of operation. Anything above the cap is swept automatically to a cold wallet or multisig. Top-ups are done by the multisig or a policy-controlled funding wallet, with a cap per top-up.
- **Breaks**: If a hot wallet is stolen, the loss is limited to the balance cap instead of all funds.
- **Applies when**: Has hot wallets, relayers, keepers or a withdrawal service
- **Self-hosted**: Scheduled job that checks balances and alerts; top up through a controlled path such as a Safe module or Fireblocks/Defender Relayer
- **Verify**: Check for a balance cap setting and sweep/top-up scripts; compare cast balance HOTWALLET against the threshold
- **Source**: CCSS v9.0 Key Storage; CCSS v9.0 Key Usage

### HW3K-09 Put a transaction policy engine in front of the signing service: contract/address allowlist, method allowlist, amount and rate limits · default Must
- **Tags**: `signer`, `hot-wallet`, `relayer`, `custody`
- **Do**: The signing service parses each transaction before calling KMS/MPC. It signs only allowlisted function selectors on allowlisted contracts, and limits per-transaction and daily amounts, gas price, nonce range and chain ID. Anything over the limits needs manual approval.
- **Breaks**: Even if an attacker controls the application that calls the signing service, they can only sign the expected kinds of transactions and cannot transfer to arbitrary addresses.
- **Applies when**: Automated server-side signing
- **AWS**: Deploy the signing service as a separate Lambda/ECS service that calls KMS Sign after policy checks; can be combined with Nitro Enclaves
- **GCP**: Cloud Run signing service in a separate project
- **Alibaba Cloud**: Signing service in a separate account
- **Self-hosted**: Web3Signer + a custom policy layer; policy rules in MPC custody solutions (Fireblocks TAP, Fordefi and similar)
- **Verify**: Check that the signing service code validates to, selector, value and chainId; grep -rnE 'allowlist|whitelist|maxValue|chainId' signer/
- **Source**: CCSS v9.0 Key Usage; AWS Web3 Blog: AWS Nitro Enclaves for secure blockchain key management

### HW3K-10 Isolate the signing service on the network: separate account/VPC, no public inbound, allowlisted callers only · default Must
- **Tags**: `signer`, `hot-wallet`, `relayer`
- **Do**: Run the signing service in a separate cloud account/project and a private subnet. It accepts only mTLS/IAM-authenticated requests from named services, and egress reaches only the KMS endpoint and RPC. Do not share hosts or clusters with business services or CI runners.
- **Breaks**: A compromise of the business layer or build service (such as the container escape in this incident) cannot reach signing capability directly.
- **Applies when**: Automated server-side signing
- **AWS**: Separate account + KMS VPC interface endpoint, with key policy restricted by aws:SourceVpce; security group allows only the caller SG
- **GCP**: Separate project + VPC Service Controls protecting Cloud KMS
- **Alibaba Cloud**: Separate member account + VPC access to a dedicated KMS instance
- **Self-hosted**: Separate host/HSM network segment, firewall allowing only caller IPs, mTLS
- **Verify**: aws ec2 describe-vpc-endpoints --filters Name=service-name,Values=com.amazonaws.REGION.kms; check the signing service security group inbound rules
- **Source**: AWS KMS documentation: Connecting to AWS KMS through a VPC endpoint; Google Cloud documentation: VPC Service Controls overview; CCSS v9.0 Key Material Access

### HW3K-11 Split on-chain keys by role: one key, one purpose · default Must
- **Tags**: `web3`
- **Do**: Give the deployer, contract admin, hot wallet, relayer, keeper, oracle updater and fee collector each a separate address and key. Grant each the minimum role in the contract (for example KEEPER_ROLE can only call performUpkeep).
- **Breaks**: A single leaked automation key does not affect admin rights or control over funds.
- **Applies when**: Web3 projects
- **AWS**: A separate KMS key per role
- **GCP**: A separate CryptoKey per role
- **Alibaba Cloud**: A separate KMS key per role
- **Verify**: List every on-chain role with its address and confirm no address repeats; check each role's members with cast call
- **Source**: CCSS v9.0 Wallet Creation; OpenZeppelin Contracts documentation: Access Control

### HW3K-12 Use a hardware wallet or single-use KMS key for the deployer, then clear its rights and balance · default Must
- **Tags**: `onchain-admin`
- **Do**: Deploy to mainnet with a hardware wallet or a dedicated KMS key, from a controlled environment. After deployment and handover of rights, the deployer address holds no roles and no spare funds. CI does not store the mainnet deploy key.
- **Breaks**: Stops a deploy key that lives on developer machines or CI for a long time from becoming a way to take over contracts.
- **Applies when**: Web3 projects deploying to mainnet
- **AWS**: Dedicated KMS key; kms:DisableKey after deployment
- **GCP**: Disable the CryptoKeyVersion after deployment
- **Alibaba Cloud**: Disable the key after deployment
- **Self-hosted**: forge script --ledger --broadcast; encrypted cast wallet keystore for testnets only
- **Verify**: grep -rnE 'PRIVATE_KEY|--private-key' script/ .github/ Makefile package.json; cast balance DEPLOYER
- **Source**: CCSS v9.0 Key Usage; Safe documentation

### HW3K-13 Choose and configure an MPC/custody solution and its policies · default Should
- **Tags**: `custody`, `hot-wallet`
- **Do**: When funds are large or withdrawals must be automated, evaluate MPC wallets/custody (Fireblocks, Fordefi, Cobo and similar) or Safe + modules. Configure transaction approval policies, allowlisted addresses, device binding and the human approval chain. Confirm the backup and disaster recovery plan for key shares.
- **Breaks**: Removes the single private key, so no single compromised device or server can sign on its own.
- **Applies when**: Holds significant funds or has automated withdrawals
- **Self-hosted**: MPC vendor policy engine (TAP rules)
- **Verify**: Review an export of the MPC console policies; confirm a minimum approver count and an allowlist exist
- **Source**: CCSS v9.0 Wallet Creation; CCSS v9.0 Key Usage

### HW3K-14 Back up keys and mnemonics: split, offline, geographically spread, with regular recovery drills · default Should
- **Tags**: `custody`, `onchain-admin`
- **Do**: Back up cold wallet and multisig signer mnemonics offline (metal plates). Split important keys with Shamir sharing (for example SLIP-39) and store the shares in different places. Do not photograph them, put them in cloud drives, or store screenshots in password managers. Run a recovery drill every year.
- **Breaks**: Prevents theft from a single point, and prevents funds from becoming permanently unusable when people leave or devices are lost.
- **Applies when**: Has cold wallets, multisig signers or self-managed keys
- **AWS**: Keep KMS keys available with multi-Region keys or cross-region replication (not exportable)
- **Self-hosted**: SLIP-39 Shamir backup (Trezor); tamper-evident seals
- **Verify**: Check the backup register: location, custodian, date of the last recovery drill
- **Source**: CCSS v9.0 Key Storage; NIST SP 800-57 Part 1 Rev. 5 (key backup and recovery)

### HW3K-15 Monitor unusual signing and on-chain privileged events with tiered alerts · default Must
- **Tags**: `web3`
- **Do**: Monitor KMS Sign call volume and callers, outbound transfers from hot wallets, contract OwnershipTransferred/RoleGranted/Upgraded/Paused events, and Safe owner, module and threshold changes. Connect these to on-call alerting.
- **Breaks**: Detects an attack before the attacker moves funds or completes a malicious upgrade, so you can pause or revoke rights in time.
- **Applies when**: Web3 projects
- **AWS**: CloudTrail kms:Sign events + CloudWatch anomaly detection alarms
- **GCP**: Cloud KMS Data Access logs + log alerts
- **Alibaba Cloud**: ActionTrail records of KMS AsymmetricSign + SLS alerts
- **Self-hosted**: OpenZeppelin Defender Monitor/Forta/Tenderly Alerts, or a custom event listener
- **Verify**: List the alert rules and confirm they cover the Upgraded, RoleGranted, OwnershipTransferred, AddedOwner, ChangedThreshold and EnabledModule events
- **Source**: CCSS v9.0 Audit Logs; CCSS v9.0 Wallet Creation (smart contract state monitoring)

### HW3K-16 Prepare a response plan for leaked on-chain keys: pause, revoke, migrate · default Must
- **Tags**: `web3`
- **Do**: Prepare and test in advance: a guardian multisig that pauses contracts, revoking roles from the leaked address, rotating the KMS key and updating signer/keeper addresses in contracts, and scripts to move hot wallet funds. Name the decision makers and the contact chain.
- **Breaks**: Cuts the time from detecting a leak to stopping losses from hours to minutes.
- **Applies when**: Web3 projects
- **Self-hosted**: Pre-signed or pre-built pause/revokeRole transactions; Defender Actions
- **Verify**: Check that the runbook exists and has been drilled on a testnet; confirm the PAUSER_ROLE holder is available
- **Source**: CCSS v9.0 Key Compromise Protocol

### HW3K-17 Restrict oracle/price updater and relayer key rights in the contract · default Should
- **Tags**: `oracle`, `relayer`, `bridge`
- **Do**: In the contract, limit the updater/relayer to specific functions and cap price deviation, update frequency and per-transaction amounts (circuit breakers). Even with a stolen key, an attacker cannot write extreme prices or execute oversized operations.
- **Breaks**: A stolen oracle or relayer key cannot lead to a drain through price manipulation.
- **Applies when**: Self-built oracle/relayer/cross-chain messaging
- **Self-hosted**: maxDeviationBps, heartbeat and per-tx cap in the contract
- **Verify**: Review whether functions guarded by onlyRole(UPDATER_ROLE) check upper and lower bounds
- **Related**: HW3O-22 (same control seen from another layer; report it once and reference the others)
- **Source**: CCSS v9.0 Key Usage

### HW3K-18 Keep tamper-proof, long-retention audit logs of signing key use · default Should
- **Tags**: `signer`, `hot-wallet`, `relayer`
- **Do**: The signing service records the requester, transaction digest and policy result for every signature. It writes them to tamper-proof storage (Object Lock/WORM), keeps them for at least one year, and reconciles them with on-chain transactions.
- **Breaks**: Lets you reconstruct the attack path afterwards and makes it hard for attackers to erase their tracks.
- **Applies when**: Server-side signing
- **AWS**: CloudTrail to S3 in the log-archive account + Object Lock
- **GCP**: Locked retention on the Logging bucket
- **Alibaba Cloud**: SLS delivered to OSS with compliance retention
- **Verify**: aws s3api get-object-lock-configuration --bucket LOG_BUCKET
- **Source**: CCSS v9.0 Audit Logs; CCSS v9.0 Key Usage

### HW3K-19 Control Safe module and guard changes strictly · default Should
- **Tags**: `onchain-admin`, `custody`
- **Do**: Do not enable third-party Modules casually, because they can execute directly and bypass the multisig threshold. If you need automation, enable only audited, narrowly scoped modules (for example the Allowance Module with spending limits), and consider a Transaction Guard that restricts delegatecall and target addresses.
- **Breaks**: Prevents bypassing the multisig threshold through a malicious or overly broad module.
- **Applies when**: Uses a Safe multisig
- **Self-hosted**: Safe Allowance Module; Transaction Guard
- **Verify**: cast call SAFE 'getModulesPaginated(address,uint256)(address[],address)' 0x0000000000000000000000000000000000000001 10; read the guard storage slot
- **Source**: Safe documentation (Safe Smart Account: Modules / Guards)

### HW3K-20 Manage onboarding and offboarding of signers and key holders · default Should
- **Tags**: `team`, `onchain-admin`, `custody`
- **Do**: Keep a register of signers and key holders. On the day someone leaves (including when a contractor team finishes delivery), remove and replace them in the multisig, revoke their MPC devices and approval rights, and rotate the keys they had access to.
- **Breaks**: Stops people who have left from keeping control over funds or contracts.
- **Applies when**: Web3 projects (especially contractor deliveries)
- **Self-hosted**: Safe swapOwner / removeOwner
- **Verify**: Compare getOwners() with the current list of active signers
- **Source**: CCSS v9.0 Key Material Access
