# sec-ai-llm

Security knowledge pack for LLM applications, agents, RAG and MCP. The AI loads it when writing or reviewing code that calls large language models: when writing code, it avoids high-frequency P0/P1 issues such as prompt injection leading to privilege escalation, output injection, cross-tenant RAG, and runaway keys and costs; during an audit it checks against a unified checklist from four perspectives.

**Coverage**
- Prompt injection and trust boundaries: role forgery, indirect injection (web pages/documents/email/RAG/tool results/images), authorization based on model output, secrets in the system prompt, instruction/data separation, hidden text, memory poisoning (AI-01–07)
- Tool calling and agent permissions: narrow tools, user-scoped credentials (confused deputy), human confirmation and parameter binding, path/SQL/SSRF/command argument validation, schemas, loops and budgets, code execution sandboxes, self-modifying configuration, MCP tool poisoning and rug pulls, remote MCP authentication and token passthrough, local MCP, multi-agent trust (AI-08–23)
- Output handling: HTML/XSS, Markdown image exfiltration, eval/SQL/shell, paths and redirects, structured output validation, automatic execution of generated code, overreliance (AI-24–30)
- RAG and data: vector retrieval tenant/ACL, knowledge base poisoning, ingestion of untrusted files, embedding sensitivity, vector store exposure, citation forgery (AI-31–36)
- Data leakage and privacy: PII sent to third-party models, logs and observability platforms, cross-session leakage, share links, excessive context (AI-37–41)
- Keys and cost: client-side keys, denial of wallet, length limits, model/baseURL configuration, streaming abuse (AI-42–46)
- Supply chain and models: pickle/`trust_remote_code`, pinned sources, prompt template injection, third-party skills/plugins/MCP, dangerous framework components (AI-47–51)
- AI in Web3: agents holding keys, LLM deciding amounts/addresses, LLM as a price/decision source, on-chain data as an injection carrier (AI-52–55)
- AI infrastructure and developer tooling: exposed model servers/orchestrators, low-code workflow platforms (code nodes, export redaction, HTTP nodes), transport deserialization, registry/artifact/dataset pull clients, model extraction, coding-agent and repo config auto-execution (AI-56–61); building and containerizing imported model/artifact bundles (AI-77)
- Agent ecosystems, delegated access and model lifecycle: MCP sampling/elicitation/roots, computer-use and browser agents, agent-to-agent protocols, delegated user tokens, training/fine-tuning/eval pipeline poisoning, provider-side object IDs, realtime/voice ephemeral credentials (AI-62–68)
- Agent runtime, gateways and operations: messaging-channel and pairing ingress, command allowlist/approval bypass, sandbox weaknesses, LLM gateway admin plane, MCP/OAuth client discovery, framework serialization injection, audit trail and kill switch, security/operations agent scope (AI-69–76)
- Layout: `SKILL.md` holds the rules that always apply, an index of every item, and the audit perspectives; the item text lives in `refs/items-*.md`, so an audit perspective or a code change reads only the part it needs
- Audit appendices: agent capability matrix and model-output sink table; links to application-type pages `refs/app-*.md`
- `refs/agent-tool-design.md`: Rule of Two, Dual LLM, Plan-then-Execute, capability tokens, confirmation UX, code sandboxes, MCP hardening checklist, multi-agent orchestration
- `refs/test-prompts.md`: 13 harmless indirect injection payloads, 8 disguise families and a multi-turn escalation case, and how to run them with pytest / Vitest / promptfoo / garak / PyRIT

**Not covered**
- General Web vulnerabilities (generic XSS, SQL, SSRF, IDOR patterns) → `sec-web` (this pack only references WEB-xx)
- Wallets, signature display, hot wallets and signing services → `sec-wallet-dapp` (this pack only references WAL-xx)
- Compliance assessment of content safety/harmful content/bias/jailbreak output (mentioned only as product risk, not rated as vulnerabilities)
- Data labeling platforms and distributed training cluster security, adversarial examples and model robustness research
- Mapping to AI regulatory compliance clauses (EU AI Act, personal information protection laws, etc.)

## Upstream sources

| Source | commit | License | Parts used |
|---|---|---|---|
| [cloudflare/security-audit-skill](https://github.com/cloudflare/security-audit-skill) | `c1c8a8c1` | MIT | `skills/security-audit/AI-AND-LLM.md`: attack categories (indirect injection, cross-session, memory poisoning, role confusion, tool argument injection, confused deputy, confirmation binding, schema mismatch, unbounded loops, sub-agent/MCP trust, metadata as policy, output rendering, sensitive context), core judgment discipline and verification rules → noise reduction and Audit perspectives |
| [affaan-m/ECC](https://github.com/affaan-m/ECC) | `b38be6a7` | MIT | `skills/llm-trading-agent-security` (limits, simulation, circuit breakers, wallet isolation), `skills/agent-security-hardening` (trust boundary mapping, path containment, output truncation, redaction order), `skills/cost-aware-llm-pipeline`, `skills/mcp-server-patterns`, `skills/security-scan` (AgentShield) |
| [mukul975/Anthropic-Cybersecurity-Skills](https://github.com/mukul975/Anthropic-Cybersecurity-Skills) | `54a79883` | Apache-2.0 | Under `skills/`: detecting-indirect-prompt-injection, testing-prompt-injection-in-rag-pipelines, testing-for-system-prompt-leakage, assessing-vector-and-embedding-weaknesses, auditing-mcp-servers-for-tool-poisoning, securing-agentic-ai-tool-invocation, detecting-data-and-model-poisoning, continuous-llm-red-teaming-with-promptfoo, red-teaming-llms-with-garak, exploiting-template-injection-vulnerabilities, detecting-model-extraction-attacks (AI-60), implementing-llm-guardrails-for-security (AI-05 guardrail review points) |
| [Tencent/AI-Infra-Guard](https://github.com/Tencent/AI-Infra-Guard) | `7e6df02a` | Apache-2.0 (attribution required) | `data/vuln_en/` component vulnerability classes (model serving, ML platforms, low-code agent platforms) → AI-51, AI-56~59; `data/mcp/` rule categories → AI-20~22; `Research/pikit` (MIT) and `data/eval/agentic-tool-misuse.json` linked from refs/test-prompts.md (not copied) |
| [NVIDIA/SkillSpector](https://github.com/NVIDIA/SkillSpector) | `5cb9385a` | Apache-2.0 | README vulnerability pattern table (E/PE/SC/EA/OH/MP/TM/RA/TR/AST/TT/LP/TP categories), `docs/B.3.1-mcp-least-privilege.md`, `docs/B.3.2-mcp-tool-poisoning.md`, CLI/exit codes (tools section) |
| [modelcontextprotocol/modelcontextprotocol](https://github.com/modelcontextprotocol/modelcontextprotocol) | `d0e246ea` | Docs CC-BY-4.0 (spec/code Apache-2.0, partly MIT during transition) | `docs/docs/2026-07-28/tutorials/security/security_best_practices.mdx`: Confused Deputy, Token Passthrough, SSRF, State Handle Hijacking, Local MCP Server Compromise, stdio proxies, Scope Minimization. Rewritten; attribution: Model Context Protocol contributors, CC-BY-4.0 |
| [anthropics/claude-code-security-review](https://github.com/anthropics/claude-code-security-review) | `0c6a49f1` | MIT | False-positive filtering approach (noise reduction section) |
| [semgrep/semgrep-rules](https://github.com/semgrep/semgrep-rules) | HEAD (viewed 2026-11-02) | Semgrep Rules License (rule IDs referenced only, rule content not rewritten) | Rule IDs under `ai/ai-best-practices/` |
| [promptfoo/promptfoo](https://github.com/promptfoo/promptfoo) | `bfb96e2e` | MIT | Red team plugin and strategy names (names referenced only) |
| [NVIDIA/garak](https://github.com/NVIDIA/garak) | `4b7761c2` | Apache-2.0 | Probe names and CLI parameters (referenced only) |
| OWASP Top 10 for LLM Applications 2025 | — | CC-BY-SA-4.0 (referenced by number/name only) | LLM01–LLM10 |
| OWASP Top 10 for Agentic Applications | — | CC-BY-SA-4.0 (referenced by number/name only) | ASI01–ASI10 |
| MITRE ATLAS | — | MITRE terms of use (IDs referenced only) | AML.T0010, T0024, T0034, T0051(.001), T0056, T0070, etc. |
| GitHub security advisories of BentoML, Docling, Flowise, LibreChat, MCP TypeScript SDK and Roo Code (2025–2026) | — | Advisory texts cited by link only (not copied) | Root-cause classes rewritten in own words → AI-77 and the "Also check" bullets on AI-19, 22, 25, 33, 39, 44, 50, 57, 70, 71, 73 |

Rewriting principle: every item was rewritten by the pack author in their own words; no large blocks of upstream text were pasted; attribution for Apache-2.0 and CC-BY-4.0 sources is retained here as required. No OWASP text was rewritten into this pack. aliasrobotics/cai was reviewed for general ideas only (disguised injection in tool output, layered guardrails); none of its code, prompts or payloads are used, since its license allows non-commercial research use only.

## Required audit tools

| Tool | Purpose | macOS | Linux |
|---|---|---|---|
| semgrep | AI SDK usage rules (`p/ai-best-practices`: hardcoded keys, missing `max_tokens`, user input in the system prompt, MCP command injection/SSRF/tool poisoning, unbounded agent loops, `llm-output-to-exec`, skill exfiltration, etc.) + general injection rules | `brew install semgrep` | `pipx install semgrep` |
| gitleaks | Model provider keys (built-in rules such as `openai-api-key`, `anthropic-api-key`, `huggingface-access-token`, `cohere-api-token`), including prompt templates and build artifacts | `brew install gitleaks` | See `all` in `sec-core/tools.yaml` |
| osv-scanner | Known vulnerabilities in dependencies such as langchain / llama-index / transformers / MCP SDK | `brew install osv-scanner` | `go install github.com/google/osv-scanner/v2/cmd/osv-scanner@latest` |

Common commands (project root):

```bash
# p/ai-best-practices confirmed to exist in the semgrep registry (on 2026-11-02 the API returned 27 rules, covering python/generic/bash)
semgrep scan --config p/ai-best-practices --config p/default --config p/secrets \
  --config p/python --config p/javascript --config p/typescript
gitleaks git -v .            # includes history
gitleaks dir -v .            # build artifacts, .next/, dist/, unpacked mobile bundles
osv-scanner scan source -r .
```

### Recommended tools (`level: recommended`; continue in degraded mode if missing)

| Tool | License / activity (2026-11-02) | When to use | What it needs | Compensation when missing |
|---|---|---|---|---|
| [NVIDIA SkillSpector](https://github.com/NVIDIA/SkillSpector) | Apache-2.0, commits that day | Repo contains `SKILL.md`, `.claude/`, `.agents/skills/`, `.cursor/`, `.mcp.json` | Python 3.12+, `uv`; `--no-llm` is purely static (but SC4 sends dependency names to OSV.dev); LLM mode sends file contents to the configured provider, so default to `--no-llm` when auditing client code | Manually read skills and MCP config per AI-19/20/50, and use semgrep `skill-md-*`, `mcp-*` rules |
| [modelscan](https://github.com/protectai/modelscan) / [picklescan](https://github.com/mmaitre314/picklescan) | Apache-2.0 / MIT, commits in the last two months | Repo or artifacts contain `.pt/.pth/.bin/.pkl/.joblib/.h5/.keras/.npy` | `pip install modelscan`; fully local | Manually check loading per AI-47 (`weights_only`, `safetensors`, provenance) |
| [promptfoo](https://github.com/promptfoo/promptfoo) red team | MIT, commits that day | End-to-end injection/privilege tests against a runnable test environment before delivery | Running app + test account + model key for generation/grading | Run payloads manually/as unit tests per `refs/test-prompts.md`; mark the report "dynamic testing not covered" |
| [garak](https://github.com/NVIDIA/garak) | Apache-2.0, commits within a week | Self-hosted models or when model-level robustness evidence is needed | Model endpoint or provider key | Same as above; garak does not replace application-layer testing |
| [snyk agent-scan](https://github.com/snyk/agent-scan) (formerly invariantlabs-ai/mcp-scan) | Apache-2.0, commits within three days | MCP configuration, only with user consent | Requires `SNYK_TOKEN`, sends tool descriptions to the Snyk analysis API, and **starts** stdio MCP servers | Do not run by default; use SkillSpector + manual reading of tool descriptions |
| [AgentShield](https://github.com/affaan-m/agentshield) (`npx ecc-agentshield scan`) | MIT | Scanning `.claude/` configuration | Node; npx pulls a third-party package | SkillSpector + semgrep `claude-settings-*` rules |

```bash
# SkillSpector (static, no LLM calls)
uv tool install git+https://github.com/NVIDIA/skillspector.git
skillspector scan ./.claude/skills --recursive --no-llm --format json --output security-audit/raw/skillspector.json
# Exit codes: 0 = risk score <=50; 1 = >50 or an enabled gate triggered; 2 = error

# Model files
modelscan -p ./models -r json -o security-audit/raw/modelscan.json
picklescan --path ./models
```

Tool results are only leads: confirm reachability and exploit path for each hit manually, then rate it per [severity.md](../sec-core/severity.md). semgrep best-practice rules such as `*-missing-moderation`, `*-missing-system-prompt`, `*-no-error-handling` default to P3.

## Known limitations
- Prompt injection has no complete technical solution; the checklist focuses on "blast radius after a successful injection" (permissions, confirmation, isolation), not detection rate; detectors and blocklists are only auxiliary.
- Many conclusions depend on out-of-repo information: provider data retention/training settings, observability platform permissions, gateway rate limits, vector store deployment, MCP gateway configuration; when reading code only, mark these "needs-verification".
- Model behavior changes across versions and dynamic test results are not 100% reproducible; `refs/test-prompts.md` requires repeating runs and taking the worst result.
- SDK APIs change quickly (Vercel AI SDK v4→v5 `maxTokens`→`maxOutputTokens`, `maxSteps`→`stopWhen`; LangChain/LangGraph parameter names; MCP spec versions 2025-06-18 → 2025-11-25 → 2026-07-28); adjust code examples to the project's actual versions.
- semgrep `p/ai-best-practices` mainly matches single-file patterns and has limited coverage of cross-file "untrusted content → model → tool" data flows; AI-02/09/11/31 rely mainly on manual/AI reasoning.
- OWASP Agentic ASI numbers were checked against a third-party mapping document (microsoft/agent-governance-toolkit), not the OWASP original.
- In `sources.yaml`, `maps_to` for cloudflare/security-audit-skill and affaan-m/ECC does not yet include `sec-ai-llm`, and modelcontextprotocol/modelcontextprotocol is not registered (maintainers need to add these).
