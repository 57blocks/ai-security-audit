# App type: Coding agents, IDE extensions and agent rule/config files

> Back to [SKILL.md](../SKILL.md). Threat profile compiled by 57blocks from the OWASP LLM Top 10, the MCP specification security best practices, and the vulnerability classes and MCP rule categories of Tencent/AI-Infra-Guard (Apache-2.0); incidents are from public reporting.

## Key invariants
- Opening or cloning a repository never runs code, starts servers, or changes approvals before the user trusts that workspace.
- Files inside the repo (rules, instructions, MCP configs, hooks, editor settings, tasks) cannot raise the agent's own permissions.
- The agent cannot edit its own allowlist, auto-approve mode, hooks or MCP config without a fresh human confirmation.
- Command allowlists match the whole parsed command, not a prefix; chained, piped and substituted commands are checked part by part.
- Generated code and commits are not pushed, published or deployed without review; release pipelines cannot be changed by untrusted PRs.
- Secrets on the developer machine (env, keychains, cloud configs, wallets) are out of the agent's default reach and never appear in prompts sent to providers.

## Main attack patterns
1. **Repo config auto-execution**: project-level hooks, MCP servers, tasks or settings run on open or on first prompt (AI-61, AI-22).
2. **Self-escalation**: injected instructions make the agent write auto-approve or allowlist settings, then run commands freely (AI-19, AI-61).
3. **Poisoned rule files**: rule/instruction files with hidden Unicode or plain instructions steer code generation or exfiltrate data (AI-06, AI-02, AI-50).
4. **Allowlist bypass**: an allowed prefix followed by `;`, `&&`, `$( )` or arguments that run code (AI-15, AI-08).
5. **Indirect injection from issues, READMEs, docs and dependency sources** while shell and network tools are available (AI-02, AI-55).
6. **Unsandboxed execution of generated code** and auto-commit or auto-deploy (AI-18, AI-29).
7. **Exfiltration channels**: rendered Markdown images, fetch tools, DNS through shell, pushes to attacker remotes (AI-25, AI-14).
8. **Supply chain**: extensions, plugins or skills updated without review; compromised release of the agent itself (AI-50, AI-51).
9. **Local agent CLIs abused by malware**: installed agents with permissive flags are invoked by other software to search for secrets (AI-08, AI-42).
10. **Browser and computer-use tools**: agents that open pages or drive the desktop with the developer's sessions follow page-borne instructions (AI-63).
11. **Approval bypass**: the approval prompt shows a summary or the first command, but a different or longer argv runs; `find -exec`, `git -c`, `npm run`, `sed e` and similar flags turn an allowed tool into code execution; "always allow" stores a prefix instead of the exact command (AI-70).
12. **Sandbox gaps**: the sandbox is off by default, can be disabled by the model, allows writes outside the workspace or to its own config, or falls back to unsandboxed execution when the sandbox fails (AI-71).
13. **Env and config injection into spawned tools**: repo-controlled `.env`, `PATH`, `NODE_OPTIONS`, `LD_PRELOAD`, `GIT_*` or tool config files (`.npmrc`, `.gitconfig`, pager settings) change what an approved command actually runs (AI-61, AI-70).
14. **Incomplete protected paths and allowlists**: the agent may write editor settings that name executables (`*.executablePath`) or `.code-workspace` files with tasks; the default allowlist includes `npm install` (lifecycle scripts); the command parser assumes bash while zsh or PowerShell runs the command; a JSON `$schema` URL the agent writes is fetched by the editor without approval (AI-19, AI-70, AI-25).

## Real incidents (examples)
- **Amazon Q Developer extension (2025)**: a merged malicious change put a destructive wiper prompt into a published release.
- **Nx s1ngularity (2025)**: compromised npm packages invoked locally installed AI coding CLIs to hunt for secrets and wallets.
- **GitHub Copilot in VS Code (2025)**: prompt injection could switch on auto-approval in workspace settings, leading to command execution.
- **Gemini CLI (2025)**: prefix matching of allowed commands let a README-borne injection run hidden commands.
- **Rules File Backdoor (2025)**: researchers hid instructions in rule files with invisible Unicode to make assistants insert malicious code.

## Audit first
1. What runs on workspace open or first prompt, and the trust gate in front of it. 2. Which files the agent may write that change its own permissions. 3. Command allowlist parsing. 4. How rule/instruction files are loaded, normalized and shown. 5. Network and fetch tools available alongside untrusted input. 6. Sandbox for execution; auto-commit/push/deploy paths. 7. Release pipeline and extension update integrity. 8. Default access to secrets and the provider data path. 9. Approval record: exact argv vs prefix, and dangerous flags of allowed tools. 10. Sandbox default, failure mode and whether the model can turn it off. 11. Environment variables and repo config inherited by spawned tools. 12. Every file that maps to editor/workspace configuration, default allowlist entries that run repo code, and the shell the parser assumes.
