# Severity levels (P0–P3)

Level = impact × exploitability. Client reports also show the industry label.

| Level | Industry label | Definition | Typical examples |
|---|---|---|---|
| **P0** | Critical | Direct, irreversible loss with no special conditions | Funds stolen or permanently frozen; arbitrary mint / arbitrary transfer out; unauthorized read/write of other users' data (IDOR exploitable in bulk); authentication bypass; RCE / SQL injection that can read the database; leaked private keys, seed phrases or production secrets; contract can be upgraded or re-initialized by anyone |
| **P1** | High | Serious loss but requires certain conditions, or limited scope | Fund loss requiring market conditions the attacker cannot create in one transaction (multi-block price manipulation, a market state it does not control); privilege escalation to admin; stored XSS that can hijack sessions; SSRF reaching internal metadata; protocol can be DoS'd long-term; LLM prompt injection can trigger side-effecting tool calls |
| **P2** | Medium | Requires multi-step chaining or privileges to exploit, or missing defense in depth | Missing rate limiting; CSRF on low-value actions; information disclosure (stack traces, internal IDs); missing contract events preventing monitoring; missing certificate pinning |
| **P3** | Low / Info | Best practice, code quality, not directly exploitable | Dependency a minor version behind; gas optimization; non-standard logging |

## Rating rules
- **Exploitability**: triggerable by anonymous users → high; by ordinary registered users → medium; requires admin privileges or chaining several vulnerabilities → low. Lower one level when exploitability is low (P0 → P1), but **private-key/fund issues are at least P1** (except owner-only powers, which the centralization rule rates).
- **Evidence**: P0/P1 must give `location (file:line)` + `exploit path` + `impact`. When all three are written from a code path traced in this repository but not yet proven by a PoC or live check (a library's behaviour could not be run, the PoC was blocked by a safety system or ran out of attempts), keep the calibrated level and set `confidence: needs-verification`; such P0/P1 block delivery like confirmed ones until a person verifies them. Only when the exploit path itself cannot be written, downgrade to P2 `needs-verification`. A path whose trigger is a number nobody computed (an attached fee or gas amount is too small, a threshold or limit is crossed) is not written yet: compute the number from the code and the chain's fee or config parameters (or measure it in a test) before rating P0/P1; until then rate P2 `needs-verification` `[SEV-unwritable-path]`.
- **web** follows the OWASP Risk Rating Methodology; **contracts** follow the Immunefi Vulnerability Severity Classification v2.3 (Critical = direct theft or permanent freezing of funds / protocol insolvency).
- **Blocking requirement**: P0 and P1 must be fixed before delivery, or a human (not an AI) signs off accepting the risk with a written reason.

## CVSS 4.0 vector (P0/P1 required, P2 optional)
Every P0 and P1 carries a CVSS 4.0 base vector in `cvss`, e.g. `CVSS:4.0/AV:N/AC:L/AT:N/PR:L/UI:N/VC:H/VI:H/VA:N/SC:N/SI:N/SA:N`. The vector does not replace the rules below; it makes the facts behind a level explicit so they can be checked. Do not compute a numeric score by hand (CVSS 4.0 scoring needs the official lookup tables); write the vector only.

How to read the metrics here: **PR:N** anonymous; **PR:L** an ordinary account (say whether self-signup gives it on a default install); **PR:H** admin, operator or delegated admin. **UI:N** no victim action; **UI:P** one ordinary action (opening a page or link); **UI:A** several or unusual actions. **AT:P** a race, a specific non-default configuration, or other conditions outside the attacker's control. **VC/VI/VA** impact on this application and its data; **SC/SI/SA** impact beyond it (other tenants' systems, the host, connected services).

Ceilings (the level may not exceed these without a `severityRationale` naming the rule in this file that allows it, such as a mandatory upgrade):
| Vector condition | At most |
|---|---|
| PR:H | P2 (P1 when SC or SI is H: a delegated or tenant admin reaching other tenants, the host or a higher role; for a web3 role that the stated trust model limits, use PR:L, see the funds rules) |
| UI:A | P1 |
| AT:P | P1 (funds rules for web3 still apply) |
| AV:L or AV:P (web) | P2 (AI local-tool rules in the web/AI section take precedence) |
| No H in VC, VI, SC, SI (confidentiality and integrity impact Low or None) | P2 |
| Only VA or SA is H | P1 (long-term DoS of the whole service); P2 for one user or a recoverable outage |
| P0 without AV:N, AT:N, PR:N or self-signup PR:L, UI:N or UI:P, and an H in VC/VI/SC/SI | not P0: P1 at most |
| Web3 fund loss that needs a victim action beyond the approvals the product always requires (UI:P or UI:A: accepting an offer, signing a request, depositing after a specific event) | P1 |

Using the product as designed is not a victim action: trusting a collection's membership, a record's frozen flag, a registry entry or a listing the protocol itself shows is UI:N. A control the product exists to enforce (freeze, soulbound, permissioned class, allowlist) that an unprivileged party can bypass is VI:H for that control, not VI:L because "only one record changes".

Floors (to stop high-impact issues being folded into a P2):
| Vector condition | At least |
|---|---|
| AV:N/AT:N/PR:N/UI:N and VC:H or VI:H on other users' data, credentials or code execution | P1, and P0 when the P0 definition above matches |
| AV:N/AT:N, PR:L from self-signup, VC:H or VI:H across a tenant boundary or on this application's credentials | P1 |
| SI:H or SC:H reaching code execution on the server | P1 |

When the level and the vector disagree, fix whichever is wrong and say so in `severityRationale`; a finding whose vector meets a floor but is rated below it needs a rationale citing a downgrade rule from this file.

## Downgrade tags
A finding rated below its matched item's default level names the rule that lowers it, as a tag in `severityRationale` (check_report.py rejects a downgrade without one). Use the tag of the rule you applied; several may apply.

| Tag | Rule |
|---|---|
| `[SEV-item-variant]` | The matched item's own variant level ("P2 when …") |
| `[SEV-exploitability]` | Rating rules: admin privileges or a chain of several vulnerabilities needed, one level lower |
| `[SEV-trust-model]` | The trust model and the owner-only/centralization rule (funds rules) |
| `[SEV-no-exploit-today]` | "No exploit today": at most one level below the code's impact |
| `[SEV-high-vs-medium]` | High (P1) vs Medium (P2) for fund-accounting bugs |
| `[SEV-griefing]` | Griefing cap, and "a freeze is not a theft" |
| `[SEV-liveness]` | Liveness issue with no attacker that an admin can recover |
| `[SEV-deploy-race]` | Racing a deployment or initialization |
| `[SEV-cvss-ceiling]` | A ceiling in "CVSS 4.0 vector" |
| `[SEV-web-idor]` | The IDOR levels under web / AI |
| `[SEV-web-local-tool]` | Local stdio MCP server or CLI tool preconditions |
| `[SEV-web-privileged-role]` | A privileged role such as manager or delegated admin must trigger it |
| `[SEV-web-needs-secret]` | The attacker must already hold another secret or the victim's own factor |
| `[SEV-web-nondefault-config]` | Only when the operator changes the default configuration |
| `[SEV-p2-no-victim]` | "Every P2 names its victim": no one else harmed, so P3 |
| `[SEV-no-impact]` | P3: no fund impact and no functional impact (a wrong stored value others rely on, a reverting function, a control that does not work or stranded tokens are functional impact) |
| `[SEV-unwritable-path]` | Evidence rule: the exploit path cannot be written, so P2 `needs-verification` |

A P3 below its item's default carries `[SEV-no-impact]`, `[SEV-trust-model]` or `[SEV-p2-no-victim]`. A finding two or more levels below its item's default cannot rest on `[SEV-no-exploit-today]` alone.

**Reachability is judged from the attacker's entry points.** "Unreachable", "no caller does this" and "the SDK always passes the right value" are claims about honest callers. Before any downgrade or dismissal on reachability, list the entry points an attacker can call directly (a public instruction or function, a message anyone can send, a transaction built without the official SDK or frontend) and show the line that rejects the harmful input on each of them. Behaviour of the official client, SDK, router or keeper is not a protection unless the on-chain or server code enforces it.

## Calibration rules (correct systematic over- or under-rating)
**Starting point**: the default level of the matched checklist item; a variant level written in the item body ("P1 when …", "rate as P1") takes precedence over the default. Write a `severityRationale` when deviating. The generic calibration bullets below (High vs Medium for accounting, "no exploit today", the freeze rules) adjust a level that the item leaves open; they do not lower an item's explicit variant level, which only the trust-model and owner-only rules can lower, with the item's level quoted in `severityRationale`.

**Order of application** when rules point different ways:
1. The trust model and the centralization rule decide whether a role counts as an attacker.
2. Ceilings and caps bound the level: the downgrade caps, High vs Medium for fund accounting, the CVSS ceilings.
3. Floors and mandatory upgrades raise the level only within those bounds, unless the floor says it overrides a cap (stuck liquidation does).

A floor applies only to the case it names. When a finding matches a floor only by analogy, keep the item default. A floor raises a level at most to the level it names.

### General (all domains)
Not valid reasons to downgrade:
- "Masked by another issue", "SEC-xxx already allows something worse": rate independently as if all other issues were fixed (except chained dependencies). Any downgrade whose `severityRationale` cites another SEC number is withdrawn.
- "Consistent with the SPEC, README or comments": when the spec itself causes fund mismatch or unauthorized access, mark it "spec defect" and keep the level.
- States an ordinary user can naturally reach (empty pool, first deposit, everyone exited, zero fee rate, first purchase, tiny reserves) are not a "privileged precondition"; neither are states produced by a trusted role's **routine operations** (withdrawals, rebalancing, config rotation).
- Enabling an optional feature (SSO, plugins, public sharing, import) is not a "privileged precondition"; the external inputs of these features (IdP profile fields, imported files, webhook payloads) are treated as attacker input.
- User exit (sell, withdraw, redeem) blocked, requiring a third-party donation or admin action to recover: do not downgrade for "small amounts involved" or "anyone can unblock it".
- Rate by the **worst reachable state**, not the typical state: e.g. if with tiny reserves a pre-check value truncates to 0 and any swap passes, rate by the impact in that state.

Not findings, in any domain: reliability, correctness, concurrency and code-style issues with no attacker and no security consequence (a permission request that can hang, a race that only loses the app's own work, a missing `await`, two checks written differently with the same effect). List them in the audit trail's `non-security` appendix so the team still sees them. When the same flaw also lets someone else read, change or block data, it is a finding.

**Every P2 names its victim.** Before filing a P2, write in `severityRationale` who other than the attacker is harmed (another user, the operator, the business, funds held for others) and how. When no one else is harmed, or the harm needs a precondition that is neither filed as a finding nor reachable on a default install, rate P3. A fee charged in the wrong unit or above its cap always has a victim (the payers, or the protocol whose income is wrong): it stays P2. Field audits found P2 the noisiest level (172 P2 in one web backend audit); missing defense in depth without an attack path keeps its item's default, which is usually P3.

### web3 / funds
- When an external program's/contract's semantics can be confirmed from a public IDL or source, it is not "insufficient evidence": keep the level, `confidence: likely`.
- Fund accounting errors (overcharge, undercharge, locked funds) are at least P2; this is a floor, not a target to push down to: "the deviation is bounded" is not a reason to go below it.
- A blocked time-windowed flow (presale, auction, claim period, graduation/migration, vesting cliff) counts as a permanently lost opportunity: at least P1.
- Estimate rounding/inflation losses at the **supply at attack time**: with a tiny supply "one share" may equal the attacker's entire donation; do not write "at most 1 wei / one share".
- Downgrade caps:
  - Liveness issues with no attacker that an admin can recover (backfill loop too long, misconfiguration causing a pause) → P2.
  - **Stuck liquidation is a solvency issue, not liveness**: when liquidation, debt repayment or a shared health/solvency check that every position goes through can be blocked (one listed market, oracle or callee that reverts inside the loop), bad debt accrues while it is stuck, which is loss to lenders. Rate P1 whether or not anyone triggers it on purpose, and even if an admin can later delist the market; the "admin can recover" and griefing caps around this bullet do not lower it. P0 only when an unprivileged party can cause the block at will and the resulting bad debt is unbounded.
  - Griefing where the attacker gains nothing (others pay more gas, delays, repeated payment to sustain, a fee paid again to the protocol, or an account, ticket or position locked until someone acts with no value moved to the attacker) → P2. P1 only when it freezes or destroys other users' principal with no way to recover it, blocks a time-windowed flow, or stops the whole protocol for a long time; never P0 when it causes no fund loss or permanent freeze (a freeze is not a theft). An item default of P0 lowered by this rule goes to P2, not one level. Two griefing cases are P1, not P2: (a) any unprivileged party can permanently block a chosen user's exit, account, subscription or core function, and "the victim can repair it" does not count as recovery when the attacker can break it again at once for little cost; (b) any unprivileged party can wipe, rewrite or redirect other users' earned rewards, reward weights or claim records (an impact score, a contribution record, a validator list that dilutes rewards), so the loss is permanent for the victim even though the attacker gains nothing.
  - Things only the owner/admin can do (centralized privileges, upgrade key custody, can set arbitrary fee rates on future activity; an owner setter that hurts a beneficiary/fee recipient the owner itself designated) → P3, listed in the centralization appendix of both reports, unless one of these holds; listing "the admin can do bad things" as P1/P2 is noise.
    - **An unprivileged amplifier**: the admin action is routine, but an unprivileged party turns it into a loss (front-running or racing the change, a setter that applies retroactively to accrued value, an asymmetric formula the change exposes, or a path by which a non-admin obtains the privilege). Rate the amplified path as an ordinary finding.
    - **The stated trust model limits the role**: the README, audit or contest scope, docs or NatSpec say the role must not be able to take user funds, or mark it limited-trust or untrusted (vault curator, strategist, keeper, market creator, a role anyone can obtain). Then the role is an attacker for this finding: rate it at the level of the loss it causes, and treat its PR as L when applying the CVSS ceilings. Quote the trust statement and its file in `severityRationale`.
    - **A routinely posted price input**: a role whose normal operation is to post an input of an exchange rate, share price, reward ratio or fee applied to existing principal (an operator updating the rate each epoch, a keeper posting a price), with no bound in code on each update → P2, because routine updates make a mistake or key compromise likely and each one reprices every holder at once. This rule alone does not go above P2. It does not apply when the code bounds each update (maximum change per update, minimum/maximum rate) or when the parameter is set once by the owner and not routinely; those stay P3.
    - **One finding per power**: each owner power that can harm users is its own finding with its own location, even at P3 ("accepts any pool address", "accepts any tokenId", "can drop a staked position from NAV" are three findings, not one "centralization" finding). Before rating it, check it like any other code: an owner-supplied id or address that is not tied to the protocol's own state (EVM-115) or a missing bound is a bug in the function, and the centralization rule decides only its level.
    - **A routine admin action with a side effect**: when the admin's normal, non-malicious use of a function (changing a configured asset, running a settlement or genesis step, rotating a pool) strands, overwrites or miscounts users' funds, the bug is in the code, not in the admin's trust: P2, not P3 `[SEV-trust-model]`.
    - When the trust model is "not stated", owner powers that move or freeze user funds directly (not only change parameters) stay P3 but are listed first in the centralization appendix as assumptions the client must confirm.
- **Racing a deployment or initialization**: front-running an initializer, a first configuration or a first deposit in the window between deployment and the team's own setup call → P2 when the team's call then fails or the takeover is visible before users arrive (the team redeploys), whatever the item's default. P1 only when the takeover can go unnoticed and user funds arrive afterwards, or the deployment script does not check the result. The AT:P ceiling does not decide this case: apply this rule and tag it `[SEV-deploy-race]`.
- **Flash-loanable capital is not a condition**: when the attack is profitable with capital borrowed and repaid in the same transaction (flash loan, flash swap, flash mint) and needs no victim action, rate it as unconditional theft (P0), not as "requires specific market conditions". Multi-block manipulation, a race the attacker may lose, or a pool state the attacker cannot create keep it at P1. P0 also needs the loss per attack to be unbounded or a large share of user principal; when it is capped by pool depth, a fee, a per-transaction limit or one user's position, rate P1.
- **"The contract holds no funds in normal use"** is a downgrade claim to verify like a dismissal: list every path that leaves tokens or ETH in the contract or gives it the power to move user funds (refunds, failed bridge or swap returns, dust, fee accrual, standing user approvals to it, direct transfers users make by design), and in live mode read the deployed balance and allowances. If any path exists, rate by the worst reachable balance, not the typical one.
- **High (P1) vs Medium (P2) for fund-accounting bugs** (benchmarks rate these one level high most often). Rate P2, not P1, when the realistic worst case is one of:
  - only yield, rewards, fees or emissions are misallocated (paid to the wrong party, for an idle period, or at a retroactive rate), and no user's principal can be taken or frozen; this bullet does not cover an unprivileged party taking other users' accrued rewards at will (repeatable, any pool): rate that like theft of principal (P0 when unbounded and unconditional), nor wiping them (griefing case (b) above, P1);
  - a value is misstated temporarily and corrects itself through a normal call anyone can make (a reset, a sync, the next accrual), and the gap is exploitable only inside that window; this does not apply when the party who profits from the stale value is the one who decides whether the correcting call happens (a borrower who need not refresh a cached price before borrowing);
  - a one-time window at deployment, initialization or migration, when the steps are documented and the window is short;
  - the loss is a small, bounded fraction per occurrence (rounding, a capped fee, a dust share) that does not compound.
  Keep P1 when other users' principal can be taken or frozen under realistic conditions, when the misallocation compounds without limit, or when the window can be reopened at will by the attacker. State which bullet applies in `severityRationale`. This narrows the "accounting errors at least P2" floor; it does not lower anything below P2.
- **"No exploit today" is not a downgrade below the code's impact.** When the flaw is in the code but the harmful input is not produced by the current deployment, configuration or callers (no such mint listed yet, the caller program happens to pass the right account, a feature is unused), rate the code path by its impact at most one level lower (never two), and state the missing condition in `severityRationale`. A build or configuration that is not deployed (a development build without the release feature, a test or example config) is not the current deployment: when the deployed artifact is not affected, this rule does not apply; rate by the item's variant for undeployed builds, or P3 `[SEV-no-impact]`. Rating a High-impact flaw P3 for this reason is wrong; P3 needs no fund or functional impact.
- **Earned value made unclaimable is a freeze, not a misallocation**: when rewards, fees or interest already accrued to users can never be claimed (accumulator not settled before a kill, migration or removal), rate it like frozen user funds: P1 only when all holders' accrued value is lost and the amount is unbounded or large; a loss limited to one period, one reward token or a subset of users stays P2. The "only yield is misallocated" P2 bullet above covers value paid to the wrong party or for the wrong period, not value that can never be claimed.
- **Liquidity reserved for others is principal**: a path that lets one user withdraw or burn past a queue, ticket or cooldown and take liquidity reserved for others' pending withdrawals is direct loss of their principal, rated by the amount it can take, not as a fairness or ordering issue.
- **A protective control that is off for every user is not a time lock.** When a check that protects all users (a deny list, a withdrawal delay, a pause, a cap, a signature check) can be skipped or is disabled for everyone, rate the protected loss (usually P1), not "only delays" or "no principal taken". This does not apply when only the owner or an admin can switch the control off (centralization rule above), or when the control protects only the caller.
- When P0 is justified by "profitable", `severityRationale` states the net profit of a single call; if the net profit is on the order of one call's gas or depends on the gas price, treat it as griefing (at most P1).
- **A transfer outside what the user authorised is unauthorised movement**: a delegation, subscription, allowance or stream that pays before its start, after its end, above its amount or period cap, or to a payee other than the one approved → P1 at least, whatever the item's default.
- P3 is only for issues with no fund or functional impact. Functional impact includes: a stored value that other code or users rely on is wrong (total supply, vote or uptime counts, ratings, prices); a function reverts for valid input; a control (pause, freeze, limit, soulbound) does not do what its code or docs say; tokens are stranded in a contract. These are P2, and `[SEV-no-impact]` does not apply to them. P3 is otherwise only for issues with no fund or functional impact, except owner-only powers rated by the centralization rule above (they stay P3 by that rule and are listed in the centralization appendix). Anything that makes a fund or protocol function **permanently unusable** (always reverts, state can never be changed again) is not P3: at least P2.

### web / AI (commonly over-rated in benchmarks)
- IDOR / missing object-level authorization that needs an ordinary logged-in account:
  - Only leaks names/counts/existence → P2 (floor; must not be P3).
  - Only reads other users' configuration metadata (server addresses, usernames, rules, settings) → P2.
  - Reading, modifying or deleting other users' non-credential data (documents, files, conversations, settings) within the same instance/tenant → P2. Deleting or rotating another user's credentials or API keys → P1.
  - Exception, the product's core asset: when the data is what the product exists to hold for each user (files in a file manager, documents in a document system, messages in a chat or mail app, repositories in a code host), **and** any ordinary account without extra granted permissions (self-signup on a default install, or the default role) can read or write it **for any victim**, not only a few guessable objects → P1. State in `severityRationale` what the core asset is and how the attacker's account is obtained. Settings, metadata, names and counts stay under the bullets above.
  - Crossing a tenant/organization boundary, or bulk enumeration of all users' sensitive personal data (ID documents, financial, medical, full private documents) → P1.
  - P0 only when: reachable anonymously; or any **newly registered user with no granted permissions** can bulk-obtain this application's credentials, password hashes or session tokens. Third-party service secrets (email, storage, integration passwords) are not this application's credentials: rate P1.
  - The attacker must first be granted some model/object permission (add_*/change_*, object-level sharing) that new users do not have by default → lower one more level, floor P2.
  - A delegated admin role exceeding its authority with destructive actions (delete users, delete objects) but unable to escalate privileges with it → at most P2.
- A **local stdio MCP server / local CLI tool** whose precondition is "prompt injection succeeds + client auto-approves tool calls" → lower the item's default level by two, floor P2; only one of these conditions needed → lower by one. Do not downgrade for "requires injection" for server-side agents, remote/unauthenticated servers, or when a zero-interaction injection source exists (web fetching, mail ingestion, document sync enabled by default); the same injection source cannot be used in one place to keep the level and in another to downgrade.
- Requires a privileged role such as manager / delegated admin to trigger (writing a stored-XSS field, changing settings) → lower one level. Escalating from such a role to admin → P2; can only change admin-only settings without obtaining an admin session or permissions → P3. P1's "privilege escalation to admin" refers only to ordinary users.
- The attacker must already hold another secret (API key, invite link) to exploit → lower one level, floor P2; must already hold **the victim's own authentication factor** (password, recovery code, TOTP seed) → at most P2. Public identifiers or identifiers visible on the page (embed IDs, public link IDs) are not secrets and cannot justify a downgrade.
- Issues that appear only when the operator **changes the default configuration** (disabling auth, exposing internal addresses, turning on a switch that defaults to `NO`/`false`) → P2; no downgrade when the default configuration is affected. Difference from "enabling an optional feature" above: features like SSO, sharing and import are normal product usage and their external inputs are treated as attacker input; only settings that are off by default and documented as risky count as changing the default configuration.
- Merely listing a dependency CVE without explaining a reachable code path is not a P0/P1 finding.
- Placeholder secrets in sample configs (`.env.example`, docs) → P3; rate as a leak only when the code falls back to that value at runtime.

### wallet / client / cryptographic libraries (commonly under-rated in benchmarks)
- A wallet, extension, mobile app or embedded-wallet issue that lets a website, deep link, QR code, dApp message or another installed app obtain keys or seed material, get a signature the user did not see, or approve a transaction → P0 when it needs no user action beyond visiting or opening the attacker's content, P1 when it needs one ordinary confirmation the UI makes look safe. "The user must click" or "user error" does not lower it when the prompt hides or misstates what is signed.
- Secret material that leaves the device or the secure store (vault exported in a QR code, cloud backup, logs, crash reports, a WebView's storage; clipboard copies follow WAL-07) → at least P1 when an attacker can reach it without the device unlock factor; encrypted only with the wallet password → P2 floor.
- Cryptographic protocol code (MPC/TSS, threshold signing, OT, nonce generation): one-time secret material that the API lets callers reuse (cloneable presignatures or triples, retry after abort) or a missing session/context binding → at least P1, because reuse leaks the key; documentation that says "never reuse" does not lower it unless the API enforces single use. Secret-dependent timing in signing or hashing on secret data → P2 floor.
- Rate client issues on what the attacker obtains (keys, signatures, funds, the victim's session), not on the code location; "frontend only" is not a downgrade.

### Mandatory upgrades
- The victim's **own client** automatically attaches a session token, API key or Basic credentials to requests sent to an attacker-controlled host, with zero clicks or one ordinary click, and the credential gives account-level access → P0 (equivalent to account takeover). A narrowly scoped or short-lived token, or a chain that needs several unusual user actions, stays at the matching item's level. This does not apply to a server replaying a user's saved third-party secret on their behalf (webhooks, integrations); rate those under the SSRF/credential-leak items.
- A signed voucher/claim ticket not bound to the claiming address, so any holder can claim on someone's behalf → P0.
