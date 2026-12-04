# sec-harden

Builds a project-specific defense-in-depth checklist for the infrastructure and operations around the code, marks each item met / not met / needs confirmation with evidence, and writes an internal report (evidence, verify commands) and a client report (what to do first, what to confirm).

`sec-audit` finds vulnerabilities in the code. `sec-harden` decides how far an attacker gets after one is found. It was written after an external audit rated a build-service container escape Critical: one bug became host root, cloud credentials and a forged verification result because none of the later layers were in place. Any one of them would have contained it.

## How it works
1. **Inventory**: scans the repo (and the infrastructure repo, if separate) for clouds, runtimes, data stores, CI, chains, signing paths, wallets and frontends, and builds a tag profile ([refs/inventory.md](refs/inventory.md)).
2. **Questions**: asks, one at a time with a recommended option, only what the repo cannot show ([refs/questionnaire.md](refs/questionnaire.md)).
3. **Select**: keeps the items whose tags match the profile ([refs/index.md](refs/index.md)).
4. **Prioritize**: Must / Should / Nice, raised for risk triggers (untrusted code, custody, backend signing, on-chain admin roles, bridges, build services, planned external audit); marks chain-breakers ([refs/prioritization.md](refs/prioritization.md)).
5. **Assess**: status per item with `file:line` evidence; outside-the-repo items get the exact command or console path to check.
6. **Connect**: if `sec-audit` findings exist, shows for each P0/P1 which hardening items would have contained it.
7. **Report**: `security-audit/hardening/hardening.json`, rendered by `scripts/render_hardening.py` into self-contained `report-internal.html` (filterable, with evidence and verify commands) and `report-client.html` (English or Simplified Chinese).

## Coverage
23 domains. Generic: network and internal traffic, WAF and edge, hosts, people and access, containers and orchestration (Docker, Kubernetes incl. EKS/GKE/ACK, ECS/Fargate, Cloud Run, SAE/ECI), running untrusted code, supply chain and CI/CD, git leaks, cloud IAM, secrets, middleware (PostgreSQL/MySQL, Redis, MongoDB, Kafka, RabbitMQ, Elasticsearch/OpenSearch, object storage), data, logging, backup and recovery, monitoring and incident response.
Web3: on-chain signing keys, off-chain services (RPC nodes, indexers, relayers, oracles, bridges, deposits/withdrawals, build and verification services), Stellar/Soroban operations, deployment/upgrade and role governance, on-chain monitoring and incident response, wallet products, dApp frontends and domains, external-audit readiness.
Each item gives concrete settings for AWS, GCP, Alibaba Cloud and self-hosted setups, a verify step and its sources.

Not covered: vulnerabilities in application or contract code (use `sec-audit`), live scanning of cloud accounts (the skill is read-only and never connects to live systems; run Prowler, ScoutSuite or the providers' own posture tools for that).

## Sources
CIS Benchmarks (AWS Foundations v3.0.0/v5.0.0, GCP Foundations v3.0.0/v4.0.0, Alibaba Cloud Foundation v2.0.0, Docker v1.6.0, Kubernetes v1.9.0, EKS v1.5.0, GKE v1.6.0); NIST SP 800-190, 800-53 Rev. 5, 800-57, 800-61r3, 800-92, 800-34; OWASP Cheat Sheets, MASVS, Top 10 CI/CD Security Risks; Kubernetes Pod Security Standards; SLSA; OpenSSF Scorecard; AWS/GCP Well-Architected security pillars and the providers' security documentation; Docker, Cargo and GitHub documentation; Security Alliance (SEAL) Frameworks, SEAL 911 and Safe Harbor; CCSS; Stellar developer documentation and SEPs; public incident post-mortems (Ronin, Harmony, Multichain, Nomad, Wintermute, Bybit, Radiant, Ledger Connect Kit, Curve/Balancer DNS, BadgerDAO and others).
Items cite standards by name and number only; nothing is copied. Source accuracy notes are kept in [docs/sec-harden-coverage.md](../../../docs/sec-harden-coverage.md).

## Required tools
None. Python 3 (standard library) renders the reports.

## Known limitations
- Facts outside the repository depend on answers; unanswered ones stay `needs-confirmation`.
- Source identifiers (CIS AWS/GCP/Alibaba Cloud/Kubernetes/EKS/GKE/Docker v1.6.0, NIST 800-53, AWS Well-Architected, OWASP, SEAL, SEPs) are checked against public datasets with `scripts/verify_harden_sources.py`; CIS database and Linux benchmarks are cited by name only.
- Cloud-specific setting names change; items give the setting as documented in late 2026.
