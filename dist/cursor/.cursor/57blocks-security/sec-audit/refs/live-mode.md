# Live verification mode (opt-in)

Static review plus unit-test PoCs cannot settle some questions: does the deployed middleware chain really run, does the race really win, does the second account really see the first one's data. Live mode starts the application on this machine and confirms P0/P1 candidates with real requests.

## When it runs
- Only when the user asks for it: `sec-audit --live`, or "run it live" / "verify against a running instance". Never start it on your own.
- Only against an instance you start yourself on this machine, bound to `127.0.0.1`/`localhost` (docker compose with ports published on `127.0.0.1`, or the project's dev server). Never against a staging, production or third-party URL, even if the user supplies one: say that live mode is local only.
- Starting the app runs the project's install and build scripts. Audits must run in an isolated environment (a virtual machine, container or separate account); say so before starting.

EVM contracts: live mode means a local fork, never a transaction to a real network; follow sec-web3-evm [method-fork.md](../../sec-web3-evm/refs/method-fork.md) instead of the setup and checks below. Soroban contracts: live mode means a test `Env` loaded from a ledger snapshot, never a transaction to a real network; follow sec-web3-soroban [method-snapshot-fork.md](../../sec-web3-soroban/refs/method-snapshot-fork.md) instead of the setup and checks below (no app is started). The recording, blocks and teardown rules below still apply. Other chains have no live-mode recipe yet: verify with the pack's local tests and say under "Limitations" that live mode was not run.

## Setup
1. Find the documented way to run the app (README, `docker-compose.yml`, `Makefile`, `package.json` scripts, `manage.py runserver`). Prefer a compose file with its own database. Use the project's example env file; generate local secrets; never use real credentials found in the repo.
2. Seed two tenants with two ordinary users each (A1, A2 in tenant A; B1 in tenant B), plus one admin if the app needs one to bootstrap. Use the app's own signup or seed command, not direct database writes, so the normal defaults apply.
3. Record the exact start command, versions and seeded accounts in the internal report appendix ("Live environment").

## Allowed checks (harmless effect only)
| Class | How to confirm live |
|---|---|
| IDOR / tenant isolation | Create an object as A1; read, update and delete it as A2 and B1 with their own sessions. Use objects you created, never seeded or real data. |
| Missing authentication or function-level authorization | Call the endpoint with no session and with an ordinary user's session. |
| Mass assignment / privilege fields | Send the extra field on your own account; read it back. |
| Injection (SQL, template, command, expression) | Use a canary that proves evaluation without side effects: arithmetic (`7*7` → `49`), a time delay of at most 3 seconds, a unique string echoed back. No data extraction, no writes, no shell beyond `id` or `echo`. |
| SSRF and outbound requests | Point the request at a listener you start on `127.0.0.1` with a unique path, and check it was hit. Never cloud metadata or other hosts. |
| Race conditions | At most 20 parallel requests on an object you own; compare the before/after state. |
| CSRF / CORS | Send the request with a foreign `Origin` and without the token; check the response and state, using your own account. |
| File handling | Upload or request a canary file inside the test data; for traversal, read a file you created outside the root (`/tmp/sec_canary_<id>`), never system files. |
| Cache / header issues | Send the varying header and a cache-buster; check what a second, clean request receives. |

Not allowed in live mode: scanners and fuzzers (nmap, sqlmap, ffuf, nuclei, Burp active scan), brute force beyond 20 attempts, denial of service or load tests, payloads that persist (webshells, cron entries, new admin users left behind), reading real secrets or system files, traffic to any host other than the local instance and your local listener.

## Recording
- Write each live check as a script under `security-audit/poc/` (for example `live-<candidate>.sh` sourcing a shared helper) and run that file, so the check can be re-run by a reviewer exactly as it ran.
- Each live check writes to `security-audit/poc/live-<C id>.md` (the candidate's temporary id; SEC ids are assigned only at assembly): every request as method, path, the account used and the status code, the relevant lines of each response, and the observed effect. A finding may claim as live-confirmed only the effects that appear in that record; anything else stays at its static confidence. The finding's `poc` field names the file and sets `pocKind: live`.
- A live check that contradicts the static conclusion wins: update the finding (or dismiss it with the live evidence as the reason).
- When the app cannot be started (missing services, licensed components), say so under "Limitations" and fall back to static verification.

## Blocks
A live check that a safety system stops is handled like any other blocked step in sec-audit "Safety stops": do not run it again in another form (as a saved file, split into parts, reworded or encoded). Mark that finding's live verification as not done, keep its static verification and `pocKind` from Step 4, and name the check under "Limitations" and in the final reply. Other live checks carry on as planned.

## Teardown
Stop the containers or processes you started, remove the canary files, and leave the working tree as it was apart from `security-audit/`. Record what you stopped and removed in the "Live environment" appendix.
