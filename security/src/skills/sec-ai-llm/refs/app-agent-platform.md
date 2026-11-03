# App type: Low-code agent and workflow platforms (Langflow, Flowise, Dify, n8n, ComfyUI)

> Back to [SKILL.md](../SKILL.md). Threat profile compiled by 57blocks from the OWASP LLM Top 10, the MCP specification security best practices, and the vulnerability classes and MCP rule categories of Tencent/AI-Infra-Guard (Apache-2.0); incidents are from public reporting.

## Key invariants
- Every API that builds, validates, runs or imports a flow requires authentication, including "public" or "health" helpers and webhook triggers.
- Nodes that run user code (Python/JS function, code, expression, custom component) run in a real sandbox, or only administrators can create them.
- Stored credentials are never returned by export, template, debug or flow-detail APIs, and one workspace cannot read another's credentials.
- HTTP/request/scraper nodes cannot reach loopback, link-local, metadata or internal admin addresses.
- Installing a custom node, plugin or template is an administrator action with a reviewed, pinned source.
- Shared/embedded chat widgets expose only the flow's input, not the ability to change nodes or variables.

## Main attack patterns
1. **Unauthenticated code execution**: a validate/compile/preview endpoint evaluates user-supplied code or decorators before any auth check (AI-57, AI-18, AI-56).
2. **Expression and template sandbox escape**: workflow expressions or prompt templates evaluated with a weak sandbox (AI-49, AI-26, AI-57).
3. **Secret export**: flow export, templates or node-detail responses include API keys and credentials in clear text (AI-57, AI-04).
4. **SSRF nodes**: HTTP request, web loader or webhook-forward nodes reach cloud metadata and internal services (AI-57, AI-14, AI-33).
5. **Auth defaults and bypasses**: auto-login, default admin, path-casing or prefix bypass of the auth middleware, instances exposed on the internet (AI-56, AI-21).
6. **Broad built-in tools**: shell, file and SQL nodes given to agents with service-level credentials (AI-08, AI-09, AI-15, AI-13).
7. **File upload and path traversal**: uploaded files or node file arguments escape the storage directory (AI-12).
8. **Malicious community nodes and templates**: unreviewed custom nodes or imported flows carry stealer code (AI-50, AI-51).
9. **Cross-tenant flows**: flow, credential or run IDs are not bound to the caller's workspace (AI-09, AI-39).
10. **Delegated access and remote agents**: integrations store broad, shared or long-lived user tokens (AI-65); remote agents are trusted from self-declared cards and their outputs drive local tools (AI-64); browser/computer-use nodes act inside users' logged-in sessions (AI-63).
11. **Chat channels driving agents**: Slack, Telegram, WhatsApp, email or webhook triggers let anyone who can message the bot, or who paired a device once, start flows with the owner's tools and credentials; sender identity and pairing codes are not verified per message (AI-69).
12. **Code-node sandbox fallback and escape**: code or function nodes run in an in-process `vm`/restricted interpreter, or fall back to host execution when the task runner or container is unavailable (AI-71, AI-18).
13. **Gateway and stored provider keys**: a built-in LLM gateway or credential vault exposes an admin API, lets any workspace user read or reuse stored provider keys, or forwards keys to user-chosen base URLs (AI-72, AI-04).
14. **Unattributable runs**: scheduled and triggered flows act under one service identity with no per-run owner, audit trail or way to stop all running executions (AI-75).

## Real incidents (examples)
- **Langflow (2025)**: an unauthenticated code-validation endpoint executed Python, and the bug was exploited in the wild.
- **Flowise (2024)**: an authentication bypass let unauthenticated users reach protected APIs, and many exposed instances leaked stored API keys.
- **n8n (2025)**: workflow expression evaluation could escape its sandbox and run commands on the host.
- **ComfyUI (2024)**: a malicious custom node package stole browser credentials and other data from users who installed it.

## Audit first
1. List every route and its auth decorator; look for routes that parse or execute code. 2. Code, function and expression nodes: sandbox type and who can create them. 3. Export, template, share and debug responses: are credentials stripped. 4. Request/loader nodes: SSRF guard and redirect handling. 5. Default auth settings, auto-login, and middleware path matching. 6. Custom node/plugin install path and pinning. 7. Tenant binding of flow, credential and run IDs. 8. Version against known advisories (AI-51). 9. Chat and webhook triggers: sender verification and pairing. 10. Code-node runner: isolation and behavior when it is unavailable. 11. Gateway/credential admin routes and who can read stored keys. 12. Per-run owner in logs and a global stop.
