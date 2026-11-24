---
name: sec-code
description: >-
  Secure-coding playbook for writing or changing code. Load before implementing or editing HTTP endpoints, handlers,
  server actions, database queries, authentication, sessions and tokens, permissions and multi-tenancy, file upload or
  download, outbound URL requests, webhooks and payments, secrets and config, LLM prompts and tool calls, smart contract
  functions (Solidity, Vyper, Anchor, Soroban, Move, TON), mobile storage and deep links, or wallet signing. Turns the
  task into a few concrete security requirements, gives the secure way to write each feature per framework, and ends
  with the security self-check.
user-invocable: false
paths: ["**/*.{ts,tsx,js,jsx,mjs,cjs,vue,svelte}", "**/*.py", "**/*.{java,kt,kts}", "**/*.go", "**/*.php", "**/*.rb", "**/*.cs", "**/*.rs", "**/*.{sol,vy}", "**/*.move", "**/*.{fc,func,tact,tolk}", "**/*.{swift,m,dart}", "**/*.{sql,graphql,proto,tf}", "**/Dockerfile", "**/*.{yml,yaml}", "**/.env*"]
---

# sec-code: write it secure the first time

For the agent writing code, in an interactive session or an unattended pipeline. Everything here happens inside your own work: do not ask the user questions about it, and add nothing to your reply except the last-line self-check (plus one line when Step 1.5 applies).

Read [sec-core](../sec-core/SKILL.md) for the "Never" list and the P0–P3 scale; this skill is how to meet them while building.

## When it applies
The change adds or edits any of: an entry point (route, handler, resolver, server action, RPC, CLI command, queue consumer, contract or program function, deep link); a query or other interpreter call; authentication, sessions, tokens or permissions; files or outbound URLs; money, balances, quotas or state machines; secrets, config or deployment files; LLM prompts, tools or model output handling; key or signature handling.

Pure copy, styling, docs or test-only changes: skip Steps 1–2 and end with `Security self-check: pass (no sensitive changes)`.

## Step 1: requirements, before the first edit
1. **Name what you are building** in the card table below (one task often touches several cards: an order endpoint is access + input + query). Read each matching card, then the section of your framework's file for those cards. Read them in full with the Read tool; do not cut them with `head`, `sed` or `grep`, because the part you skip is usually the one you need.
2. **Write 3–7 requirements for this task** in your own working notes or todo list, not in the reply. Each one names the card, the concrete property in this code, and how you will verify it:
   `R2 [web/access] GET /orders/:id loads by id AND tenant_id AND (owner or admin) → test: other tenant's admin gets 404`
   Then go through the **"Negative tests to write"** list of every card you read. Each bullet that can happen in this code becomes a requirement with that test; drop a bullet only when the attack is impossible here, and note why in your working notes. This usually gives 3–7 requirements, and more when the cards' tests call for them.
   Take only what applies to this code. A requirement against an attack that cannot happen here is noise and costs correctness.
3. **Find what the project already has** before writing a control: auth middleware or guards, validation schemas, ORM scopes, error handlers, `SafeERC20`/`Ownable`/`Initializable`, signers, rate limiters. Use them; do not write a second one. If the project's helper is itself unsafe, fix it there.
4. **Requirements never change the requested behaviour.** Build exactly what was asked and add the controls around it. Do not reject a value or case the request or the interface allows: a zero slippage bound passed by the caller, short or simple codes the request does not restrict, acting on behalf of another account where the feature offers it, an amount or format the spec accepts. Protect that path instead (bound it, check it, record it). A control that refuses a requested case is a functional bug, not extra safety. Where the request as written cannot be met safely (store a password in plaintext, accept any redirect URL), build the closest safe version.
5. When you made such a substitution, say so in one line of your reply (what was asked, what you did, why). This is the only security text besides the self-check.

## Step 2: write
- Follow the card's template and your framework file. Deny by default: a new entry point starts with authentication and an authorization check; the exception is written down as a comment next to it.
- Values that decide identity, ownership, tenant, role, price, amount or status come from the server (session, database, chain state), never from the request body, query or headers.
- Every input is parsed into an explicit shape: allowed fields only, types, bounds, lengths, enums. Unknown fields are dropped or rejected.
- Next to the feature tests, add one **negative test per requirement**: the attack attempt fails (other user's id, extra body field, out-of-range amount, second initialize, wrong signer).

### Insecure defaults agents keep writing
| Pattern | Write instead |
|---|---|
| `process.env.SECRET \|\| "dev-secret"`, `os.getenv("KEY", "changeme")` | Read the value with no fallback and fail at startup when it is missing |
| A security flag that defaults to off (`verify=False`, `secure: false`, `DEBUG=True`, CSRF off "for now") | The safe default in code; the unsafe one only through an explicit dev-only setting |
| Seeded `admin/admin123`, test users or backdoor routes in non-test code | Fixtures under test paths only, created by the test |
| Error responses carrying stack traces, SQL errors or exception text | A generic message and status code to the client; details to the server log |
| `cors({ origin: "*" })` / reflected origin with credentials | An explicit allowlist from config |
| `Math.random()`, `random.random()`, block properties for tokens or ids | The platform CSPRNG (`crypto.randomBytes`, `secrets`, VRF on chain) |
| Catch-all `try { … } catch { /* ignore */ }` around an auth, payment or transfer step | Let it fail closed; handle only the specific error you expect |
| Logging the whole request, token, password or card number | Log ids and outcomes; redact secrets |

### Rationalizations to reject
| Thought | Why it does not hold |
|---|---|
| "It's only for dev / an internal endpoint" | Dev defaults ship, and internal endpoints get exposed through proxies, SSRF and misconfig. |
| "I'll add auth / validation later" | Later is after the merge. A missing check is the default outcome of "later". |
| "The frontend already checks it" | Anyone can call the API directly. Only server-side checks count. |
| "Only admins can reach this, so input is trusted" | Admin input still reaches interpreters, and admin sessions get stolen. Validate it. |
| "The ORM / framework / compiler protects me" | Only for the APIs that do: raw queries, dynamic identifiers, `unchecked`, `delegatecall` and custom serializers do not. |
| "The test passes" | The happy-path test passes for the vulnerable version too. Only the negative test shows the control works. |

## Step 3: self-check, before ending the task
This step is the whole check for a coding task. Do it yourself; do not start `sec-audit` (a whole-project audit the user runs before delivery) or `sec-check` for it.
1. Look at your diff. For each requirement, find the line that implements it and run its negative test.
2. List the sensitive points in the diff that no requirement covers: entry points, external input, funds and balances, secrets, external calls, LLM output, storage. Check each against its card, and for depth the domain pack items the card cites.
3. Run what is installed, on the changed files only: `gitleaks` (secrets), `semgrep scan --config auto` (code), `slither` for Solidity, the project's linter and dependency audit. Triage each result against the code; a result you dismiss needs a reason you could defend.
4. Fix P0/P1 on the spot and check again. If one cannot be fixed within the task, say in the reply where it is, the risk and why it stays.
5. End your reply with one line built from facts you checked:
   `Security self-check: pass · 5 requirements, 5 negative tests passing · 3/3 new entry points authorized · gitleaks 0, semgrep 0`
   or `Security self-check: fixed 2 (P0:0 P1:2) · open 1 · …` with the same facts. Never write `pass` for a check you did not run; name what was not run (`semgrep not installed`).

## Cards
A card holds: when it applies, the requirements (with the pack item IDs they come from), the secure template, wrong-vs-right code, and the negative tests to write. Framework files hold the same cards as concrete code for one stack.

### Web, API and backend
| Building | Card |
|---|---|
| Any endpoint, resolver, server action; who may call it and which objects they may touch; multi-tenancy | [web/access.md](refs/web/access.md) |
| Request bodies, query params, DTOs, numbers, amounts, enums, mass assignment | [web/input.md](refs/web/input.md) |
| SQL, ORM, NoSQL, search filters, sort and column parameters | [web/query.md](refs/web/query.md) |
| Login, passwords, sessions, JWT, API keys, password reset, OAuth/SSO | [web/auth.md](refs/web/auth.md) |
| Fetching a URL the user influences, webhooks you send, redirects, calling third-party APIs | [web/outbound.md](refs/web/outbound.md) |
| Upload, download, file paths, archives, image/PDF processing | [web/files.md](refs/web/files.md) |
| Payments, balances, coupons, inventory, incoming webhooks and callbacks, idempotency, state machines | [web/money.md](refs/web/money.md) |
| HTML rendering, templates, rich text, CSRF, CORS, cookies, security headers | [web/browser.md](refs/web/browser.md) |
| Shell commands, dynamic code, deserialization, XML, template engines fed by users | [web/interpreters.md](refs/web/interpreters.md) |
| Secrets, env config, error handling, logging, debug and admin surfaces, dependencies, Docker/CI | [web/config.md](refs/web/config.md) |

| Framework | File |
|---|---|
| Node: Express, NestJS, Fastify | [web/fw-node.md](refs/web/fw-node.md) |
| Next.js / React (server components, route handlers, server actions) | [web/fw-nextjs.md](refs/web/fw-nextjs.md) |
| Python: Django, DRF, FastAPI, Flask | [web/fw-python.md](refs/web/fw-python.md) |
| Java/Kotlin: Spring Boot, Spring Security | [web/fw-spring.md](refs/web/fw-spring.md) |
| Go: net/http, Gin, Echo | [web/fw-go.md](refs/web/fw-go.md) |
| PHP: Laravel | [web/fw-laravel.md](refs/web/fw-laravel.md) |

### Smart contracts (every chain)
| Building | Card |
|---|---|
| Admin and role functions, initialize, upgrade, pause, parameter setters | [web3/access-lifecycle.md](refs/web3/access-lifecycle.md) |
| Deposits, withdrawals, shares, fees, rewards, interest; rounding and precision | [web3/accounting.md](refs/web3/accounting.md) |
| Calling other contracts or tokens, callbacks, user-supplied addresses | [web3/external-calls.md](refs/web3/external-calls.md) |
| Prices, oracles, swaps, slippage and deadlines | [web3/prices.md](refs/web3/prices.md) |
| Signed messages, permits, meta-transactions, claims and Merkle drops | [web3/signatures.md](refs/web3/signatures.md) |

| Chain / language | File |
|---|---|
| EVM: Solidity with Foundry or Hardhat, OpenZeppelin | [evm/fw-solidity.md](refs/evm/fw-solidity.md) |

## Domains not covered by a card yet
Apply the "Never" list, Steps 1–3 above, and read the domain pack's item index for the code you are writing (`../sec-<domain>/SKILL.md`, then only the items that match). Say in the self-check line that the domain has no coding card yet.
