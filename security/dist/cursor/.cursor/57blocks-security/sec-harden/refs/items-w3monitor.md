# On-chain monitoring and incident response

Items `HW3M-01`…`HW3M-26`. Format: [index.md](index.md). Default levels follow [prioritization.md](prioritization.md).

### HW3M-01 Assign an owner and a response runbook to every alert · default Must
- **Tags**: `all`
- **Do**: Keep an alert catalog with alert name, trigger condition, severity, owner, and the matching runbook steps (for example, whether to pause and whom to notify). Complete or delete any alert that has no runbook.
- **Breaks**: Stops the "alert fired and nobody knows what to do" failure and turns detection into loss-limiting action.
- **Applies when**: All production projects
- **AWS**: CloudWatch Alarm + SNS to PagerDuty/Opsgenie
- **GCP**: Cloud Monitoring alerting policy + notification channel
- **Alibaba Cloud**: CloudMonitor alert rules + contact groups
- **Self-hosted**: OpenZeppelin Monitor, Grafana Alerting, PagerDuty/Opsgenie
- **Verify**: Export all alert rules and check that the owner and runbook link fields are non-empty for each one
- **Source**: SEAL Frameworks: Monitoring - Overview / Guidelines

### HW3M-02 Monitor all privileged function calls and permission changes · default Must
- **Tags**: `onchain-admin`
- **Do**: Alert in real time on OwnershipTransferred, RoleGranted/RoleRevoked, Upgraded/AdminChanged, Paused/Unpaused, parameter setters, and Safe AddedOwner/RemovedOwner/ChangedThreshold events. For Soroban contracts, emit events in privileged functions and monitor changes to the contract instance executable (Wasm hash). Match alerts automatically against the ops log or tickets, and treat any privileged call without a ticket as top severity.
- **Breaks**: Detects a takeover in the window after an attacker gains privileges and before they move funds.
- **Applies when**: Contracts with privileged roles
- **Self-hosted**: OpenZeppelin Monitor (self-hosted), Forta, Hypernative, Hexagate, Tenderly Alerts
- **Verify**: Trigger a RoleGranted or upgrade on testnet and confirm the alert reaches the on-call person within the target time; check that the monitoring config covers every contract in the registry
- **Incident**: Radiant 2024: after taking over the multisig, the attacker first transferred ownership and upgraded the contracts, then drained funds in batches. Privileged-call alerts can provide a window to intervene.
- **Source**: SEAL Frameworks: Monitoring - Guidelines; Radiant Capital hack 2024

### HW3M-03 Alert on large outflows, sudden TVL drops, and unexpected mint/burn · default Must
- **Tags**: `custody`
- **Do**: Set tiered thresholds from historical baselines: single large withdrawals, net outflow per time window as a share of TVL, unexpected mint/burn, and mismatches between contract balances and internal accounting. Adjust thresholds automatically as TVL changes.
- **Breaks**: Shortens the time from attack start to detection and buys time to pause and coordinate freezes.
- **Applies when**: Protocols that hold user funds
- **Self-hosted**: Hypernative, Hexagate, Forta, OpenZeppelin Monitor, Dune or a self-built indexer
- **Verify**: Replay historical attack transactions (or simulate a large withdrawal on a fork) and confirm the matching alert level fires
- **Incident**: Euler 2023: the attacker used flash loans to drain about $197M in a few transactions.
- **Source**: SEAL Frameworks: Monitoring - Thresholds; Euler Finance hack 2023

### HW3M-04 Alert on oracle deviation and stale heartbeats · default Must
- **Tags**: `oracle`
- **Do**: Monitor each price feed's last update time (alert when it exceeds the heartbeat), its deviation from reference prices (CEX or secondary sources), the size of single jumps, and the gap between the price the protocol uses and external prices.
- **Breaks**: Detects a failed or manipulated oracle and allows a pause before it causes wrong liquidations or over-borrowing.
- **Applies when**: Protocols that use price oracles
- **Self-hosted**: OpenZeppelin Monitor, Chainlink feed status, on-chain readings from Stellar oracles such as Reflector + custom scripts
- **Verify**: Check that the alert config covers every feed in docs/oracles.md; pause a test feed to verify the staleness alert
- **Source**: SEAL Frameworks: Monitoring - Thresholds; Mango Markets exploit 2022

### HW3M-05 Detect attack precursors: suspicious contract deployments and transaction simulation · default Should
- **Tags**: `evm`, `stellar`
- **Do**: On EVM chains, subscribe to the mempool, simulate pending transactions that touch protocol contracts, and detect newly deployed contracts that interact with the protocol (attack contracts are often deployed first, then executed). Stellar has no public mempool, so focus on first calls from new contracts to the protocol and on anomalies in transaction simulation (simulateTransaction).
- **Breaks**: Detects an attack before the transaction lands or right after the first successful exploit, giving time for automated or manual pause.
- **Applies when**: EVM protocols with high TVL; a reduced version on Stellar
- **Self-hosted**: Hypernative, Hexagate, Forta Attack Detector, Tenderly
- **Verify**: Confirm the contracted or deployed tools cover the contracts in the registry; review the last 30 days of alerts and the false-positive rate
- **Source**: SEAL Frameworks: Monitoring - Tools

### HW3M-06 Use two independent monitors: one self-hosted, one managed service · default Should
- **Tags**: `custody`
- **Do**: Monitor the same critical invariants with two independent providers (for example, self-hosted OpenZeppelin Monitor plus one commercial service). This prevents total blindness when one monitoring service goes down, is misconfigured, or is compromised.
- **Breaks**: Removes the monitoring single point of failure.
- **Applies when**: Projects with high TVL or that hold assets
- **AWS**: Run the self-hosted instance on ECS/EKS in a separate account
- **GCP**: Deploy on GKE/Cloud Run in a separate project
- **Alibaba Cloud**: Deploy on ACK/SAE in a separate account
- **Self-hosted**: OpenZeppelin Monitor + any of Hypernative/Hexagate/Forta
- **Verify**: List the critical invariants and confirm each has at least two monitoring sources
- **Source**: SEAL Frameworks: Monitoring - Overview

### HW3M-07 Finish migrating off OpenZeppelin Defender and verify monitoring still runs · default Must
- **Tags**: `evm`
- **Do**: OpenZeppelin announced that hosted Defender shuts down on 2026-07-01, and the official migration path is self-hosted OpenZeppelin Monitor and Relayer. Check that every Defender Monitor, Action, and Relayer has been migrated, and trigger a test for each to confirm alerts still arrive.
- **Breaks**: Prevents monitoring and automation from silently stopping after the hosted service shuts down, leaving the protocol unprotected without anyone noticing.
- **Applies when**: Projects that have used Defender
- **Self-hosted**: OpenZeppelin Monitor, OpenZeppelin Relayer (open source, self-hosted)
- **Verify**: grep -rn 'defender' across repo config and SDK dependencies (@openzeppelin/defender-sdk); run a trigger test for each migrated monitor
- **Source**: OpenZeppelin: Doubling Down on Open Source and Phasing Out Defender (2025); OpenZeppelin Defender Sunset FAQ

### HW3M-08 Add a heartbeat (dead man's switch) to the monitoring system itself · default Should
- **Tags**: `web3`
- **Do**: Have monitoring processes, event subscriptions, and indexers emit periodic heartbeats, and alert when a heartbeat is missing. Also monitor the gap between the last processed block/ledger and the chain head.
- **Breaks**: Prevents monitoring from dying silently while the team assumes "no alerts means safe".
- **Applies when**: All self-built or self-hosted monitoring
- **AWS**: CloudWatch custom metric + treat missing data as alarming
- **GCP**: Cloud Monitoring absence condition
- **Alibaba Cloud**: CloudMonitor no-data alert
- **Self-hosted**: Healthchecks.io, Prometheus absent() rules
- **Verify**: Stop the monitoring process once and confirm a missing-heartbeat alert arrives within the target time
- **Source**: SEAL Frameworks: Monitoring - Guidelines

### HW3M-09 Monitor off-chain service health: RPC, indexer, relayer, price feeds, keepers · default Must
- **Tags**: `rpc-node`, `indexer`, `relayer`, `oracle`, `bridge`
- **Do**: Monitor RPC error rate and latency, indexer block lag, relayer/keeper account balances and stuck nonces/sequences, cross-chain message backlog, the price bot's last submission time, and the results of TTL renewal jobs.
- **Breaks**: Prevents off-chain component failures from causing failed liquidations, message backlogs, or a stalled protocol, and surfaces abnormal behavior early if an off-chain component is compromised.
- **Applies when**: Projects with any off-chain component
- **AWS**: CloudWatch + Container Insights
- **GCP**: Cloud Monitoring + Managed Prometheus
- **Alibaba Cloud**: CloudMonitor + ARMS Prometheus
- **Self-hosted**: Prometheus + Grafana + Alertmanager
- **Verify**: Check that each off-chain service has an SLO and alerts; drop a relayer balance below the threshold to verify the alert
- **Source**: SEAL Frameworks: Monitoring - Overview; SEAL Frameworks: Infrastructure

### HW3M-10 Use multiple RPC providers and cross-check their results · default Should
- **Tags**: `rpc-node`, `signer`, `relayer`, `oracle`
- **Do**: Connect critical services (transaction building before signing, monitoring, price feeds) to at least two RPC providers or self-run nodes. Compare block height, block hash, and key reads, and on mismatch alert and stop automated writes.
- **Breaks**: Reduces the risk that a single RPC outage or tampered response blinds monitoring or causes wrong transactions.
- **Applies when**: Off-chain services that depend on RPC
- **Self-hosted**: Self-run nodes + commercial RPC; multiple Stellar RPC instances
- **Verify**: Check that service config has at least 2 RPC endpoints and comparison logic; make one endpoint return a stale block and verify the alert
- **Source**: SEAL Frameworks: Infrastructure

### HW3M-11 Automate responses only for high-confidence alerts, and limit them to pausing · default Should
- **Tags**: `onchain-admin`
- **Do**: Give the auto-pause bot only pause permission (no unpause, upgrade, or transfer) and bind it only to high-confidence triggers that have been assessed for false positives. Log every automatic trigger and review false positives. Keep the automation account separate from human guardians.
- **Breaks**: Limits losses within minutes before humans respond, while preventing abuse of the automation or false positives from causing a protocol-level DoS.
- **Applies when**: Pausable protocols with high TVL
- **Self-hosted**: Hypernative/Hexagate automated response, OpenZeppelin Monitor + Relayer triggering pause
- **Verify**: Run the permission check script to confirm the automation account holds only PAUSER; review past false-positive records and trigger-condition reviews
- **Source**: SEAL Frameworks: Monitoring - Overview

### HW3M-12 Set up the war room in advance: channels, roles, and decision rights · default Must
- **Tags**: `web3`, `team`
- **Do**: Create a private incident channel ahead of time, with a backup platform. Name the Incident Commander, technical lead, communications lead, scribe, and multisig convener, and state who can decide to pause, announce, or negotiate. Keep multi-channel contact details for every signer and key person.
- **Breaks**: Shortens early-incident chaos and avoids missing the loss-limiting window because a signer or decision-maker cannot be reached.
- **Applies when**: All production projects
- **Self-hosted**: Private Signal/Telegram group + backup platform; PagerDuty escalation policy
- **Verify**: Check that the IR document's Roles and Staffing and Contacts sections are complete; pick a random signer and test whether they can be reached within 15 minutes
- **Source**: SEAL Frameworks: Incident Management - Incident Response Template (Roles and Staffing, Contacts); SEAL Frameworks: SEAL 911 War Room Guidelines

### HW3M-13 Add SEAL 911 to the incident process and learn how to use it in advance · default Must
- **Tags**: `web3`
- **Do**: State in the incident runbook that during an ongoing or imminent attack, the team asks for help through the SEAL 911 Telegram bot (@seal_911_bot, site securityalliance.org/seal-911). Prepare the information to provide: affected contracts, attack transactions, and actions already taken.
- **Breaks**: Gets expert help with whitehat response, tracing, and freezing quickly when the team lacks people or experience.
- **Applies when**: All production Web3 projects
- **Self-hosted**: SEAL 911 Telegram bot
- **Verify**: grep -rn 'seal_911\|SEAL 911' runbooks/ docs/; in a drill, walk through preparing the help request
- **Incident**: Sonne Finance 2024: SEAL contributors helped inject assets into the markets during the attack and saved about $6.5M.
- **Source**: SEAL 911 (securityalliance.org/seal-911); SEAL Frameworks: SEAL 911 War Room Guidelines

### HW3M-14 Pre-store freeze contacts: stablecoin issuers, exchanges, bridges, on-chain analytics firms · default Should
- **Tags**: `custody`
- **Do**: Maintain a contact sheet and verify it every quarter: Circle, Tether, security teams of major CEXs, the bridges you use, on-chain tracing services (such as Chainalysis, TRM, Elliptic), and SEAL ISAC. For Stellar assets, note whether the issuer has enabled clawback or freezing. Record the report format each party requires.
- **Breaks**: Shortens the time to freeze stolen funds before they reach exchanges, bridges, or swaps, and raises the recovery rate.
- **Applies when**: Protocols that hold user funds
- **Self-hosted**: Incident contact sheet (Contacts template)
- **Verify**: Check that the Contacts sheet was last verified within 90 days and every contact has a backup channel
- **Incident**: Bybit 2025: the stolen funds were quickly split and laundered across chains, and only part was frozen later through multi-party coordination.
- **Source**: SEAL Frameworks: Incident Management - Contacts; Bybit hack 2025

### HW3M-15 Write incident runbooks per scenario, including off-chain and build pipeline compromise · default Must
- **Tags**: `web3`
- **Do**: Prepare at least: contract exploit, privileged key leak, tampered frontend, DNS hijack, CDN/hosting compromise, dependency poisoning, build pipeline or build service compromise, DDoS, and third-party outage. Each runbook states the detection signals, the first loss-limiting action, and the permissions and people required.
- **Breaks**: Ensures a ready loss-limiting procedure exists for every entry point, especially the often-overlooked build and off-chain compromise cases.
- **Applies when**: All production projects
- **Self-hosted**: Runbooks template from the SEAL Incident Response Template
- **Verify**: Check that runbooks/ contains the scenarios above; each runbook has an owner and a last-review date
- **Incident**: Badger DAO 2021: the attacker used a stolen Cloudflare API key to inject malicious approval requests into the frontend and stole about $120M.
- **Source**: SEAL Frameworks: Incident Management - Runbooks; Badger DAO frontend attack 2021

### HW3M-16 Run regular incident drills (tabletop + hands-on pause) · default Must
- **Tags**: `web3`, `team`
- **Do**: Run a tabletop exercise at least quarterly using real incident scenarios, such as Bybit/Radiant-style signing attacks or a build service escape. Every six months, perform a hands-on pause and permission revocation on testnet or a fork. Record MTTA/MTTR and follow-up items.
- **Breaks**: Finds gaps in plans, permissions, and contacts, so the first run of the plan is not during a real attack.
- **Applies when**: All production projects
- **Self-hosted**: Tabletop exercise template; fork environment
- **Verify**: Check drill records (date, scenario, duration, follow-ups) and that follow-up items are closed
- **Source**: SEAL Frameworks: Incident Management - Overview; SEAL Frameworks: Multisig for Protocols - Emergency Procedures

### HW3M-17 Prepare for forensics: retain logs, transaction traces, and communications · default Should
- **Tags**: `all`
- **Do**: Enable and centrally store off-chain service logs, CI/CD audit logs, cloud audit logs, and multisig operation records in advance, with a retention period and tamper-resistant storage. During an incident, preserve evidence first (disk snapshots, log exports, chat records) before cleaning up the environment.
- **Breaks**: Makes it possible to find the root cause and attack path afterwards, and supports law enforcement and insurance claims.
- **Applies when**: All projects
- **AWS**: Organization-wide CloudTrail trail + S3 Object Lock; EBS snapshots
- **GCP**: Cloud Audit Logs + Cloud Storage bucket with retention lock
- **Alibaba Cloud**: ActionTrail + OSS compliance retention policy
- **Self-hosted**: Centralized logs (Loki/ELK) + WORM storage
- **Verify**: Check that audit log retention is at least 1 year and logs cannot be deleted; the runbook includes evidence-preservation steps
- **Source**: SEAL Frameworks: Incident Management - Forensic Readiness

### HW3M-18 External communications: prewritten templates, one official source, anti-phishing · default Should
- **Tags**: `web3`, `dapp-frontend`
- **Do**: Prepare incident announcement templates and a publishing approver in advance. Define the official channel list (X, Discord, website status page) and publish only from those channels during an incident. Warn users that any "refund" or "compensation" link during the incident is phishing.
- **Breaks**: Prevents confusion that triggers panic withdrawals, and stops attackers from using the incident for follow-up phishing.
- **Applies when**: User-facing projects
- **Self-hosted**: Status page (Statuspage or self-built), announcement templates
- **Verify**: Check that the Communications document has templates and approvers; the official channel list is published on the website
- **Source**: SEAL Frameworks: Incident Management - Communication Strategies

### HW3M-19 Run a post-incident review and publish a disclosure · default Should
- **Tags**: `web3`, `team`
- **Do**: After the incident, complete a post-mortem within the agreed deadline: timeline, root cause, impact, response assessment, and follow-up items with owners. Disclose publicly in proportion to the impact, and track follow-up items in the checklist until closed.
- **Breaks**: Prevents the same class of problem from recurring and keeps the trust of users and partners.
- **Applies when**: After a security incident or serious near miss
- **Self-hosted**: SEAL Lessons Learned and post-mortem templates
- **Verify**: Check the postmortems/ directory and the closure status of follow-up items
- **Source**: SEAL Frameworks: Incident Management - Lessons Learned; Radiant Capital post-mortem 2024; Euler Finance hack 2023

### HW3M-20 Launch a bug bounty at go-live; set Critical rewards as a share of funds at risk · default Must
- **Tags**: `custody`
- **Do**: Open a bounty program on a platform such as Immunefi before launch. Set the smart contract Critical reward at 10% of affected funds with a cap and a floor, and use Primacy of Impact. The floor must be high enough that a whitehat chooses to report rather than exploit.
- **Breaks**: Changes the best choice for someone who finds a vulnerability from "exploit" to "report".
- **Applies when**: Projects with TVL or held assets
- **Self-hosted**: Immunefi, HackenProof, Cantina bounties
- **Verify**: Check that the bounty page exists and its scope covers every contract in the registry; Critical rewards match current TVL
- **Incident**: Wormhole 2022: a whitehat reported an uninitialized implementation contract bug through Immunefi and received a $10M bounty.
- **Source**: Immunefi: The Immunefi Standard; Wormhole uninitialized implementation bug bounty 2022

### HW3M-21 Include off-chain services, builds, and infrastructure in bounty scope · default Should
- **Tags**: `web3`
- **Do**: Do not limit bounty scope to contracts. List backends that build or submit transactions, relayers, build/compile services, admin panels, frontends, and DNS under the web/app and infrastructure categories. State the testing rules (no mainnet impact, no DoS).
- **Breaks**: Gives off-chain and infrastructure vulnerabilities (such as a build service container escape) a legitimate reporting channel instead of exploitation or public disclosure.
- **Applies when**: Projects with off-chain components
- **Self-hosted**: Immunefi web/app and blockchain/DLT categories
- **Verify**: Check that the bounty scope includes every public service domain and repository
- **Source**: Immunefi: The Immunefi Standard; SEAL Frameworks: Vulnerability Disclosure

### HW3M-22 Adopt SEAL Safe Harbor and set a recovery address in advance · default Should
- **Tags**: `custody`
- **Do**: Adopt Safe Harbor through SEAL's guided process, the self-serve guide, or a third party such as Immunefi. Define the covered contracts and chains, the official asset recovery address, and the whitehat reward cap (recommended no higher than the existing bounty cap), then complete the on-chain registration. Whitehats must return rescued funds to the recovery address within 72 hours.
- **Breaks**: Lets whitehats legally front-run and rescue funds during an active attack, reducing final losses.
- **Applies when**: Protocols with TVL
- **Self-hosted**: SEAL Safe Harbor (safeharbor.securityalliance.org)
- **Verify**: Find this protocol in the adopter list at safeharbor.securityalliance.org; the recovery address is controlled by a multisig
- **Source**: SEAL Frameworks: Safe Harbor

### HW3M-23 Prepare a plan for negotiating with attackers and whitehat returns · default Nice
- **Tags**: `custody`
- **Do**: Decide in advance the maximum bounty share you can offer publicly, legal counsel, on-chain message templates, and the return address. During an incident, offer on-chain terms of no prosecution in exchange for return, and work with law enforcement and tracing firms to apply pressure.
- **Breaks**: Raises the chance that stolen funds are returned.
- **Applies when**: Protocols that hold funds
- **Self-hosted**: On-chain messages (transaction input data), legal counsel
- **Verify**: Check that the runbook has a negotiation section and an approver
- **Incident**: Euler 2023: the team offered a $1M reward for information and communicated with the attacker on-chain; the attacker eventually returned most of the funds.
- **Source**: Euler Finance hack 2023; SEAL Frameworks: Incident Management

### HW3M-24 Publish security contacts: security.txt and in-contract contacts · default Should
- **Tags**: `public-web`, `web3`
- **Do**: Publish an RFC 9116 /.well-known/security.txt on the website (Contact, Expires, Policy pointing to the bounty page). Add @custom:security-contact to NatSpec in Solidity contracts. List security contacts in the README and docs site.
- **Breaks**: Lets people who find problems reach the right channel immediately instead of disclosing publicly or exploiting.
- **Applies when**: All public-facing projects
- **Self-hosted**: RFC 9116 security.txt; the security contact option in OpenZeppelin Contracts Wizard
- **Verify**: curl https://<domain>/.well-known/security.txt; grep -rn '@custom:security-contact' contracts/ src/
- **Source**: RFC 9116 (security.txt); OpenZeppelin Contracts Wizard

### HW3M-25 Alert severity levels, 24/7 on-call, and escalation policy · default Should
- **Tags**: `all`
- **Do**: Define alert severity as P0-P3. P0 must trigger a phone call or high-urgency notification and have 24/7 on-call coverage across time zones. Configure unacknowledged alerts to escalate automatically to the next person and the security lead.
- **Breaks**: Ensures an attack at night or on a holiday is seen by a human within minutes.
- **Applies when**: Production projects
- **AWS**: SNS + Incident Manager on-call
- **GCP**: Cloud Monitoring + third-party on-call
- **Alibaba Cloud**: CloudMonitor + phone alerts
- **Self-hosted**: PagerDuty/Opsgenie/Grafana OnCall
- **Verify**: Check that the on-call schedule has no gaps; send a test P0 alert outside working hours and confirm the response time
- **Source**: SEAL Frameworks: Monitoring - Guidelines

### HW3M-26 Monitor the multisig pending queue and new proposals · default Should
- **Tags**: `onchain-admin`, `custody`
- **Do**: Subscribe to every newly proposed transaction on the Safe Transaction Service (or the pending XDR flow for Stellar multisig). If the proposer is not allowlisted, the target is not in the registry, or the transaction contains delegatecall, an upgrade, or a permission change, notify all signers and the security lead immediately.
- **Breaks**: Detects and blocks a malicious transaction before it collects enough signatures.
- **Applies when**: Projects that use multisig
- **Self-hosted**: Safe Transaction Service API polling script, OpenZeppelin Monitor, Hypernative multisig monitoring
- **Verify**: Propose a delegatecall transaction on a test multisig and confirm the alert fires
- **Source**: SEAL Frameworks: Multisig for Protocols; Bybit hack 2025
