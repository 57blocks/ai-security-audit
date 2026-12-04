---
paths:
  - "**/*.{ts,tsx,js,jsx,mjs,cjs}"
  - "**/*.py"
---
# 57blocks trigger table: LLM, agent and RAG code
When what you are building matches a signal, do the must-do.

| Signal | Must-do | Ref |
|---|---|---|
| Code runs model-generated code | Run it in an isolated sandbox (separate container or VM, no network, no secrets, CPU/memory/time limits), never exec/eval in the app process | AI-18 |
| An LLM extracts recipient, token or amount for a payment the app signs | Show the resolved values and require confirmation bound to them; per-transaction and daily limits enforced in code | AI-53, AI-10 |
| A prompt would contain a secret or an entitlement (discount code, key, internal URL) | Keep it out of the prompt; a server-side tool checks eligibility and issues the value | AI-04 |
| Server mints ephemeral credentials for realtime/voice sessions used by the browser | Require auth and rate limits; fix model, instructions and tools on the server | AI-68 |
| An agent can write files in a repository or workspace | Refuse or require approval for auto-executed config: CI workflows, `.mcp.json`, `.claude/`, `.cursor/`, `CLAUDE.md`/`AGENTS.md`, git hooks, `.vscode/tasks.json` | AI-19 |

Always: build what was asked; never reject a value or case the request or interface allows, protect that path instead. Only when you cannot do a line without help, read the one card section (`sec-code`) or pack item it cites, not the whole file.
