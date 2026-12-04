# Deployment, upgrades and on-chain roles

Items `HW3O-01`…`HW3O-27`. Format: [index.md](index.md). Default levels follow [prioritization.md](prioritization.md).

### HW3O-01 Codify deploy scripts, run them in CI, and pin all toolchain and dependency versions · default Must
- **Tags**: `web3`, `ci`
- **Do**: Deploys and upgrades run only from scripts in the repo (Foundry script, Hardhat Ignition, stellar-cli scripts) on a controlled CI runner; manual deploys from personal machines are not allowed. Pin compiler and SDK versions (solc/vyper version, rust-toolchain.toml, Cargo.lock, soroban-sdk, stellar-cli version) so anyone gets the same bytecode/Wasm from the same commit.
- **Breaks**: Cuts bytecode/parameter substitution during manual deploys, malicious deploys from a compromised dev machine, and unknown behavior from compiler version drift.
- **Applies when**: All on-chain deploys and upgrades
- **AWS**: Run deploy jobs with CodeBuild/self-hosted runners in a separate account, with the CodeBuild image pinned by digest
- **GCP**: Run in a Cloud Build private pool with builder images pinned by digest
- **Alibaba Cloud**: Run in an Alibaba Cloud DevOps (Yunxiao) Flow private build cluster with images referenced by digest
- **Self-hosted**: In GitHub Actions/GitLab CI, pin actions to commit SHAs and container images to digests. Tools: foundry, stellar-cli, rustup toolchain file
- **Verify**: The repo has rust-toolchain.toml / a fixed solc_version in foundry.toml. Cargo.lock is committed. grep -rn 'cargo install stellar-cli' to confirm --version/--locked. All tx senders in deploy records are the CI deploy account
- **Incident**: Curve 2023: a reentrancy lock bug in specific Vyper compiler versions led to thefts from several pools; teams had to quickly find which contracts used which compiler version.
- **Source**: Trail of Bits: Building Secure Contracts - Preparing for a Security Review; SEAL Frameworks: DevSecOps; Curve/Vyper compiler bug 2023

### HW3O-02 Keep deploy and initialization parameters in files and require two-person review · default Must
- **Tags**: `web3`
- **Do**: Keep one deploy parameter file per network in the repo (admin/multisig addresses, oracle addresses, fees, caps, Merkle root and so on). Changes go through a PR reviewed by at least two non-authors. Deploy scripts read only this file; ad-hoc command-line parameters are not allowed. The review checklist covers address checksums, chain ID/network passphrase, zero values and defaults item by item.
- **Breaks**: Cuts the simple but fatal class of incidents where wrong or zero-value initialization parameters go straight to mainnet.
- **Applies when**: All deploys, upgrade reinitializations and parameter initialization
- **Self-hosted**: GitHub CODEOWNERS + branch protection (required reviewers ≥2) on the deploy/config/** directories
- **Verify**: Check that .github/CODEOWNERS covers the deploy/ or config/ directory. Grep deploy scripts for hard-coded addresses or key parameters passed straight from process.env. Spot-check the approver count on the most recent deploy PR
- **Incident**: Nomad 2022: a routine upgrade initialized the trusted root to 0x00, so any message was treated as proven, and about $190M was stolen by a "crowd" of attackers.
- **Source**: SEAL Frameworks: Multisig for Protocols - Operational Runbooks; Nomad Bridge hack 2022

### HW3O-03 Verify source on block explorers after deploy and check bytecode/Wasm hashes · default Must
- **Tags**: `web3`
- **Do**: After deploying EVM contracts, verify source on Etherscan/Sourcify. For Soroban contracts, use reproducible builds (stellar-expert/soroban-build-workflow + GitHub Attestation, the SEP-55 approach) to link the on-chain Wasm hash to a specific commit. Ops downloads the on-chain Wasm with stellar contract fetch, compares its sha256 with the CI artifact and records it in the registry.
- **Breaks**: Cuts the path where code running on chain differs from the audited code without anyone noticing, and lets auditors and users check independently.
- **Applies when**: All mainnet contracts
- **Self-hosted**: Etherscan/Sourcify verify (forge verify-contract). Stellar: soroban-build-workflow, stellar contract fetch --id <C...> followed by sha256sum
- **Verify**: For each contract in the registry, run stellar contract fetch --id <id> --network mainnet -o x.wasm && sha256sum x.wasm and compare with the CI artifact and the hash in the audit report. EVM contracts show Verified on the explorer
- **Source**: Stellar SEP-55 Contract Source Validation (GitHub stellar-protocol discussion); Etherscan / Sourcify contract verification docs

### HW3O-04 Run an automatic on-chain permission check after deploy and every upgrade · default Must
- **Tags**: `onchain-admin`
- **Do**: Write a script that reads the actual holders of every privileged role from chain (owner(), AccessControl RoleGranted/RoleRevoked history, EIP-1967 admin/implementation slots, Soroban contract admin storage entries, Safe getOwners/getThreshold) and compares them item by item with the expected values in the permission map. Block release on any mismatch. Confirm in particular that deployers/temporary accounts no longer hold any role.
- **Breaks**: Cuts the attack chain that exploits leftover admin rights on deployer or test accounts, or temporary grants that were never revoked.
- **Applies when**: Contracts with any privileged role
- **Self-hosted**: cast call/cast storage to read EIP-1967 slots; OpenZeppelin AccessControlEnumerable getRoleMember; stellar contract invoke -- <get_admin>; Safe Transaction Service API
- **Verify**: Run scripts/check-roles.* as a post-deploy job in CI. cast storage <proxy> 0xb53127684a568b3173ae13b9f8a6016e243e63b6e8ee1178d6a717850b5d6103 returns the admin; compare it with docs/permissions
- **Incident**: Ronin 2022: a signing permission granted to the Axie DAO validator to share load temporarily was never revoked; the attacker used it to reach 5/9 signatures and stole about $625M.
- **Source**: SEAL Frameworks: Multisig for Protocols - Registration & Documentation; Ronin Bridge hack 2022

### HW3O-05 Maintain a Permission Map document and update it with every change · default Must
- **Tags**: `web3`
- **Do**: Keep a table in the repo's docs/: contract → privileged function → required role → holder address → holder type (multisig/Timelock/EOA/contract) → threshold → worst-case impact → revocation/rotation method. Any role change must update the table, and the permission check script validates it.
- **Breaks**: Reduces over-granting caused by not knowing who can do what, and the risk of not finding role holders during an emergency. It is also required reading for auditors.
- **Applies when**: All projects
- **Self-hosted**: Markdown/JSON table. Slither printers (vars-and-auth, function-summary) can help generate the permission list for EVM contracts
- **Verify**: Check that docs/permissions.md or an equivalent exists and was updated after the most recent role-change transaction. Output of slither . --print vars-and-auth matches the document
- **Source**: Trail of Bits: Building Secure Contracts - Preparing for a Security Review (actors and privileges); SEAL Frameworks: Multisig for Protocols

### HW3O-06 Deploy and initialize atomically to prevent initialization front-running · default Must
- **Tags**: `web3`
- **Do**: Proxies pass initialize calldata to the ERC1967Proxy constructor so it happens in one transaction. Implementation contracts disable initializers at deploy (_disableInitializers). Soroban contracts use __constructor (since Protocol 22), or initialize immediately in the same deploy script and check the result. After deploy, the script checks that both the implementation and the proxy are initialized.
- **Breaks**: Cuts the attack chain where an attacker calls initialize first to seize owner, or initializes/self-destructs the implementation directly.
- **Applies when**: Contracts using proxies or separate initialization functions
- **Self-hosted**: OpenZeppelin Upgrades plugin (deployProxy initializes atomically); new ERC1967Proxy(impl, initData) in a Foundry script
- **Verify**: grep -rn 'initialize(' script/ deploy/ to confirm it is not a separate transaction. Read the Initializable storage slot of the implementation and confirm it is max(uint64). For Soroban, check that the contract uses __constructor or that the deploy script calls init in the same or the immediately following transaction and asserts the result
- **Incident**: Parity 2017: an uninitialized library contract was initialized and self-destructed by an arbitrary user, freezing about 510,000 ETH. Wormhole 2022: an uninitialized implementation bug earned a $10M bounty via Immunefi.
- **Source**: OpenZeppelin Contracts docs: Initializable / Writing Upgradeable Contracts; Wormhole uninitialized implementation bug bounty 2022; Parity multisig library 2017

### HW3O-07 Compare storage layouts automatically before every upgrade · default Must
- **Tags**: `web3`
- **Do**: Upgrade PRs must include a storage layout diff between old and new implementations. For EVM, compare with OpenZeppelin Upgrades validateUpgrade or forge inspect storageLayout. For Soroban, check the DataKey enum and storage item types for backward compatibility (append only, no reordering, no type changes), and test by writing data with the old version, upgrading and reading it back.
- **Breaks**: Cuts the attack chain where an upgrade causes storage slot collisions/misalignment that overwrite owner, balances or the initialization flag.
- **Applies when**: Upgradeable contracts
- **Self-hosted**: @openzeppelin/upgrades-core validate, forge inspect <C> storageLayout, Soroban upgrade integration tests (deploy the old Wasm and write data, then update_current_contract_wasm)
- **Verify**: CI has a storage layout check step; grep -rn 'storageLayout\|validateUpgrade' .github/ scripts/. The Soroban repo has upgrade test cases
- **Incident**: Audius 2022: a proxy storage layout collision let the initialization flag be reset; the attacker re-initialized the governance contract and moved out about $6M in assets.
- **Source**: OpenZeppelin Upgrades Plugins docs; Audius governance hack 2022

### HW3O-08 Rehearse upgrades fully on a mainnet fork/snapshot, including every reinitializer · default Must
- **Tags**: `web3`
- **Do**: Run the upgrade transaction batch (upload new code, switch implementation, all reinitialize/migration calls) on a mainnet fork in the real order, then run smoke tests and invariant checks (total supply, permissions, thresholds, key parameters). For Soroban, export mainnet state with stellar snapshot create and replay it in a local test environment.
- **Breaks**: Cuts upgrade incidents where missing or misordered steps leave key variables at their defaults.
- **Applies when**: Every upgrade of an upgradeable contract
- **Self-hosted**: Foundry --fork-url / Anvil, Tenderly Virtual TestNets, stellar snapshot create + loading the snapshot in soroban-sdk tests
- **Verify**: Upgrade PRs include fork rehearsal output (logs/Tenderly link). Check that every reinitializer in the upgrade script has a matching call and assertion
- **Incident**: Ronin 2024: when the bridge contract was upgraded from v2 to v4, only initializeV4 was called and initializeV3 was skipped, leaving total weight at 0; MEV bots withdrew about $12M within 48 minutes.
- **Source**: Ronin Network hack August 2024 (Rekt: Ronin Network - Rekt II); SEAL Frameworks: Security Testing

### HW3O-09 Use a standard proposal package for upgrade/governance proposals · default Should
- **Tags**: `onchain-admin`
- **Do**: Every upgrade or sensitive change proposal must include: purpose, new implementation address and code hash, diff link against the audited commit, storage layout diff, fork simulation results, expected on-chain state changes and a rollback plan. Signers sign based only on this package.
- **Breaks**: Lowers the chance that signers approve malicious or flawed changes on too little information, and leaves evidence for audits and postmortems.
- **Applies when**: Upgrades and parameter changes controlled by multisig or governance
- **Self-hosted**: Tenderly simulation links, Safe transaction JSON export, Markdown proposal template (.github/PULL_REQUEST_TEMPLATE or a proposals/ directory)
- **Verify**: Check that every executed transaction has a matching description file under proposals/ or ops/ that includes the code hash and simulation link
- **Incident**: Compound 2021: the Comptroller upgrade shipped in Proposal 62 had a distribution bug that paid out large amounts of COMP wrongly, and the Timelock meant a fix took days.
- **Source**: SEAL Frameworks: Multisig for Protocols - Operational Runbooks; Compound Proposal 62 2021

### HW3O-10 Minimize roles and separate duties: pauser, upgrader, parameter and fund management held by different parties · default Must
- **Tags**: `onchain-admin`
- **Do**: Replace a single owner with fine-grained roles. The pauser can be a low-threshold multisig or guardian but can only pause. Unpause, upgrade and fund operations are held by a high-threshold multisig + Timelock. The parameter role can only adjust values within ranges hard-coded in the contract. The same multisig/EOA must not hold both upgrader and DEFAULT_ADMIN.
- **Breaks**: Cuts full takeover where breaching one privileged party lets the attacker upgrade contracts, change parameters and move funds all at once.
- **Applies when**: All contracts with privileged roles
- **Self-hosted**: OpenZeppelin AccessControl / AccessManager. In Soroban, store admin addresses per role separately and require_auth each one
- **Verify**: Run the permission check script and check whether one address holds several high-risk roles. grep -rn 'onlyOwner' to see whether all sensitive functions hang off the same owner
- **Incident**: Radiant 2024: after controlling 3/11 of the multisig, the attacker called transferOwnership and upgraded the lending pool contract directly; one privileged party held full control, and about $50M was lost.
- **Source**: OpenZeppelin Contracts docs: Access Control; SEAL Frameworks: Multisig for Protocols - Planning & Classification; Radiant Capital hack 2024

### HW3O-11 Emergency pause: fast to call, covers all fund paths, rehearsed regularly · default Must
- **Tags**: `custody`, `onchain-admin`
- **Do**: Define which contracts/functions can be paused and who can pause (a guardian or low-threshold signers may pause quickly; unpausing needs a high threshold). Prepare pre-signed or pre-filled pause transaction templates. Rehearse quarterly on testnet or a fork and record the time from alert to pause on chain.
- **Breaks**: Shrinks the attack window from "until the funds are drained" to minutes and limits the loss per incident.
- **Applies when**: Protocols that custody funds or have logic that can be exploited repeatedly
- **Self-hosted**: SEAL Emergency Pause runbook; Safe transaction template JSON; OpenZeppelin Pausable
- **Verify**: Check that runbooks/ has a pause procedure and the latest drill record is within 90 days. Run the pause transaction on a fork and verify every entry point (deposit/withdraw/bridge) is blocked
- **Incident**: Ronin 2024: the team paused the bridge about 40 minutes after the first abnormal transaction, which together with the per-withdrawal cap limited the loss to about $12M.
- **Source**: SEAL Frameworks: Multisig for Protocols - Emergency Pause runbook; SEAL Frameworks: Incident Management; Ronin Network hack August 2024

### HW3O-12 Execute queued Timelock transactions as atomic batches and restrict executors · default Should
- **Tags**: `onchain-admin`, `evm`
- **Do**: Interdependent changes (create market, set collateral factor, add initial liquidity) must be one atomic batch via scheduleBatch/executeBatch, not split into transactions that others can execute separately. Do not open the Timelock EXECUTOR role to any address unless executing in any order is confirmed safe.
- **Breaks**: Cuts the attack chain where, after the Timelock expires, an attacker executes only some transactions first to create an unsafe intermediate state.
- **Applies when**: Protocols that manage launches or parameter changes through a Timelock
- **Self-hosted**: OpenZeppelin TimelockController scheduleBatch/executeBatch; launch script checks
- **Verify**: cast call <timelock> 'hasRole(bytes32,address)' EXECUTOR_ROLE 0x000...0 should be false (or have a written justification). Check that launch proposals are a single batch
- **Incident**: Sonne Finance 2024: new-market launch transactions queued in the Timelock by the multisig could be executed by anyone after expiry; the attacker used the donation/rounding issue of the Compound V2 fork in the empty market and stole about $20M.
- **Source**: OpenZeppelin Contracts docs: TimelockController; Sonne Finance hack 2024 (Rekt: Sonne Finance)

### HW3O-13 Send sensitive parameter changes through a ticket process with hard bounds · default Should
- **Tags**: `onchain-admin`
- **Do**: Changes to fees, collateral factors, caps, oracle addresses, allowlists and similar parameters need a ticket, a reason, a fork simulation and a second reviewer. The contract sets upper and lower bounds for each parameter, and oracle address changes need an extra delay or higher threshold. New market/asset launches follow a fixed checklist (for example initial liquidity seeding and empty-market protection).
- **Breaks**: Reduces the risk that misconfigured or socially engineered parameter changes cause insolvency, price manipulation or misuse of funds.
- **Applies when**: Protocols with adjustable parameters or replaceable oracles
- **Self-hosted**: Jira/Linear change ticket template + Safe transaction description. Define parameter bounds centrally in the deploy parameter file
- **Verify**: Check that every setFee/setOracle-style call has a matching record in the ticket system. Grep contract parameter setters for require bounds
- **Source**: SEAL Frameworks: Treasury Operations; Sonne Finance hack 2024 (Rekt: Sonne Finance)

### HW3O-14 Standard multisig flow: propose, decode and review independently, check each field on the hardware wallet, execute · default Must
- **Tags**: `onchain-admin`, `team`
- **Do**: A fixed proposer generates the transaction with a script and posts the transaction JSON, target address, decoded calldata and safeTxHash/domain hash in a dedicated channel. At least two signers use tools different from the proposer's to recompute the hash and decode calldata independently (is it a delegatecall, is the target in the registry). When signing, check each field on the hardware wallet screen; on any mismatch, stop and report immediately.
- **Breaks**: Cuts the attack chain where a tampered frontend or proposer environment leads signers to blind-sign a malicious delegatecall/upgrade transaction.
- **Applies when**: Uses Safe, Squads or Stellar account multisig to manage privileged operations
- **Self-hosted**: pcaversaccio/safe-tx-hashes-util, OpenZeppelin Safe Utils, Safe CLI. Stellar: decode independently with stellar tx decode / the Stellar Lab XDR viewer
- **Verify**: Spot-check the last 10 multisig transactions for independent review records in the channel. Check history for any transaction with operation=1 (delegatecall) whose target is not allowlisted
- **Incident**: Bybit 2025: a Safe{Wallet} developer machine was compromised and the frontend JS was tampered with. Signers saw a normal transfer in the UI but actually signed a delegatecall that changed masterCopy; about $1.5B was lost.
- **Related**: HW3K-06 (same control seen from another layer; report it once and reference the others)
- **Source**: SEAL Frameworks: Multisig for Protocols; SEAL Frameworks: Wallet Security - Safe multisig verification; Bybit hack 2025; Radiant Capital hack 2024

### HW3O-15 Dedicated signing environment: dedicated device, minimal software, no reliance on one hosted frontend · default Must
- **Tags**: `onchain-admin`, `team`
- **Do**: Signers use a computer used only for signing, or a hardened device (no IM, no web browsing, no running project code or interview/test files). Disable blind signing on hardware wallets, or sign only when fields are displayed clearly. Keep a self-hostable backup frontend or CLI signing path so a single poisoned hosted UI cannot take everyone down.
- **Breaks**: Cuts the attack chain where malware or a poisoned frontend on the signing device swaps transaction content (both Radiant and Bybit were of this type).
- **Applies when**: All signer devices
- **Self-hosted**: Dedicated laptop + full-disk encryption + browser allowlist only. Self-hosted Safe{Wallet} frontend or Safe CLI. Enable clear signing on hardware wallets
- **Verify**: Inventory signer devices and their declared use. Check the MDM policy on signing devices (no unapproved software). Confirm the team docs describe a backup signing path
- **Incident**: Radiant 2024: DPRK-linked attackers delivered malware via a Telegram message posing as a former contractor and infected 3 developers' devices, so the Safe frontend showed normal transactions while the hardware wallets signed malicious ones.
- **Source**: SEAL Frameworks: Multisig for Protocols - Personal Security & OPSEC; SEAL Frameworks: Operational Security; Radiant Capital hack 2024

### HW3O-16 Maintain a machine-readable contract address registry · default Must
- **Tags**: `web3`
- **Do**: Maintain addresses.json per network (contract name, address, code/Wasm hash, audited commit, deploy transaction, role holders, status: active/deprecated). Frontends, bots, monitoring and multisig review read addresses only from the registry. Registry changes go through PR review and are published on the docs site.
- **Breaks**: Cuts wrong-contract mistakes from addresses hard-coded in many places, replacement with phishing addresses, and reviews that cannot tell whether a target address is trusted.
- **Applies when**: All multi-contract projects
- **Self-hosted**: deployments/<network>.json (Foundry broadcast, hardhat-deploy output) + CI check of on-chain code hash
- **Verify**: A CI job compares each registry address with its on-chain extcodehash / Wasm hash. grep -rn '0x[0-9a-fA-F]\{40\}' frontend/ bots/ to find hard-coded addresses outside the registry
- **Source**: SEAL Frameworks: Multisig for Protocols - Registration & Documentation

### HW3O-17 Fully isolate testnet and mainnet config, accounts and keys · default Must
- **Tags**: `web3`
- **Do**: Testnet and mainnet use different config files, deploy accounts, multisigs and CI environments (with different secrets scopes). When deploy scripts run on mainnet, they must specify the network explicitly, check chainId/Stellar network passphrase and pass a manual approval gate. Testnet addresses must not appear in mainnet config.
- **Breaks**: Cuts the path where testnet keys/config are misused or mixed into mainnet, leaving mainnet contracts controlled by low-security accounts.
- **Applies when**: Projects with both testnet and mainnet deployments
- **AWS**: GitHub Environments or CodePipeline manual approval for the mainnet environment. Separate AWS accounts hold each environment's credentials
- **GCP**: Cloud Build triggers in separate projects per environment, with approvals configured
- **Alibaba Cloud**: Alibaba Cloud DevOps (Yunxiao) Flow environment tiers and manual gates; separate RAM accounts
- **Self-hosted**: GitHub Environments required reviewers + environment secrets
- **Verify**: grep -rn 'Test SDF Network ; September 2015\|Public Global Stellar Network' to confirm they are in separate configs. Check the mainnet deploy workflow is bound to environment: mainnet with reviewers. Compare testnet/mainnet configs to confirm no shared addresses
- **Source**: SEAL Frameworks: DevSecOps; Stellar docs: Networks (network passphrase)

### HW3O-18 Protect governance votes from flash loans: snapshot voting power, voting delay and quorum · default Should
- **Tags**: `onchain-admin`
- **Do**: On-chain governance must use voting power snapshotted at a block before proposal creation (ERC20Votes getPastVotes or similar), with a votingDelay and a long enough voting period. No "emergency execution" path may bypass the timelock, except a limited veto for the guardian.
- **Breaks**: Cuts the attack chain where flash-loaned voting power passes and executes a malicious proposal on the spot.
- **Applies when**: Protocols with on-chain token governance
- **Self-hosted**: OpenZeppelin Governor + ERC20Votes; off-chain governance with Snapshot + multisig execution
- **Verify**: Check the Governor votingDelay/votingPeriod/quorum settings. grep -rn 'emergencyCommit\|execute' to confirm no path bypasses the Timelock
- **Incident**: Beanstalk 2022: the attacker used a flash loan to gain majority voting power and executed a malicious proposal instantly via emergencyCommit, about $182M lost.
- **Source**: OpenZeppelin Contracts docs: Governance; Beanstalk governance attack 2022

### HW3O-19 Decode and review governance proposals before execution; keep a guardian veto · default Should
- **Tags**: `onchain-admin`
- **Do**: During the voting period, the security lead decodes all calldata of each on-chain proposal, simulates execution on a fork and publishes the review. Flag automatically any proposal containing non-registry addresses, newly deployed contracts, delegatecall, selfdestruct or permission grants. Keep a time-limited guardian veto to block malicious proposals.
- **Breaks**: Cuts governance attacks that hide malicious logic in normal-looking proposals or newly deployed contracts to fool voters.
- **Applies when**: Protocols with on-chain governance
- **Self-hosted**: Tenderly simulation, Forta/Hypernative governance proposal monitoring, OpenZeppelin Governor proposal decoding
- **Verify**: Check that every past proposal has a matching review report. Check whether the Governor has a guardian/cancel role configured and who holds it
- **Incident**: Tornado Cash 2023: the attacker submitted a proposal claimed to be identical to an earlier one, but its contract hid self-destruct-and-redeploy logic; once passed, it gave the attacker governance control.
- **Source**: OpenZeppelin Contracts docs: Governance; Tornado Cash governance attack 2023

### HW3O-20 Oracle configuration: redundant sources, freshness checks, deviation circuit breakers · default Must
- **Tags**: `oracle`
- **Do**: For each price source, record the provider, feed address, heartbeat, deviation threshold and decimals. The contract or keeper checks timestamp freshness. Configure a secondary source for key assets and pause related operations when deviation exceeds the threshold. Avoid spot prices from a single thin-liquidity DEX.
- **Breaks**: Cuts the attack chain where one oracle fails, goes stale or is manipulated and the protocol liquidates/lends at the wrong price.
- **Applies when**: Protocols that use price oracles
- **Self-hosted**: Chainlink/Pyth/RedStone; Reflector and others in the Stellar ecosystem. Define feed configuration centrally in the deploy parameter file
- **Verify**: Check that docs/oracles.md or config lists each feed's heartbeat. grep -rn 'updatedAt\|timestamp' for freshness checks. Simulate on a fork what happens when a feed stops updating
- **Incident**: Mango Markets 2022: the attacker pumped the price of a thin-liquidity token and used the manipulated oracle price as collateral to drain about $110M from the protocol.
- **Source**: SEAL Frameworks: Monitoring - Thresholds; Mango Markets exploit 2022

### HW3O-21 Register third-party dependencies: bridges, oracles, keepers, RPC, indexing services · default Should
- **Tags**: `web3`
- **Do**: List every external service the protocol depends on: purpose, failure modes, impact on funds, SLA, contacts and emergency channels, and replacement options. For dependencies that can affect funds (bridges, oracles), design degradation and pause strategies.
- **Breaks**: Reduces the risk that a third-party incident or breach finds the protocol with no response plan and a growing loss.
- **Applies when**: Projects that depend on external bridges, oracles, automation or data services
- **Self-hosted**: Dependency table (docs/dependencies.md), linked to the emergency contact list
- **Verify**: Check that the dependency list covers every external contract address and RPC/API endpoint in the code, and that each dependency has a contact
- **Source**: SEAL Frameworks: Incident Management - Third-party outage runbook; SEAL Frameworks: Supply Chain

### HW3O-22 Grant keepers/relayers/ops bots only minimal operator roles · default Should
- **Tags**: `relayer`, `oracle`, `onchain-admin`
- **Do**: Automation accounts (liquidation, rebalance, price feeds, cross-chain relayers) hold only an operator role for specific functions and cannot upgrade, change parameters or withdraw funds. The contract caps the frequency and size of their actions, and the multisig can revoke an operator account in one transaction if it leaks.
- **Breaks**: Limits the impact of a stolen automation account to denial of service rather than stolen funds.
- **Applies when**: Projects where off-chain automation calls privileged on-chain functions
- **AWS**: Run the relayer in a separate VPC/account with the private key in KMS (see the keys domain)
- **GCP**: Same as AWS, using a separate project and Cloud KMS
- **Alibaba Cloud**: Same as AWS, using a separate account and KMS
- **Self-hosted**: OpenZeppelin Relayer (open source, self-hosted); AccessControl OPERATOR_ROLE in the contract
- **Verify**: In the permission check script output, bot addresses hold only operator-type roles. Check that a multisig transaction template for revoking operators exists
- **Related**: HW3K-17 (same control seen from another layer; report it once and reference the others)
- **Source**: OpenZeppelin Relayer docs; SEAL Frameworks: Infrastructure

### HW3O-23 Soroban state archival (TTL) ops: monitor and extend contract instances and persistent data · default Must
- **Tags**: `stellar`
- **Do**: Soroban contract instances, code and persistent data have a TTL. When it expires they are archived, calls fail and a restore is needed. Record live_until_ledger for key contracts and data entries, schedule regular extend_ttl jobs and alert when remaining TTL falls below a threshold.
- **Breaks**: Prevents core contracts or key state from being archived on TTL expiry, which would halt the protocol or block pause/admin functions during an emergency.
- **Applies when**: Stellar/Soroban contracts
- **AWS**: EventBridge schedule triggers a Lambda/ECS task to run extend
- **GCP**: Cloud Scheduler + Cloud Run Job
- **Alibaba Cloud**: Function Compute timer trigger
- **Self-hosted**: stellar contract extend --ledgers-to-extend; read liveUntilLedgerSeq with Stellar RPC getLedgerEntries
- **Verify**: Call RPC getLedgerEntries for registry contracts and check the gap between liveUntilLedgerSeq and the current ledger. Check the repo for a scheduled extend script and alert config
- **Related**: HXLM-12, HXLM-13 (same control seen from another layer; report it once and reference the others)
- **Source**: Stellar docs: State Archival; Stellar docs: Smart contracts - storage and TTL

### HW3O-24 Document authorization flags and lock-down plan for Stellar issuing accounts · default Should
- **Tags**: `stellar`
- **Do**: For each issued Stellar classic asset, decide and record the reasons for the AUTH_REQUIRED/AUTH_REVOCABLE/AUTH_CLAWBACK_ENABLED/AUTH_IMMUTABLE settings. Put the issuing account under multisig, or lock it as planned once issuance is complete. Record the holder of the SAC contract admin in the permission map.
- **Breaks**: Reduces the risk of the issuing account being abused to mint more or freeze users, and conversely of having no way to freeze and recover funds after a theft.
- **Applies when**: Projects that issue assets on Stellar or use the SAC
- **Self-hosted**: Set set_options with stellar-cli / Stellar Lab; check flags and signers at Horizon /accounts/<issuer>
- **Verify**: curl Horizon /accounts/<issuer> and check that flags, thresholds and signers match the document
- **Source**: Stellar docs: Control access to an asset (asset flags); Stellar docs: Stellar Asset Contract

### HW3O-25 Launch with guarded release: raise TVL, per-transaction and daily limits gradually · default Should
- **Tags**: `custody`, `bridge`
- **Do**: Early after launching a new contract or major version, set deposit caps, per-transaction and per-period withdrawal caps and an asset allowlist. Raise them step by step based on uptime and monitoring results, through the parameter change process.
- **Breaks**: Even if an undiscovered bug exists, it limits how much can be drained in one go to a tolerable amount.
- **Applies when**: New protocol launches, major upgrades, cross-chain bridges
- **Self-hosted**: In-contract cap/rate limit parameters + deploy parameter file
- **Verify**: Check that the deploy parameter file has cap/limit settings and a plan for raising them. In fork tests, transactions over the cap are rejected
- **Incident**: Ronin 2024: the bridge's per-withdrawal cap meant the attacker could take only about $12M.
- **Source**: Ronin Network hack August 2024 (Rekt: Ronin Network - Rekt II); SEAL Frameworks: Treasury Operations

### HW3O-26 On-chain ops log: trace every privileged transaction to a ticket and signers · default Should
- **Tags**: `onchain-admin`
- **Do**: Keep an ops log: date, operation type, tx hash, proposer, signers, linked ticket/proposal, simulation link and post-execution check results. Archive it with the permission check script output as evidence for audits and incident reviews.
- **Breaks**: Raises the chance of spotting abnormal privileged operations in time, and gives a trustworthy timeline for incident forensics.
- **Applies when**: All projects with privileged ops actions
- **Self-hosted**: An ops-log/ directory in the Git repo or a ticket system; reconcile automatically by pulling from the Safe Transaction Service API
- **Verify**: Compare the count of on-chain privileged events (OwnershipTransferred, RoleGranted, Upgraded) with ops log entries
- **Source**: SEAL Frameworks: Incident Management - Forensic Readiness

### HW3O-27 Retire deprecated contracts: revoke roles, pause, update the registry, tell users to revoke approvals · default Nice
- **Tags**: `web3`
- **Do**: Once a contract is replaced, revoke all its privileged roles and its approvals to the new contracts, pause it if possible, and mark it deprecated in the registry. Tell users in the frontend/announcements to revoke token approvals to the old contract.
- **Breaks**: Reduces the risk of old bugs or old approvals in legacy contracts still being exploited.
- **Applies when**: Projects that replace contracts across iterations
- **Self-hosted**: Approval lookup tools such as revoke.cash; the permission check script covers deprecated contracts
- **Verify**: Run the permission check on each deprecated contract in the registry and confirm no leftover privileges or approvals to the new system
- **Source**: SEAL Frameworks: Multisig for Protocols - Registration & Documentation
