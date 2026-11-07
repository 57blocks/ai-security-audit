# SkillSpector scans of upstream sources

`sources.yaml` requires a scan with [NVIDIA/SkillSpector](https://github.com/NVIDIA/skillspector) before a source is used. This file records the result and the reviewer's reading of it. A scan only says what the repository contains; the decision is whether we may **read** it as reference material. We never install, run or ship these repositories.

| Source | Commit | Date | Mode | Result | Decision |
|---|---|---|---|---|---|
| 0xSteph/pentest-ai-agents | `e5d7aa02` | 2026-11-05 | skillspector 2.12.0 (`62c2fe86`), `scan --recursive --no-llm` | CRITICAL / DO_NOT_INSTALL, 227 issues (7 critical, 76 high); 97.9% of files inspected | Use as reading material only |
| Hi-FullHouse/CyberSecurity-Skills | `67d35c0c` | 2026-11-05 | same | CRITICAL / DO_NOT_INSTALL, 918 issues (29 critical, 382 high); 92.5% of files inspected | Use as reading material only |

`--no-llm` was used so repository content was not sent to an external model.

## Reading of the results
- **Every critical hit is documentation of offensive techniques**, not code aimed at whoever installs the repository: YARA rules for C2 framework names (Cobalt Strike, Sliver, Meterpreter), reverse-shell one-liners and PHP webshell snippets inside Markdown pages about exploitation, persistence and post-exploitation. Both repositories are offensive-security skill collections, so these matches are expected.
- **Executable files**: pentest-ai ships `install.sh` and `db/*.sh`; `install.sh` can `sudo` install pentest tools (nmap, sqlmap, hydra…) through the system package manager and supports `curl | bash`. CyberSecurity-Skills ships three index-maintenance Python scripts. A grep for network calls, credential paths, encoded payloads and persistence found nothing beyond the documented installer behaviour. None of these files was executed.
- **High hits in the paths we use** (pentest-ai `agents/api-security.md`, `agents/code-auditor.md`, business-logic agent; CyberSecurity-Skills `12-代码审计-CodeAudit`, `34-API安全-APISecurity`): none in pentest-ai; 25 in CyberSecurity-Skills (tool misuse, privilege escalation, YARA, SSRF), all describing attack techniques in prose or examples.

## Conditions of use
- Read only; never install, run or vendor either repository.
- Rewrite in our own words; harmless confirmation steps only. C2, phishing, evasion, persistence and webshell content is not used (see the plan in `docs/sec-web-v2-plan.md` §2).
- CyberSecurity-Skills has known factual errors; every fact taken from it is verified independently.
