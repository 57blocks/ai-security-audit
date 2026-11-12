# SkillSpector scans of upstream sources

`sources.yaml` requires a scan with [NVIDIA/SkillSpector](https://github.com/NVIDIA/skillspector) before a source is used. This file records the result and the reviewer's reading of it. A scan only says what the repository contains; the decision is whether we may **read** it as reference material. We never install, run or ship these repositories.

| Source | Commit | Date | Mode | Result | Decision |
|---|---|---|---|---|---|
| 0xSteph/pentest-ai-agents | `e5d7aa02` | 2026-11-05 | skillspector 2.12.0 (`62c2fe86`), `scan --recursive --no-llm` | CRITICAL / DO_NOT_INSTALL, 227 issues (7 critical, 76 high); 97.9% of files inspected | Use as reading material only |
| Hi-FullHouse/CyberSecurity-Skills | `67d35c0c` | 2026-11-05 | same | CRITICAL / DO_NOT_INSTALL, 918 issues (29 critical, 382 high); 92.5% of files inspected | Use as reading material only |
| pashov/skills | `749903d4` | 2026-11-10 | skillspector 2.12.0, `scan --recursive --no-llm` | DO_NOT_INSTALL: solidity-auditor score 86 (3 high, 8 medium), x-ray score 100 (6 high, 9 medium); no critical | Use as reading material only |
| quillai-network/quillshield_skills | `8bdd3c05` | 2026-11-10 | same | DO_NOT_INSTALL, score 100: 24 high, 26 medium; no critical | Use as reading material only (method ideas) |
| coinspect/learn-evm-attacks | `77342c4e` | 2026-11-10 | same | DO_NOT_INSTALL, score 100: 894 high (891 supply chain), 3045 medium | Use as reading material only |
| Cyfrin/audit-checklist | `008855fe` | 2026-11-11 | skillspector 2.12.0, `scan --no-llm` | CAUTION, score 39: 1 high (anti-refusal pattern), 3 medium | Ids and links only (no license) |
| OWASP/owasp-scsvs | `3f5229fe` | 2026-11-11 | same | DO_NOT_INSTALL, score 73: 5 high (tool misuse), 5 medium, 6 low | Ids and links only (CC-BY-SA) |
| shanzson/Smart-Contract-Auditor-Tools-and-Techniques | `eb45eaf9` | 2026-11-11 | same | SAFE, no issues | Link only (no license) |
| mariaelisaaraya/stellar-security-guide | `87e4b478` | 2026-11-12 | skillspector 2.12.0, `scan --recursive --no-llm` | DO_NOT_INSTALL, score 100: 14 high (credential access, chaining, script fetch), 103 medium (mostly `sudo` in node-hardening docs); no critical rule hit | Use as reading material only (2 checks rewritten) |
| stellar/stellar-dev-skill | `fb63412d` | 2026-11-12 | same | DO_NOT_INSTALL, score 100: 2 high (credential access), 61 medium (skill enumeration, unpinned `npx` MCP servers); 0% inspected by the content analyzers (missing `socksio` in the scanner env), so this is pattern-only | Keep as rewrite source (Apache-2.0); content read manually |
| stella/stella `.ai/local-skills/security-audit` | `86b74b2b` | 2026-11-12 | same | SAFE, no issues | Not used (web audit skill, not Soroban); workflow ideas only |
| sickn33/agentic-awesome-skills `skills/soroban-contract-audit` | `bbfc66fe` | 2026-11-12 | same | SAFE, no issues | Not used (finding-register template) |

`--no-llm` was used so repository content was not sent to an external model.

## Reading of the results
- **Every critical hit is documentation of offensive techniques**, not code aimed at whoever installs the repository: YARA rules for C2 framework names (Cobalt Strike, Sliver, Meterpreter), reverse-shell one-liners and PHP webshell snippets inside Markdown pages about exploitation, persistence and post-exploitation. Both repositories are offensive-security skill collections, so these matches are expected.
- **Executable files**: pentest-ai ships `install.sh` and `db/*.sh`; `install.sh` can `sudo` install pentest tools (nmap, sqlmap, hydra…) through the system package manager and supports `curl | bash`. CyberSecurity-Skills ships three index-maintenance Python scripts. A grep for network calls, credential paths, encoded payloads and persistence found nothing beyond the documented installer behaviour. None of these files was executed.
- **High hits in the paths we use** (pentest-ai `agents/api-security.md`, `agents/code-auditor.md`, business-logic agent; CyberSecurity-Skills `12-代码审计-CodeAudit`, `34-API安全-APISecurity`): none in pentest-ai; 25 in CyberSecurity-Skills (tool misuse, privilege escalation, YARA, SSRF), all describing attack techniques in prose or examples.

## Conditions of use
- Read only; never install, run or vendor either repository.
- Rewrite in our own words; harmless confirmation steps only. C2, phishing, evasion, persistence and webshell content is not used (see the plan in `docs/sec-web-v2-plan.md` §2).
- CyberSecurity-Skills has known factual errors; every fact taken from it is verified independently.

## Reading of the 2026-11-10 scans (EVM sources)
- **pashov/skills and quillshield_skills** are agent skills for auditing contracts. The high hits are agent-behaviour rules (tool misuse, "rogue agent", memory, prompt-injection and anti-refusal patterns) matched on instructions that tell an auditing agent to run shell commands, keep a findings ledger and keep going after a refusal-like doubt, plus x-ray's git-history scripts flagged as analysis evasion. None is code aimed at the reader. We use only the attack-vector catalog (pashov) and method ideas (quillshield), rewritten; no instruction text is copied.
- **learn-evm-attacks** is a Foundry repository of exploit reproductions. The 891 supply-chain hits are its vendored dependencies, RPC caches and scripts; the rest match exploit code, which is the repository's subject. We read only case metadata (frontmatter tags and write-ups) and never run its tests.
- **Cyfrin/audit-checklist and OWASP SCSVS** are checklists. The high hits match checklist questions that mention bypassing checks and running tools (security questions read as agent instructions). We use only item ids and links from both; no text is copied.

## Reading of the 2026-11-12 scans (Soroban sources)
- **stellar-security-guide**: about 60% of the repository is Linux/validator hardening; the `sudo`, credential-path and script-fetch hits are those instructions and an Ansible playbook. Nothing in the contract part is aimed at the reader. Two checks were rewritten (overwrite instead of accumulate, parallel `Vec` lengths); its "GOOD" `initialize` example and its reentrancy explanation are wrong and were not used.
- **stellar-dev-skill**: the hits are skill-routing text and unpinned `npx` commands for MCP servers in its install docs. We read `skills/smart-contracts`, `skills/assets` and `skills/zk-proofs` and rewrite facts; nothing is installed or run.
