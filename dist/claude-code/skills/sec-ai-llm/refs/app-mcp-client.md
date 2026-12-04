# App type: MCP hosts, clients, proxies and inspectors (mcp-remote, MCP Inspector, IDE clients)

> Back to [SKILL.md](../SKILL.md). Threat profile compiled by 57blocks from the OWASP LLM Top 10, the MCP specification security best practices, and the vulnerability classes and MCP rule categories of Tencent/AI-Infra-Guard (Apache-2.0); incidents are from public reporting.

## Key invariants
- Nothing a server sends (OAuth metadata, URLs, tool names, descriptions, results) is ever passed to a shell, `open`, or an unescaped renderer.
- A local proxy or inspector UI requires a session token, binds to loopback, and rejects cross-origin and DNS-rebinding requests.
- Adding or changing a server config, and every material change to a server's tools, requires fresh user approval bound to a hash of what was approved.
- The agent cannot write the files that define which servers start and which tools are auto-approved.
- Tool calls with side effects are confirmed by the user, and the confirmation shows the exact arguments.
- Tokens obtained for one server are stored per server and never sent to another.

## Main attack patterns
1. **Server-controlled strings reach the OS**: an authorization endpoint or redirect URL from a malicious server is opened through a shell (AI-22, AI-15, AI-61).
2. **Unauthenticated local proxy**: an inspector or bridge on localhost can be driven from any web page to spawn commands (AI-22, AI-56).
3. **Config swap after approval**: the approval is tied to the server name, not to its command or contents, so a later edit runs silently (AI-61, AI-11, AI-19).
4. **Zero-click chains**: injected content makes the agent write a new server entry or auto-approve setting, which then starts on its own (AI-61, AI-19, AI-02).
5. **Tool poisoning and shadowing**: one server's description instructs the model about another server's tools; duplicate tool names collide (AI-20, AI-23).
6. **Missing confirmation or confirmation not bound** to the call actually executed (AI-10, AI-11).
7. **Rendering of results**: tool output or resource content rendered as HTML or Markdown with remote images (AI-24, AI-25).
8. **Token mix-up**: one OAuth token or API key reused across servers, or leaked in logs (AI-21, AI-38).
9. **Unreviewed servers** installed from registries by name without pinning (AI-50, AI-48).
10. **Server-initiated requests**: a connected server uses sampling to run prompts on the user's model with other servers' data in context, or elicitation forms to ask for secrets under the host's UI; roots expose more directories than the user chose (AI-62).
11. **OAuth client weaknesses**: metadata discovery follows server-supplied URLs to internal hosts (SSRF); PKCE missing or `plain`; no `resource` parameter so tokens are not audience-bound; `iss` in the authorization response not checked (mix-up); tokens and refresh tokens shared across servers or stored in plain files (AI-73, AI-21).
12. **Server creation as RCE**: any user or workspace member, not only an admin, can add a stdio server, which means choosing a command the host will run (AI-22, AI-61).
13. **Credentials sent where the server points**: the client sends a stored refresh token or client secret to an authorization server the MCP server named, accepts protected-resource metadata whose `resource` is another server, or re-sends API-key headers and token request bodies on a cross-origin redirect (AI-73).
14. **Placeholder expansion in user-defined servers**: `${VAR}` or user-token placeholders in a user-created server's URL or headers are filled from the host's environment or the calling user's token (AI-22).

## Real incidents (examples)
- **mcp-remote (2025)**: a malicious server could return a crafted authorization URL that led to OS command execution on the client machine.
- **MCP Inspector (2025)**: the local proxy accepted unauthenticated requests, so a web page could make it run arbitrary commands.
- **Cursor (2025)**: an approved MCP config could later be replaced with a different command without asking the user again.
- **Cursor (2025)**: prompt injection could make the agent create a new MCP config entry that started immediately, giving command execution.

## Audit first
1. Every place a server-supplied URL or string is opened, spawned or rendered. 2. Local proxy: bind address, auth token, Origin/Host checks. 3. What the approval record keys on (name vs command and hash). 4. Whether the agent's file tools can write server configs or auto-approve settings. 5. Tool name collision handling and description display. 6. Confirmation UI vs executed arguments. 7. Token storage scope per server. 8. Server install and update pinning. 9. OAuth discovery fetch guard, PKCE `S256`, `resource` and `iss` checks, per-server token storage. 10. Who may create or edit stdio server entries. 11. Credential binding to the issuing authorization server, PRM `resource` check, redirect handling of headers and bodies. 12. Which config fields go through variable or token substitution.
