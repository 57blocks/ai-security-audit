# Domain index

Read a domain file when any of its item tags matches the project profile (Step 3 of SKILL.md). Within a file, an item applies when it is tagged `all` or shares a tag with the profile. The tag column lists the most common tags in each file; the item lines are authoritative.

| Domain | File | Prefix | Items | Must/Should/Nice | Most common tags |
|---|---|---|---:|---|---|
| Network and internal traffic | [items-network.md](items-network.md) | `HNET` | 20 | 9/10/1 | `cloud`, `all`, `selfhosted`, `ci`, `k8s`, `untrusted-code`, `api`, `pii` |
| WAF and edge | [items-edge.md](items-edge.md) | `HEDGE` | 20 | 4/11/5 | `public-web`, `api`, `cloud`, `object-storage` |
| Hosts and servers | [items-host.md](items-host.md) | `HHOST` | 21 | 5/12/4 | `cloud`, `selfhosted`, `k8s`, `untrusted-code`, `docker`, `all`, `ci`, `build-service` |
| People, identity and access | [items-people.md](items-people.md) | `HPPL` | 20 | 7/11/2 | `team`, `cloud`, `all`, `ci` |
| Containers and orchestration | [items-container.md](items-container.md) | `HCTR` | 21 | 8/13/0 | `k8s`, `docker`, `managed-containers`, `ci`, `cloud`, `aws`, `gcp`, `aliyun` |
| Running untrusted code | [items-untrusted.md](items-untrusted.md) | `HUNT` | 27 | 18/8/1 | `untrusted-code`, `build-service`, `ci`, `docker`, `multi-tenant`, `cloud` |
| Supply chain and CI/CD | [items-supply.md](items-supply.md) | `HSUP` | 20 | 7/10/3 | `ci`, `all`, `docker`, `k8s`, `managed-containers`, `cloud`, `build-service` |
| Code repositories and git leaks | [items-git.md](items-git.md) | `HGIT` | 17 | 9/7/1 | `team`, `all`, `public-web`, `dapp-frontend`, `ci`, `docker`, `cloud`, `k8s` |
| Cloud IAM and least privilege | [items-iam.md](items-iam.md) | `HIAM` | 21 | 12/8/1 | `cloud`, `ci`, `docker`, `k8s`, `team`, `untrusted-code`, `signer`, `gcp` |
| Secrets and credentials | [items-secrets.md](items-secrets.md) | `HKEY` | 18 | 7/9/2 | `all`, `cloud`, `api`, `team`, `ci`, `postgres`, `mysql`, `public-web` |
| Databases, caches, queues and storage | [items-middleware.md](items-middleware.md) | `HMW` | 28 | 14/11/3 | `postgres`, `mysql`, `redis`, `mongodb`, `kafka`, `elasticsearch`, `rabbitmq`, `object-storage` |
| Data protection | [items-data.md](items-data.md) | `HDATA` | 20 | 8/12/0 | `all`, `pii`, `object-storage`, `cloud`, `selfhosted`, `postgres`, `mysql`, `redis` |
| Logging | [items-logging.md](items-logging.md) | `HLOG` | 22 | 8/13/1 | `cloud`, `all`, `k8s`, `ci`, `public-web`, `api`, `object-storage`, `pii` |
| Backup and recovery | [items-backup.md](items-backup.md) | `HBAK` | 19 | 8/10/1 | `all`, `cloud`, `postgres`, `mysql`, `mongodb`, `object-storage`, `selfhosted`, `pii` |
| Monitoring and incident response | [items-monitoring.md](items-monitoring.md) | `HMON` | 23 | 9/14/0 | `cloud`, `all`, `k8s`, `docker`, `ci`, `managed-containers`, `untrusted-code`, `build-service` |
| Web3 signing keys | [items-web3keys.md](items-web3keys.md) | `HW3K` | 20 | 13/7/0 | `onchain-admin`, `custody`, `hot-wallet`, `relayer`, `signer`, `web3`, `oracle`, `bridge` |
| Web3 off-chain services | [items-w3offchain.md](items-w3offchain.md) | `HW3S` | 35 | 21/14/0 | `custody`, `build-service`, `signer`, `rpc-node`, `oracle`, `bridge`, `web3`, `relayer` |
| Stellar and Soroban operations | [items-stellar.md](items-stellar.md) | `HXLM` | 30 | 15/13/2 | `stellar`, `signer`, `rpc-node`, `onchain-admin`, `ci`, `build-service`, `indexer`, `pii` |
| Deployment, upgrades and on-chain roles | [items-w3ops.md](items-w3ops.md) | `HW3O` | 27 | 16/10/1 | `onchain-admin`, `web3`, `custody`, `team`, `oracle`, `stellar`, `ci`, `evm` |
| On-chain monitoring and incident response | [items-w3monitor.md](items-w3monitor.md) | `HW3M` | 26 | 11/14/1 | `web3`, `custody`, `all`, `onchain-admin`, `oracle`, `team`, `evm`, `rpc-node` |
| Wallet products | [items-wallet.md](items-wallet.md) | `HWAL` | 27 | 13/11/3 | `wallet-mobile`, `wallet-extension`, `wallet-embedded`, `ci`, `evm`, `custody`, `external-audit`, `rpc-node` |
| dApp frontends and domains | [items-dapp.md](items-dapp.md) | `HDAPP` | 26 | 13/11/2 | `dapp-frontend`, `public-web`, `ci`, `team`, `evm`, `object-storage`, `external-audit`, `onchain-admin` |
| External-audit readiness | [items-audit.md](items-audit.md) | `HAUD` | 26 | 14/10/2 | `external-audit`, `web3`, `onchain-admin`, `untrusted-code`, `build-service`, `api`, `relayer`, `stellar` |

Total: 534 items.

## Tag vocabulary

`aliyun`, `all`, `api`, `aws`, `bridge`, `build-service`, `ci`, `cloud`, `custody`, `dapp-frontend`, `docker`, `elasticsearch`, `evm`, `external-audit`, `gcp`, `hot-wallet`, `indexer`, `k8s`, `kafka`, `managed-containers`, `mongodb`, `multi-tenant`, `mysql`, `object-storage`, `onchain-admin`, `oracle`, `payments`, `pii`, `postgres`, `public-web`, `rabbitmq`, `redis`, `relayer`, `rpc-node`, `selfhosted`, `signer`, `solana`, `stellar`, `team`, `untrusted-code`, `wallet-embedded`, `wallet-extension`, `wallet-mobile`, `web3`

Meaning of the less obvious tags: `cloud` any public cloud; `untrusted-code` the system runs user-supplied code, builds or plugins; `onchain-admin` the team controls privileged contract roles; `signer` a backend signs transactions; `custody` the system holds or moves user funds; `build-service` compiles or verifies code as a service; `external-audit` a third-party audit is planned; `team` people and process. Detection signals for each tag: [inventory.md](inventory.md).

## Item format

```
### HIAM-04 Title · default Must
- **Tags**: when the item applies
- **Do**: the control
- **Breaks**: the attack chain it cuts
- **Applies when** / **AWS** / **GCP** / **Alibaba Cloud** / **Self-hosted**: how to implement it per platform
- **Verify**: what to grep in the repo or which command or console path proves it
- **Incident**: a real incident it would have stopped (optional)
- **Related**: the same control in another domain
- **Source**: standards and documents
```
