# Inventory signals

Scan the scope for these signals and record each tag with one evidence path. A signal proves a tag; the absence of a signal proves nothing (infrastructure is often in another repository), so list missing areas for Step 2.

## Cloud and hosting
| Tag | Signals |
|---|---|
| `aws` | Terraform `provider "aws"`, `*.tf` with `aws_` resources, CDK (`aws-cdk-lib`), `serverless.yml` with `provider: aws`, SAM `template.yaml`, `@aws-sdk/*`, `boto3`, ECR/ECS/EKS references in workflows |
| `gcp` | `provider "google"`, `google_` resources, `@google-cloud/*`, `google-cloud-*` Python packages, `gcloud` in workflows, `app.yaml`, Cloud Run/GKE manifests |
| `aliyun` | `provider "alicloud"`, `alicloud_` resources, `@alicloud/*`, `aliyun-python-sdk-*`, `aliyun` CLI in workflows, ACK/SAE/ECI references |
| `selfhosted` | Ansible playbooks, `docker-compose*.yml` used for production, systemd units, plain VPS deploy scripts (`ssh … && docker compose up`), no cloud provider |
| `cloud` | Any of `aws`, `gcp`, `aliyun` |

## Runtime
| Tag | Signals |
|---|---|
| `docker` | `Dockerfile`, `docker-compose*.yml`, `docker run` / `docker build` in scripts or code (`dockerode`, `docker` Python SDK) |
| `k8s` | Kubernetes manifests (`kind: Deployment`), Helm charts, Kustomize, `kubectl`/`helm` in workflows, EKS/GKE/ACK resources |
| `managed-containers` | ECS task definitions, Fargate, AWS Batch, Cloud Run, SAE/ECI, App Runner |
| `untrusted-code` | The product runs code, builds, scripts, plugins, notebooks or containers supplied by users: build or compile endpoints, "deploy from repo", sandbox/runner services, CI runners for outside contributors, code execution tools |
| `build-service` | Compile, build or source-verification as a service (contract verification, reproducible build checks, preview builds) |
| `ci` | `.github/workflows/`, `.gitlab-ci.yml`, `Jenkinsfile`, `.circleci/`, `bitbucket-pipelines.yml`, `cloudbuild.yaml`, `buildspec.yml` |

## Application surface and data
| Tag | Signals |
|---|---|
| `public-web` | A web frontend or site served to the internet; CDN or load balancer config; Next.js/Vite/static hosting |
| `api` | HTTP/gRPC/GraphQL server code, API gateway config |
| `postgres` `mysql` `mongodb` `redis` `kafka` `rabbitmq` `elasticsearch` | Client libraries, connection strings, compose services, managed-service resources (RDS, Cloud SQL, ApsaraDB, ElastiCache, Memorystore, Tair, MSK, OpenSearch) |
| `object-storage` | S3/GCS/OSS buckets in IaC or SDK calls, presigned URLs |
| `pii` | User profiles, KYC, emails, phone numbers, addresses, identity documents (SEP-12), analytics with user identifiers |
| `payments` | Payment provider SDKs, fiat on/off-ramp, invoicing |
| `multi-tenant` | Tenant or organization IDs scoping data, per-customer workspaces, private vs public submissions |

## Web3
| Tag | Signals |
|---|---|
| `web3` | Any of the chain tags below, or wallet/RPC libraries (`ethers`, `viem`, `web3`, `@solana/web3.js`, `@stellar/stellar-sdk`, `wagmi`) |
| `evm` | `*.sol`, `foundry.toml`, `hardhat.config.*`, `ethers`/`viem` |
| `solana` | `Anchor.toml`, `solana-program`, `@solana/web3.js` |
| `stellar` | `soroban-sdk` in `Cargo.toml`, `@stellar/stellar-sdk`, `stellar-cli` in scripts, `stellar.toml`, Horizon/Stellar RPC URLs, SEP endpoints |
| `onchain-admin` | Contracts with owner/admin/upgrader/pauser roles, upgrade functions (`upgradeTo`, `update_current_contract_wasm`), deployment scripts that set roles |
| `signer` | Backend code that signs transactions or messages: private keys loaded from env or files, KMS sign calls, signer services, `Keypair.fromSecret`, `Wallet(privateKey)` |
| `hot-wallet` | Automated payouts, withdrawals, gas top-ups, faucet, treasury bots |
| `custody` | Deposit addresses, withdrawals, user balances held off-chain, treasury management, exchange-like flows |
| `rpc-node` | Self-hosted node configs (geth, reth, stellar-core, Horizon, Stellar RPC, solana-validator), RPC provider keys |
| `indexer` | Event listeners, subgraphs, block scanners, ingestion jobs writing chain data to a database |
| `relayer` | Relayers, keepers, bots, meta-transaction or fee-bump services, channel accounts |
| `oracle` | Price feeders, oracle update jobs, off-chain data pushed on-chain |
| `bridge` | Cross-chain messaging, bridge validators or guardians, lock/mint flows |
| `wallet-extension` | Browser extension `manifest.json` with wallet code |
| `wallet-mobile` | Mobile app with key generation, seed phrases or signing (Flutter, React Native, Swift, Kotlin) |
| `wallet-embedded` | Embedded or social-login wallets, MPC key shares, passkeys, account abstraction (bundler, paymaster, session keys) |
| `dapp-frontend` | Frontend that connects wallets (WalletConnect/Reown, wagmi, Freighter, Phantom adapters) |
| `external-audit` | Audit reports or scope documents in the repo, audit-related issues, or the user says an external audit is planned (assume it for Web3 projects unless told otherwise) |

## People and process
| Tag | Signals |
|---|---|
| `team` | Always applies to delivered projects: someone operates the cloud accounts, repositories and keys |

## Where to look first
`infra/`, `terraform/`, `deploy/`, `ops/`, `k8s/`, `helm/`, `charts/`, `.github/workflows/`, `docker-compose*.yml`, `Dockerfile*`, `scripts/`, `.env.example`, `config/`, `README*` (deployment sections), `docs/` (runbooks, threat models), and the code paths that start processes or containers (`spawn`, `exec`, `docker run`, `subprocess`).
