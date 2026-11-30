# Questionnaire

Ask only what Step 1 did not settle, one question at a time, in this order. Each question lists its options with the recommended option first; the recommended option is the secure posture we advise, not a guess about the project. Record the answer and the item tags it affects. Two kinds of questions:
- **Discovery questions** establish tags: Q1–Q4 (where infrastructure lives, clouds, environment separation, user-code execution) and Q10–Q12 (backend signing, custody, external audit). Ask each one whose answer Step 1 did not settle, even though the tag it would set is missing; a missing tag is exactly what it is there to find. Q10 and Q11 may be skipped only once the project is confirmed not to be Web3; Q12 applies to every project.
- **Topic questions** (Q5–Q9, Q13, Q14) refine a domain. Skip one only when its prerequisite is confirmed absent (Web3 questions when the repo has no chain code and the user confirms the project is not Web3; Q14 when there is no public domain), not merely because a tag was not detected.

## Q1 Where does the infrastructure code live?
- **In a separate repository; I will give the path (Recommended to include)**: add it to the scope and repeat Step 1 on it.
- In this repository: re-check the folders listed in inventory.md.
- There is no infrastructure code; resources were created in the console: every cloud item becomes `needs-confirmation`, and add a gap "infrastructure is not managed as code" (HSUP items on IaC).
- Not sure.

## Q2 Which clouds or hosting run production?
Multiple answers allowed: AWS / GCP / Alibaba Cloud / self-hosted or VPS / other (name it). Sets `aws`, `gcp`, `aliyun`, `selfhosted`.

## Q3 Are production, staging and development separated?
- **Separate cloud accounts or projects per environment (Recommended)**
- Same account, separated by network and naming
- Same account and network
Affects HIAM environment-isolation items and blast-radius notes.

## Q4 Does the system run code, builds or files that users submit?
- **No** — or — **Yes, and it runs in a dedicated isolation layer (gVisor, Firecracker, Kata or a separate VM per job) (Recommended when yes)**
- Yes, in Docker containers on shared hosts
- Yes, in CI runners
Sets `untrusted-code` (and `build-service` for compile/verify services). Any "yes" raises the untrusted-code and container items (prioritization.md).

## Q5 How do people reach production consoles and servers?
- **SSO with phishing-resistant MFA, no long-lived personal cloud keys, session manager instead of SSH (Recommended)**
- Individual cloud users with MFA
- Shared accounts or no MFA
Affects HPPL, HHOST (SSH), HIAM items.

## Q6 What is in front of the public endpoints?
- **CDN plus WAF with managed rules and rate limits; origin accepts only CDN traffic (Recommended)**
- Load balancer only
- Services exposed directly
Affects HEDGE and HNET items.

## Q7 What security monitoring is turned on?
Multiple answers: cloud audit logs in a separate account / threat detection (GuardDuty, Security Command Center, Alibaba Cloud Security Center) / alerts to an on-call channel / runtime detection on hosts / none. Affects HLOG and HMON items.

## Q8 How are backups protected?
- **Immutable (object lock / vault lock), copied to a separate account, restore tested in the last 6 months (Recommended)**
- Automated backups in the same account
- No regular backups
Affects HBAK items.

## Q9 (Web3) Who controls privileged contract roles after deployment?
- **A multisig (for example Safe, or a Stellar multisig account) with independent signers, plus a timelock for upgrades (Recommended)**
- A multisig without timelock
- A single key held by the team
- Not decided
Affects HW3K and HW3O items; a single key raises the on-chain admin items.

## Q10 (Web3) Does any backend sign transactions, and where is the key?
- **Yes, in a KMS or HSM key that cannot be exported, behind a policy engine (Recommended)**
- Yes, from an environment variable or secret store
- No backend signing
Sets `signer` / `hot-wallet`; affects HW3K items.

## Q11 (Web3) Does the project hold or move user funds off-chain?
- No — or — **Yes, with withdrawal limits, manual review above a threshold and reconciliation (Recommended when yes)**
- Yes, fully automated
Sets `custody`.

## Q12 (Web3) What is the external audit plan?
- **Audit scope covers contracts and the off-chain components, build pipeline and infrastructure repository (Recommended)**
- Contracts only
- No external audit planned
Sets `external-audit`; "contracts only" is itself a gap in HAUD items: auditors often read the ops repository anyway.

## Q13 (Web3) Is there on-chain monitoring and an incident plan?
- **Real-time alerts on privileged calls and large outflows, a written runbook, a contact list including SEAL 911, a tested pause (Recommended)**
- Alerts only
- None
Affects HW3M items.

## Q14 (dApp) Are the project domains locked?
- **Registry lock and registrar lock, registrar account on hardware-key MFA, DNSSEC and CAA (Recommended)**
- Registrar lock only
- Not sure
Affects HDAPP items.
