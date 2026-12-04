# Prioritization

## Levels
| Level | Meaning |
|---|---|
| **Must** | One control that alone cuts a whole class of high-impact attack chains, or an industry baseline whose absence auditors rate High or Critical. Do before delivery. |
| **Should** | Important, but another layer usually stands in front of it. Plan it into the next iteration. |
| **Nice** | Further hardening; do when the higher levels are done. |

Every item file gives a default level. Start from it.

## Raise for the project's risk triggers
Raise an item one level (Nice → Should, Should → Must) when the project has one of these triggers **and** the item matches the trigger's last column. Write the trigger in `priorityReason`.

| Trigger | Holds when | Raise items tagged |
|---|---|---|
| `untrusted-code` | The system runs user-supplied code, builds or plugins | `untrusted-code`, `docker`, `k8s`, `managed-containers`, `build-service` |
| `build-service` | It compiles or verifies code as a service | `build-service`, `untrusted-code`, `ci` |
| `custody` | It holds or moves user funds | `custody`, `hot-wallet`, `signer`, `payments` |
| `signer` | A backend signs transactions | `signer`, `hot-wallet`, and every item in `items-secrets.md` |
| `onchain-admin` | The team controls privileged contract roles | `onchain-admin` |
| `bridge` | It runs bridge validators or relays messages | `bridge`, `relayer` |
| `external-audit` | A third-party audit is planned | every item in `items-audit.md`, and every chain-breaker on a path that handles untrusted input, keys or funds |

An item is raised at most one level. A Must stays Must.

## Mark chain-breakers
Set `chainBreaker: true` on an item when, in **this** project, it alone stops an attacker who already has code execution or a foothold from reaching the next stage: host root, cloud credentials, other tenants' data, signing keys, funds or the ability to publish a forged result. Typical chain-breakers:
- no container-runtime socket in any container that is near untrusted input (HCTR, HUNT);
- isolation layer for untrusted code (separate kernel, single-use host);
- instance metadata unreachable from workloads, IMDSv2 with hop limit 1 (HIAM, HNET);
- narrow workload identities; build hosts with no push or deploy rights (HIAM);
- keys in KMS/HSM, not in environment variables (HW3K, HKEY);
- privileged contract roles behind a multisig and timelock (HW3K, HW3O);
- registry lock on the project domain (HDAPP);
- immutable, separate-account backups (HBAK).

Detection and recovery controls are not chain-breakers: logging, monitoring, alerting, restore drills, and people or process items that only train, review or respond (security training, access reviews, incident runbooks). They find or undo an attack, they do not stop it (immutable backups above are the one exception, because they stop ransom and wipe). Preventive access controls in the people domain, such as phishing-resistant MFA or just-in-time production access, are judged like any other item. Mark only items that cut a stage of an attack path this project actually has, and name that stage in `priorityReason`. A project usually has a few per stage, 10–30 in total; when more than 30 are marked, re-check each against this definition before writing the file.

A chain-breaker that is `not-met` on a path that handles untrusted input, keys or funds is the first line of the report, whatever its level.

## Report order
1. Open chain-breakers (`not-met` or `needs-confirmation`).
2. Must: `not-met`, then `needs-confirmation`.
3. Should, then Nice, same order.
4. `met` items, grouped by domain, in the internal report only.
