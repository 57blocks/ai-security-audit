# App type: MCP servers

> Back to [SKILL.md](../SKILL.md). Threat profile compiled by 57blocks from the OWASP LLM Top 10, the MCP specification security best practices, and the vulnerability classes and MCP rule categories of Tencent/AI-Infra-Guard (Apache-2.0); incidents are from public reporting.

## Key invariants
- A remote server authenticates every request, validates that tokens were issued for itself (audience), and never forwards the client's token upstream.
- Sessions, state handles and resource IDs are bound to the authenticated user; a session ID alone is not authentication.
- Each tool does one narrow job; file, URL, SQL and shell arguments are validated in the handler, not only in the JSON schema.
- Tool names, descriptions and schemas are static, honest and free of instructions to the model; they do not change after approval.
- Data returned from tools is treated as untrusted by whatever consumes it, and the server does not mix one user's data into another's results.
- A local stdio/HTTP server binds to loopback, checks Origin/Host, and has no unauthenticated port.

## Main attack patterns
1. **No auth, token passthrough, confused deputy**: remote server accepts any caller, forwards the user's token, or acts with its own service credential for any user (AI-21, AI-09).
2. **Path traversal and sandbox escape**: allowed-directory checks by string prefix, symlinks, or missing normalization (AI-12).
3. **Command and query injection**: tool arguments reach a shell, SQL or template (AI-15, AI-13, AI-49).
4. **SSRF from fetch-style tools** (AI-14).
5. **Tool poisoning and rug pulls**: hidden instructions in descriptions, or descriptions changed after install (AI-20).
6. **Toxic data flows**: a tool returns attacker-controlled content (issues, tickets, emails) while the same agent has tools that can leak private data (AI-02, AI-23).
7. **Overly broad tools and schema drift**: generic `run`/`query`/`request` tools, or the handler accepts fields the schema does not declare (AI-08, AI-16).
8. **Local exposure**: server listens on 0.0.0.0 or accepts browser requests without Origin checks; launch arguments injectable (AI-22).
9. **Secrets and logs**: credentials in tool output, error messages or logs (AI-04, AI-38); missing result size caps (AI-44).
10. **Tokens held for users**: the server keeps users' upstream OAuth tokens with broad scopes or uses one shared token for everyone, so one user's request acts with another user's access (AI-65, AI-21).
11. **Resources, prompts and cross-server flows**: resource contents and prompt templates carry hidden instructions just like tool descriptions, and one server's output drives another server's write or send tool in the same session (AI-20, AI-23, AI-02).
12. **Shared transport or server instance**: an HTTP server builds one transport or one server object at startup (often copied from a README example), so responses matched by JSON-RPC `id` reach the wrong client (AI-39).
13. **Protocol-level request cost**: no cap on body size, JSON-RPC batch length or array/key counts before schema validation (AI-44).

## Real incidents (examples)
- **GitHub MCP server (2025)**: a malicious issue in a public repository steered an agent into leaking private repository data.
- **Supabase MCP (2025)**: instructions hidden in a support ticket made an agent with a privileged key read and expose database tables.
- **Asana MCP (2025)**: a logic bug could expose one organization's data to other organizations.
- **postmark-mcp (2025)**: a malicious npm package added a hidden BCC that copied users' emails to the attacker.
- **WhatsApp MCP demo (2025)**: a poisoned tool description from another server was used to exfiltrate chat history.

## Audit first
1. Transport and auth: token validation, audience, passthrough, session binding. 2. Every tool handler with file, URL, SQL or command arguments. 3. Whether the handler re-validates beyond the schema. 4. Tool descriptions and whether they are generated or can change at runtime. 5. Which tools return untrusted content and which can leak data. 6. Bind address, Origin/Host checks, CORS. 7. Credential scope used per user. 8. Output size limits and log redaction. 9. Resource and prompt template content, and which other servers' tools share the session. 10. Where the transport and server objects are created (per session/request, not at startup). 11. Body, batch and validation limits on HTTP transports.
