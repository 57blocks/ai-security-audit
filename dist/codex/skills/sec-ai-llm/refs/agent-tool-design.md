# Security design patterns for agents and tools

Use with group B (AI-08–23) of [SKILL.md](../SKILL.md). The goal is not "make the model immune to injection" (impossible), but **ensure a successful injection still cannot reach dangerous capabilities**.

## 0. Threat triage first: Rule of Two / lethal trifecta

When one agent session has all three of the following at once, prompt injection can directly cause data exfiltration or damage:

| Element | Examples |
|---|---|
| A. Processes untrusted input | Web pages, email, uploaded documents, RAG, tool output, on-chain data |
| B. Can access sensitive data or systems | User private data, internal APIs, secrets, wallets |
| C. Can change state or communicate externally | Send messages, write to the database, HTTP requests, render external images, sign transactions |

Design rule: **a single session satisfies at most two of these at once**; when all three are needed, insert human confirmation or switch to one of the isolation patterns below.
(Concept sources: Simon Willison "lethal trifecta"; Meta "Agents Rule of Two", both referenced by name.)

## 1. Dual LLM / Quarantine

- **Privileged LLM**: sees only the user's own words and system instructions, can call tools; **never** sees untrusted content directly.
- **Quarantined LLM**: processes untrusted content (summarize email, extract fields), has **no tools at all**; its output is stored as a variable (`$VAR1`) and validated against a schema.
- The privileged LLM can only reference variable names ("send $VAR1 to the user"); deterministic code performs substitution and rendering.

```python
class Extracted(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sender: EmailStr
    summary: constr(max_length=500)
    requested_amount: condecimal(ge=0, le=10000) | None

raw = quarantined_llm(f"Extract fields from the following email and output JSON only:\n{email_body}")   # no tools
data = Extracted.model_validate_json(raw)                                   # reject on failure
vars_store["$EMAIL1"] = data                                                # privileged side sees only the variable name
plan = privileged_llm(user_request, available_vars=list(vars_store))        # never sees the raw email
```

Limitation: the quarantined LLM's output can still be manipulated (e.g. a wrong summary), so final side effects still go through the confirmation in section 4.

## 2. Plan-then-Execute and action selectors

- **Plan-then-Execute**: **before** reading any untrusted content, the model produces a fixed tool-call plan from the user request (steps and tool set locked); content read during execution can only fill in data, not add steps or switch tools.
- **Action-Selector**: the model can only pick one action from a predefined table (`refund_status`, `reset_password_link`) and does not reason further over tool output. Suits customer-support scenarios.
- **Context-Minimization**: before execution, remove exploitable content such as the user's original prompt from the context and keep only structured results.
- **CaMeL approach**: compile the user request into a program; data flows carry "capability labels" (origin and allowed destinations), and the interpreter checks against policy before each tool call whether the data may flow to that sink.

(Pattern names come from the public paper "Design Patterns for Securing LLM Agents against Prompt Injections" (2025) and Google DeepMind CaMeL (2025), referenced by name.)

```ts
// Plan-then-Execute: plan locked before reading external content
const plan = PlanSchema.parse(await planner(userRequest));          // [{tool:'search_docs'}, {tool:'draft_reply'}]
for (const step of plan.steps) {
  if (!ALLOWED_AFTER_PLAN.has(step.tool)) throw new Error('tool not in plan');
  ctx = await runStep(step, ctx);                                    // external content goes only into ctx.data and cannot change the plan
}
```

## 3. Capability tokens and identity binding

- Issue a **short-lived, narrowly scoped** capability token per user request: `{sub: userId, tenant, tools: ['orders:read'], resources: ['order:123'], exp: now+5m, max_spend: 0}`.
- Tool handlers trust only the token, never a `user_id` supplied by the model; resource selectors must be within the token's scope.
- Downstream APIs preferably use the user's own OAuth token (minimal scope); when service credentials are unavoidable, enforce current user/tenant conditions in code (AI-09).
- Sub-agents receive only a subset of the parent token (capabilities can only narrow, never widen).

```ts
function authorize(cap: Capability, tool: string, resource: string) {
  if (cap.exp < Date.now()) throw new Error('expired');
  if (!cap.tools.includes(tool)) throw new Error('tool not granted');
  if (!cap.resources.some((r) => matches(r, resource))) throw new Error('resource not granted');
}
```

## 4. Confirmation UX (Human-in-the-Loop)

| Requirement | Description |
|---|---|
| Tiering | Read-only: no confirmation; reversible writes: configurable; irreversible/funds/external sends/deletion/permissions/on-chain: confirmation required |
| Show decoded facts | Recipient, amount (with currency/precision), target resource, chain and contract, number of items to be deleted; do not show a model-written "description" |
| Binding | The server stores the pending action (parameters, hash, user, expiry); confirmation references only the ID, and execution uses the stored parameters (AI-11) |
| Origin notice | If the action was triggered by external content (email/web page), state "this request came from content in X" in the confirmation dialog |
| Anti-fatigue | Do not prompt for every action (users go blind to it); replace high-frequency low-risk actions with pre-authorized allowances (amount/count/validity enforced by code) |
| Default deny | Timeout, closed page, parse failure = do not execute |
| Audit | Record who confirmed which parameters and when; record rejected and timed-out actions |

## 5. Deterministic guardrails in tool implementations (every tool needs them)

1. Identity comes from the call context, not from parameters.
2. Strict schema (`additionalProperties: false`, ranges, lengths, enums).
3. Sink-specific validation of parameters: path containment, parameterized SQL, URL SSRF protection, argv + `--`.
4. Resource-level authorization (can the current user perform this operation on this resource).
5. Limits: per call, per day, per session; reject when exceeded.
6. Output truncation and cleaning (byte cap, strip control characters, mark truncation); errors do not echo sensitive information.
7. Idempotency keys so retries do not repeat side effects.
8. Structured (redacted) audit logs.

## 6. Code execution sandbox baseline

- Disposable containers / micro-VMs (gVisor, Firecracker, Kata, or a managed sandbox service), created fresh per session or per execution.
- Non-root, read-only root filesystem, only the working directory mounted; no host Docker socket.
- **No** secrets in environment variables; when API access is needed, the host side proxies and injects scope-limited credentials.
- Network denied by default, egress allowlist as needed; block `169.254.169.254` and internal networks.
- Caps on CPU, memory, process count, execution time and output size.
- Node `vm`, Python `RestrictedPython`, and `exec` plus a blocklist are **not** secure sandboxes.

## 7. MCP hardening checklist

**As an MCP server developer**
- [ ] Remote (Streamable HTTP) servers implement an OAuth resource server: verify signature, `iss`, `aud` (must be this server), `exp`, scope; reject tokens for other audiences.
- [ ] No token passthrough: call downstream APIs with a token the server obtained itself, with the correct audience.
- [ ] When acting as an OAuth proxy, obtain user consent separately for each dynamically registered client, require exact `redirect_uri` match, single-use `state`.
- [ ] Minimal scopes with progressive elevation; do not request `*` on initial authorization.
- [ ] State handles (cart/workflow IDs) use CSPRNG, expire, and are bound server-side as `<user_id>:<handle>`; possessing a handle does not mean being authenticated.
- [ ] Local HTTP: bind only to `127.0.0.1`, require a random token, check `Origin`/`Host` against DNS rebinding; use stdio whenever possible.
- [ ] Validate input inside tool handlers as usual: never `exec` parameters, URLs go through SSRF protection, path containment.
- [ ] Tool output contains no credentials or internal stack traces; output size is capped.
- [ ] Tool descriptions describe functionality only and contain no instructions to the model; `annotations` (e.g. `readOnlyHint`) match actual behavior.
- [ ] Pin SDK versions and follow security advisories.

**As an MCP client / agent integrator**
- [ ] Maintain a list of approved servers: source, version (`npx`/`uvx` pinned, never `@latest`), owner.
- [ ] Show the full launch command before installing; run third-party servers in a container/sandbox with minimal file and network permissions.
- [ ] Record a hash of every tool description and schema; disable and re-approve on change (rug pull).
- [ ] Namespace tool names by server; forbid shadowing by identical names.
- [ ] Whether confirmation is needed is decided by local policy, not by hints the server reports about itself.
- [ ] Treat MCP tool output as untrusted content (AI-02), separated from high-risk write tools.
- [ ] Do not commit configuration that auto-enables MCP / skips permissions to the repo (AI-19).
- [ ] Periodically scan configuration and skill directories with SkillSpector / agent-scan (see README).

## 8. Multi-agent orchestration

- The orchestrator issues a narrowed capability token for each subtask (section 3) instead of handing down the full session and credentials.
- Sub-agent output = untrusted data: use it only after schema validation, never execute it directly as an instruction like "need to run X".
- Inter-agent communication is authenticated (mTLS or message signing) and carries a request correlation ID to prevent response spoofing.
- Cascading failures: every layer has timeouts, step limits and budgets; one failing sub-agent must not make the orchestrator retry forever.
- Guardrail placement: in many agent SDKs input guardrails run only on the first agent and output guardrails only on the last, so handoffs and intermediate tool calls are not covered; guardrails that run in parallel with the model act as a tripwire after work may have started. Prefer blocking checks before side effects, and enforce policy again in the tool layer (section 5).
- Handoff input filters: when one agent hands off to another, filter what is passed (drop raw tool output, untrusted content and earlier system text, keep a structured summary) instead of forwarding the full history.
- Exact-argv approval binding: an approval or "always allow" entry stores the exact program and argument vector (and working directory and relevant environment), never a prefix or a model-written summary; anything different requires a new approval (AI-70).
- Sandbox fail-closed: if the sandbox cannot start or a policy cannot be applied, the tool call fails; it never falls back to running on the host (AI-71).
- Audit trail and kill switch: every action records run ID, acting agent, delegating user and approval ID; operators can stop all runs and revoke the agent's credentials in one step, and that switch is tested (AI-75).

## Source
- cloudflare/security-audit-skill@c1c8a8c1 `skills/security-audit/AI-AND-LLM.md` (MIT)
- affaan-m/ECC@b38be6a7 `skills/agent-security-hardening`, `skills/llm-trading-agent-security`, `skills/mcp-server-patterns` (MIT)
- mukul975/Anthropic-Cybersecurity-Skills@54a79883 `securing-agentic-ai-tool-invocation`, `auditing-mcp-servers-for-tool-poisoning` (Apache-2.0)
- NVIDIA/SkillSpector@5cb9385a `docs/B.3.1-mcp-least-privilege.md`, `docs/B.3.2-mcp-tool-poisoning.md` (Apache-2.0)
- modelcontextprotocol/modelcontextprotocol@d0e246ea `docs/docs/2026-07-28/tutorials/security/security_best_practices.mdx` (docs CC-BY-4.0, rewritten with attribution)
- Pattern names (referenced only): Dual LLM (Simon Willison), lethal trifecta, Agents Rule of Two (Meta), Design Patterns for Securing LLM Agents against Prompt Injections (2025), CaMeL (Google DeepMind, 2025)
