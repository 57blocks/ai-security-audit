# sec-harden coverage and source notes

Research date: 2026-11-27 to 2026-11-30. The items were researched in seven parallel passes, reviewed as a whole by the security owner, translated into English, and generated into `src/skills/sec-harden/refs/items-*.md`.

## Why this skill exists
An external audit (OtterSec, November 2026) of a Soroban source-verification service rated a build-service container escape Critical: a dependency prefetch step ran attacker code through a Cargo credential provider, swapped the vendor directory for a symlink to the host root under a writable parent mount, and the final `docker -v` resolved it on the host. A non-recursive read-only mount left `/proc` writable, the build container and the runner shared UID 1000, the runner had `docker.sock`, and the host reached IMDS and held ECR credentials. Four High/Medium findings came from the same service (rebuild deduplication exposing private sources, `--env=NAME` inheriting runner secrets, an option-order cache key collision, and upgrade drift during verification).
`sec-audit` is not built to find multi-step infrastructure chains like this one. Any single layer would have contained it, so this skill checks the layers.

## Coverage of that incident
| Stage | Items |
|---|---|
| Untrusted code runs during dependency prefetch | HUNT-10, HXLM-28, HUNT-01 |
| Symlink swap under a writable parent mount; bind source resolved on the host | HUNT-07, HUNT-08, HUNT-09, HCTR-08 |
| Non-recursive read-only mount, `/proc` writable | HUNT-06, HCTR-06 |
| Same UID as the runner, `/proc/<pid>/mem` write | HUNT-04, HUNT-05, HCTR-03 |
| `docker.sock` in the runner, privileged container | HCTR-01, HUNT-19, HHOST-06, HCTR-02 |
| IMDS credentials, ECR credentials | HIAM-04, HNET-08, HIAM-07, HMON-04 |
| Build log as an exfiltration channel | HUNT-17 |
| Forged verification result | HW3S-23, HW3S-26, HW3S-29 |
| Private source disclosure, env inheritance, cache key collision, upgrade drift | HW3S-25, HW3S-27, HW3S-28, HW3S-24, HW3S-32 |
| No pre-audit review of off-chain components and sandbox design | HAUD-01, HAUD-10, HAUD-11 |

## Source verification status
Verified against primary or official mapping sources:
- CIS AWS Foundations (v3.0.0 and v5.0.0 numbering, via the AWS Security Hub mapping tables). Items state which version they cite; v5.0.0 renumbered several controls.
- CIS Docker Benchmark v1.7.0 (`docker.sock` is 5.32 in v1.7.0).
- CIS Kubernetes v1.9.0, EKS v1.5.0, GKE v1.6.0 (from the kube-bench configuration files, not the CIS PDFs).
- NIST SP 800-190 section numbers (from the PDF table of contents).
- Docker recursive read-only bind mounts (`--mount …,bind-recursive=readonly`, kernel ≥ 5.12; not available with `-v`); Kubernetes `recursiveReadOnly` (beta and on by default from 1.31).
- Cargo configuration merging and credential providers (Cargo Book).
- Alibaba Cloud `ModifyInstanceMetadataOptions` hardened mode (`HttpTokens=required`).
- AWS KMS `ECC_SECG_P256K1` signing; Redis security documentation (`rename-command` deprecated in favour of ACLs).
- Stellar: signatures and multisig, Stellar Asset Contract, custom SAC admin, storage and TTL, SEP-10 and SEP-12 text, stellar-core admin port 11626, Stellar RPC admin endpoint, Audit Bank requirements (threat model, data-flow diagram, integration tests; 5% co-pay refunded when Critical/High/Medium are fixed within 20 business days).
- GuardDuty finding types, GCP Backup vault enforced retention, Alibaba Cloud backup lock and OSS WORM.
- AWS Well-Architected SEC02/03/04/05/06/07/08/09/10/11 and REL09/13 identifiers.

Cited by document name only (number not verified):
- CIS Alibaba Cloud Foundation Benchmark v2.0.0 (body requires a CIS Workbench login; some data-protection items use numbers from the Turbot compliance mod and should be checked against the PDF).
- CIS PostgreSQL, MySQL, MongoDB, Ubuntu/Linux benchmarks.
- CIS GCP numbering is from Tenable and Turbot listings, not the CIS PDF.
- SEAL Frameworks: only the Monitoring, Incident Management, Multisig for Protocols and Safe Harbor overview pages were read; other chapter names were confirmed to exist but not read.
- CCSS v9.0 aspects (not sub-clauses).

Written from general knowledge, check before quoting to a client:
- OWASP Docker Security Cheat Sheet rule numbers; OWASP Top 10 CI/CD mapping; OpenSSF Scorecard check names; WSTG-CONF-04.
- Some NIST SP 800-53 control enhancements, AWS Well-Architected SEC01-BP01 and SEC09-BP01.
- Alibaba Cloud Tair `#no_loose_disabled-commands`, Alibaba Cloud KMS `EC_P256K` and GCP `EC_SIGN_SECP256K1_SHA256` names; RAM `acs:SourceVpc`.
- Incident details given by name and year (Wormhole 2022 patch disclosure is "reportedly"; Trust Wallet 2025 cause is "suspected"; Ledger Connect Kit npm 2FA status is disputed and not stated).
- CIS GCP v4.0.0 control number for secrets in Cloud Functions environment variables was dropped (1.17 vs 1.18 across versions); CIS AWS v5.0.0 2.2.4 for backups was dropped for the same reason.
- SEP-0055 (build attestation) text was not retrieved; `stellar.toml` (SEP-1) has no built-in signature, so its items rely on hosting hardening and content monitoring.

## Known gaps
- Middleware items for MongoDB, Kafka, RabbitMQ and Elasticsearch have 2–3 items each; extend when a project needs them.
- OpenZeppelin announced the end of hosted Defender on 2026-07-01 (not re-checked); monitoring items name self-hosted Monitor/Relayer as the replacement.

## Regression run (2026-11-30)
Run on `soroban-verification-service@6ddb1a7` and `soroban-verification-ops@27de434` (the audited commits), with assessment subagents not told the audit results. Several items were written from this audit, so this is a regression check, not an independent test.

| Audit finding | Result |
|---|---|
| ADV-00 Critical, build container escape | Every stage not-met with file:line (HUNT-04/06/07/10, HCTR-01, HXLM-28, HW3S-26) |
| ADV-01 High, rebuild dedup exposes private source | HW3S-25 not-met |
| ADV-02 High, `--env=NAME` inheritance | HUNT-16, HW3S-28 not-met |
| ADV-03 Medium, option-order cache key | HW3S-24 not-met |
| ADV-04 Medium, deployment drift | Missed in the first run (HW3S-29 judged met on Wasm-hash keying). HW3S-29 now requires one ledger snapshot for every check; re-run: not-met, four separate chain reads found |
| ADV-05 Low, prefetch egress | HUNT-13 not-met |
| ADV-06 Low, compressed requests crash APIs | Partial. HEDGE-17 now covers decompressed size; re-run found the framework default limit and marked the item not-met for missing edge limits, not for the crash path |
| ADV-07 Low, threat model overstates guarantees | HAUD-02 now checks doc claims against code; re-run found four unsupported claims |
| SUG-00 private submissions expose source URLs | Added HW3S-37; re-run: not-met |
| SUG-01 leaked upload IDs | Added HW3S-36; re-run: not-met, chain-breaker |

Found beyond the audit (still present on `main` on 2026-11-28 for the first three): staging RDS publicly accessible with 5432 open to 0.0.0.0/0 and no backups; a pull-request-assumable plan role that can read every secret; `docker.sock` still mounted in the builder runner; IAM users without enforced MFA; no WAF; GuardDuty runtime monitoring off.
