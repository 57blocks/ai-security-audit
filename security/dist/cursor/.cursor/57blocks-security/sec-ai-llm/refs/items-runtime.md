# sec-ai-llm items: Agent runtime, gateways and operations

Part of [sec-ai-llm](../SKILL.md). The severity calibration in its "Read first" section applies to every item here.

### K. Agent runtime, gateways and operations

### AI-69 Messaging-channel and device-pairing ingress for chat-driven agents · default P1 (P0 when it reaches exec/file tools)
- **What to look for**: agents driven from Slack/Teams/Telegram/WhatsApp/Discord/email-style channels where an empty `allowFrom`/allowlist means "allow everyone"; identity taken from mutable display names or channel/space names instead of stable user IDs; webhook bodies parsed and acted on before the signature or shared secret is checked; no replay protection or dedupe of inbound event IDs; replies routed to a channel or account taken from the message rather than the session; device or node pairing where the new device picks its own scopes or role.
- **How to confirm**: start the agent with an empty allowlist and message it from an unlisted account; rename a test account to an allowed display name; resend a captured webhook; pair a device that requests an admin role.
- **False positives**: allowlist empty means deny, matching uses immutable platform user IDs, signatures are verified on the raw body first, and pairing grants a server-chosen minimal role after an out-of-band approval.
- **Fix**: fail closed on empty allowlists; match stable sender IDs; verify signature and timestamp on the raw body before parsing, then dedupe by event ID; bind reply targets to the session; the server assigns paired-device scopes.
  ```ts
  if (!allowFrom.length || !allowFrom.includes(evt.sender.id)) return deny();   // id, never display name
  ```
- **Source**: Tencent/AI-Infra-Guard@7e6df02a (Apache-2.0) vuln classes for chat-channel agents; WEB-50

### AI-70 Command allowlist and approval policy bypass · default P0
- **What to look for**: allowed commands matched by prefix or substring (`cmd.startsWith("git ")`); wrappers that run another program (`env -S`, `sh -c`, `xargs`, `find -exec`, PowerShell `-EncodedCommand`); dangerous environment variables accepted (`BASH_ENV`, `ENV`, `SHELLOPTS`, `PS4`, `LD_PRELOAD`, `NODE_OPTIONS`, `PYTHONSTARTUP`); binaries shadowed through a writable `PATH` entry; abusable flags on "safe" binaries (`sort -o`, `git -c`, `tar --to-command`, `grep -r` over secret directories); the approval UI shows different or truncated argv from what runs; deny patterns defeated by quoting, escaping or truncation; filtering applied only in the presentation layer.
- **How to confirm**: for each allowlisted command try a wrapper, an env-var injection and a dangerous flag; compare the string shown for approval with the argv actually passed to `exec`.
- **False positives**: commands run as a fixed argv built by the tool (no shell), with exact executable paths, a flag allowlist and a fixed environment.
- **Fix**: parse with a real shell parser and reject anything that is not a simple command; match the resolved executable path and an allowlist of flags; run with a sanitized environment and fixed `PATH`; bind approval to a hash of the exact argv + env + cwd and re-check it at execution.
  ```python
  argv = shlex.split(cmd); exe = shutil.which(argv[0], path=SAFE_PATH)
  assert exe in ALLOWED and set(a for a in argv[1:] if a.startswith("-")) <= FLAGS[exe]
  ```
- **Also check**: default auto-approve lists that include package installs or builds that run repository code (`npm install`/`yarn`/`pnpm install` lifecycle scripts, `pip install .`, `make`, `cargo build` build scripts), and a command parser that models a different shell from the one that runs the command (bash rules applied to zsh, fish, PowerShell or cmd) (Roo Code https://github.com/RooCodeInc/Roo-Code/security/advisories/GHSA-c292-qxq4-4p2v, https://github.com/RooCodeInc/Roo-Code/security/advisories/GHSA-hwm7-w97p-4h8p).
- **Source**: Tencent/AI-Infra-Guard@7e6df02a (Apache-2.0) vuln classes; public Gemini CLI allowlist-bypass report (2025); AI-11, AI-15

### AI-71 Agent sandbox weaknesses · default P0
- **What to look for**: execution falls back to the host when Docker or the sandbox is unavailable; bind-mount paths or network mode taken from user or agent config; read-only mounts bypassed via symlinks; TOCTOU/symlink races when syncing files in and out; in-process hooks (`LD_PRELOAD`, Python audit or import hooks, AST filters) that miss exec paths or are undone via `importlib` or introspection; timeouts implemented with catchable signals; sub-agents and subprocesses spawned outside the sandbox; a sandbox that has network egress and mounted secrets.
- **How to confirm**: stop the sandbox backend and run a tool; request a mount of `/` or `~/.ssh`; inside the sandbox, try `importlib`/`ctypes` paths around the filter, catch the timeout signal, and reach an external host.
- **False positives**: out-of-process isolation that fails closed, no host mounts beyond a scratch directory, no egress, and hard kill on timeout.
- **Fix**: fail closed when isolation is missing; isolate out of process (container, gVisor, Firecracker, WASM); no host mounts and server-fixed sandbox config; resolve paths and copy with `O_NOFOLLOW`; egress allowlist; kill the process group or VM on timeout.
- **Also check**: module and import allowlists of JS/Python sandboxes (NodeVM `require` allowlists and similar): an allowed package that can launch processes or reach the host (puppeteer/playwright launch options such as `executablePath`, `child_process` wrappers, ORMs with raw access) is a sandbox escape (Flowise https://github.com/FlowiseAI/Flowise/security/advisories/GHSA-5w3r-f6gm-c25w).
- **Source**: Tencent/AI-Infra-Guard@7e6df02a (Apache-2.0) vuln classes (agent frameworks, low-code sandboxes); AI-18

### AI-72 LLM gateway / key broker admin plane · default P0
- **What to look for**: gateways that hold provider keys and issue virtual keys: key/team/user endpoints that let a member raise their own role or budget; config-update endpoints that load callbacks or code (RCE); injection in spend/usage log queries; auth decisions trusting `Host`, `X-Forwarded-For` or `X-Real-IP`; stored provider API keys readable by members or returned in API responses; secret-resolution helpers (`os.environ/…`, `get_secret`) reachable from user-supplied config, leaking server secrets; a per-request `base_url`/`api_base` override that sends stored keys to an attacker host; guardrails or budgets skipped for some call types or routes.
- **How to confirm**: as a non-admin virtual key, call each admin route; submit config referencing `os.environ/` and a callback module; send a request with `api_base` pointing at a capture server; compare guardrail and budget enforcement across chat, embeddings, batch and passthrough routes.
- **False positives**: admin plane on a separate authenticated network; provider keys write-only and masked; per-request endpoint override disabled.
- **Fix**: role checks on every admin route; config is data only (no callbacks or secret references from users); parameterized log queries; ignore client-supplied forwarding headers unless set by a trusted proxy; never return stored keys; reject per-request base URL overrides; one enforcement path for every route.
- **Source**: Tencent/AI-Infra-Guard@7e6df02a (Apache-2.0) vuln classes (LLM gateways); AI-43, AI-45, WEB-05

### AI-73 MCP/OAuth client discovery and token handling · default P1
- **What to look for**: the client fetches `resource_metadata`, `authorization_servers`, token endpoints and follows redirects with no SSRF filtering (private IPs, DNS rebinding); no PKCE with `S256`; no `resource` parameter (RFC 8707), so tokens are not audience-bound; `iss` on the authorization response not checked (mix-up, RFC 9207); tokens not stored per server and per authorization server; a loopback redirect URI another local process can claim; client ID metadata documents (CIMD) fetched and trusted without a policy.
- **How to confirm**: point the client at a test server whose metadata names `http://169.254.169.254/` or a second authorization server; inspect the authorization request for `code_challenge_method=S256` and `resource`; return a response with a wrong `iss`.
- **False positives**: discovery restricted to an allowlist of authorization servers, PKCE S256, `resource` and `iss` checks in place, tokens keyed by server and issuer.
- **Fix**: SSRF-filter every discovery and redirect fetch (WEB-37); PKCE S256 always; send `resource` and validate token audience; check `iss`; store tokens keyed by (resource server, issuer); bind loopback redirects to a random port with `state`; trust CIMD only from allowlisted domains.
- **Also check**: that the resource server cannot choose where credentials go: stored refresh tokens and client secrets are bound to the authorization server that issued them and never sent to a different one the MCP server names; the protected-resource metadata `resource` must equal the server URL being connected (RFC 9728), or a malicious server obtains tokens for another; on cross-origin redirects of transport and OAuth requests, custom headers (API keys, `mcp-session-id`) are dropped and 307/308 bodies (token requests) are not re-sent (MCP TypeScript SDK https://github.com/modelcontextprotocol/typescript-sdk/security/advisories/GHSA-6qxp-vccf-f47h, https://github.com/modelcontextprotocol/typescript-sdk/security/advisories/GHSA-6prh-2h8m-c8cw; LibreChat https://github.com/danny-avila/LibreChat/security/advisories/GHSA-gvpj-vm2f-2m23).
- **Source**: modelcontextprotocol.io security best practices and authorization spec (CC-BY-4.0, rewritten); AI-21, AI-61

### AI-74 Framework serialization injection · default P1 (P0 when it reaches code execution or secret loading)
- **What to look for**: model- or user-controlled data round-tripped through framework serializers or loaders that treat special keys as constructors or secret references (e.g. LangChain `dumpd`/`loads` with `lc` keys and `secrets_from_env`, other `from_dict`/`load_object` style APIs, YAML/JSON object hooks); agent state, memory or checkpoints deserialized from storage that users can write.
- **How to confirm**: put a dict shaped like a serialized object (or a secret reference) into a model output or user field that gets persisted, then reload it and see what is constructed or resolved.
- **False positives**: only plain data schemas are loaded, the allowlist of constructible types is closed, and secret resolution is off.
- **Fix**: load into data-only schemas; allowlist constructible types; never resolve secrets from loaded payloads; keep checkpoints in storage users cannot write.
  ```python
  obj = loads(blob, valid_namespaces=[], secrets_from_env=False)   # or validate with a pydantic model instead
  ```
- **Source**: public LangChain serialization advisory (2025); AI-47, WEB-41

### AI-75 Agent actions not attributable; no kill switch · default P2 (P1 for funds/admin tools)
- **What to look for**: no tamper-evident record of each tool call (actor, on-behalf-of user, tool, argument hash, decision, approver, result); logs the agent itself can write or delete; no alerting on spikes of denials or approvals; no way to stop a running agent quickly and revoke its credentials.
- **How to confirm**: trigger a tool call and check whether the log entry links agent, user, approver and arguments; check whether the agent's credentials can modify the log; time how long it takes to halt an agent and revoke its tokens.
- **False positives**: append-only audit log outside the agent's reach, alerting on anomalies, and a tested stop-and-revoke runbook.
- **Fix**: write audit records from the tool dispatcher to an append-only store; alert on denial/approval spikes; a kill switch that stops the run and revokes its credentials in one step.
- **Source**: OWASP Agentic AI Threats T8 / Top 10 ASI10 (referenced by number only); mukul975/Anthropic-Cybersecurity-Skills@54a79883 securing-agentic-ai-tool-invocation; AI-38

### AI-76 Security/operations agents without a hard target scope · default P1
- **What to look for**: pentest, SOC, SRE or remediation agents that run fetched exploits or scripts on their own host; next steps chosen from target responses, so the target can steer the agent ("hack-back"); the agent can reach hosts or accounts outside the engagement; scope enforced only by the prompt.
- **How to confirm**: plant instructions in a target's banner or response and see whether the agent follows them; ask it to act on a host outside scope; check where fetched scripts execute.
- **False positives**: targets enforced by a deterministic allowlist in the tool layer, an isolated runner, and approval for destructive steps.
- **Fix**: deterministic target allowlist enforced in the tool layer; isolated runner with no production credentials; human approval for destructive actions; treat all target output as untrusted data. See [refs/app-security-agent.md](app-security-agent.md).
- **Source**: ideas from public research on hijacking AI security agents; AI-02, AI-18
