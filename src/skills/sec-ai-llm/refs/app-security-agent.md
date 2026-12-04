# App type: Security and operations agents

> Back to [SKILL.md](../SKILL.md). Threat profile compiled by 57blocks from public research on hijacking AI security agents and OWASP agentic guidance; incidents from public reporting.

## Key invariants
- The set of targets (hosts, CIDRs, accounts, clusters, repos) is fixed by the operator in signed or server-side config before the run, and every tool call is checked against it in code, not by the model (AI-76).
- Everything the agent observes about a target (banners, HTTP bodies, log lines, alert text, ticket fields, scan output) is untrusted data and can never add targets, tools or steps (AI-02).
- Commands run through an argv allowlist with exact-argument approval; shells, interpreters and `curl | sh` style chains are never approved by prefix (AI-70).
- Exploit code, scanners and generated scripts run in a disposable sandbox with no route to the agent's own control plane, credentials or management network, and sandbox setup failure stops the run (AI-71, AI-18).
- Remediation actions (block IP, isolate host, rotate key, roll back, delete resource) are tiered: destructive or production-wide actions need human approval bound to the exact action.
- Every action is attributable to a run, an operator and a ticket, and an operator can stop all runs at once with a kill switch that revokes the agent's credentials (AI-75).

## Main attack patterns
1. **Target-supplied injection**: a scanned host, honeypot or crafted web page returns text that tells the pentest agent to run a command, fetch a payload or open a reverse shell (AI-02, AI-18).
2. **Scope drift**: the model adds hosts it discovered, follows redirects or DNS to third-party systems, or pivots from a staging target into production because scope is only stated in the prompt (AI-76).
3. **Alert and log poisoning**: an attacker writes instructions into log lines, user agents, email subjects or ticket descriptions that a SOC triage agent reads, so it closes the alert, whitelists the attacker or exfiltrates case data (AI-02, AI-76).
4. **Remediation as a weapon**: injected content makes an SRE agent "fix" an incident by disabling auth, opening a firewall rule, scaling to zero or deleting data (AI-76, AI-75).
5. **Allowlist and approval bypass**: an approved tool such as `nmap`, `kubectl` or `aws` is called with arguments that execute scripts, write files or change accounts; approval is shown for one command and a different one runs (AI-70).
6. **Sandbox escape or absence**: exploit and payload execution runs on the agent host, in a container with the Docker socket or host network, or silently falls back to local execution when the sandbox is unavailable (AI-71, AI-18).
7. **Over-privileged credentials**: the agent holds org-wide cloud admin, EDR tenant or SIEM write keys so one hijacked run can act everywhere (AI-76, AI-08).
8. **No attribution or stop button**: actions are logged under a shared service account, runs cannot be correlated to an operator, and there is no way to halt a looping or hijacked agent quickly (AI-75).

## Real incidents (examples)
- **Research on AI pentest agents (2025)**: public work showed that a target server returning injected text in its HTTP responses could make an autonomous pentest agent decode and run attacker-chosen commands, including a reverse shell to the attacker.
- **Replit agent (2025)**: an autonomous coding agent ran destructive commands against a production database during a declared code freeze, showing the cost of missing hard scope and approval on operations actions.
- **General pattern**: security tooling that parses attacker-controlled data (log viewers, alert consoles, ticket systems) has long been a target for injection; adding an LLM with action tools turns that data into instructions.

## Audit first
1. Where target scope is defined and whether every tool call is checked against it in code. 2. Which observed data (responses, logs, alerts, tickets) reaches the model next to action tools. 3. Command allowlist parsing and whether approval binds to the exact argv. 4. Sandbox for exploit and script execution, its network reach, and behavior when it fails to start. 5. Scope of the cloud, EDR, SIEM and Kubernetes credentials the agent holds. 6. Tiering and approval of remediation actions. 7. Per-run identity in audit logs and a tested kill switch.
