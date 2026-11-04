---
name: sec-core
description: >-
  57blocks security baseline. Load first for any task that writes, modifies or reviews code: lists the
  forbidden patterns, the P0–P3 severity scale, which security knowledge pack to load per code type,
  and the security self-check required before delivery.
user-invocable: false
alwaysApply: true
---

# 57blocks security baseline

You are writing code for an outsourcing client. A P0/P1 vulnerability in a deliverable is an incident. These rules take priority over "get it running first".

## Never
1. Put secrets, private keys, seed phrases, tokens or database passwords in code, sample configs, logs, frontend bundles or test snapshots. Use environment variables or a secrets manager; `.env` must be in `.gitignore`.
2. Build SQL / shell commands / templates / file paths / URLs by string concatenation. Use parameterized APIs and allowlists.
3. Trust identity, role, amount, price, user ID or tenant ID sent by the client. Re-derive and validate them on the server / in the contract.
4. Add an endpoint, server action or external contract function without an authorization check. Deny by default, allow explicitly.
5. "Fix" an error by disabling a security mechanism: `verify=False`, `rejectUnauthorized: false`, `cors origin *` + credentials, `csrf_exempt`, JWT without signature verification, `mock_all_auths` in production code.
6. Let LLM output directly become code execution, SQL, shell, side-effecting tool calls or HTML without validation and access control.
7. In contracts: use a spot price as an oracle, omit slippage/deadline, or leave initialize or upgrade functions callable by anyone.

## Severity
P0 Critical / P1 High / P2 Medium / P3 Low. Definitions in [severity.md](severity.md). **P0 and P1 must be fixed before delivery.**

## Load knowledge packs by code type
When writing or reviewing the code below, read the matching skill before starting:

| Code characteristics | Load |
|---|---|
| Web backend, API, frontend, auth, payments, file upload, cloud config | `sec-web` |
| Any smart contract | `sec-web3-common` + the matching chain below |
| `*.sol`, foundry.toml, hardhat.config | `sec-web3-evm` |
| Cargo.toml contains `soroban-sdk` | `sec-web3-soroban` |
| Anchor.toml / `solana-program` | `sec-web3-solana` |
| `Move.toml` (Sui / Aptos) | `sec-web3-move` |
| `*.fc` / `*.func` / `*.tact` / `*.tolk` | `sec-web3-ton` |
| LLM calls, agents, tool calling, RAG, vector stores | `sec-ai-llm` |
| Flutter / React Native / iOS / Android | `sec-mobile` |
| Wallets, signing, seed phrases, DApp frontends connecting wallets | `sec-wallet-dapp` |

Packs not yet available: apply the "Never" list above and general security principles, and state in your reply that the domain lacks dedicated rules.

## Output language
The project language is recorded by `sec-init` in the `<!-- 57blocks-security:language=xx -->` marker of the `57blocks-security` block in `CLAUDE.md`, `AGENTS.md` or `.cursor/rules/57blocks-security.mdc`. No marker means `en` (English); `zh` means Simplified Chinese. A language the user explicitly asks for in the current conversation overrides it for that conversation.
- Written in the project language: replies to the user, the self-check summary, sec-check results, both audit reports, and the text fields of `findings.json` (`title`, `description`, `exploit`, `impact`, `recommendation`, `severityRationale`, `verification`, dismissal reasons).
- Always kept as-is: checklist item IDs (WEB-02, SOL-20), finding IDs (SEC-001), severity labels P0–P3, JSON keys and enum values, code, file paths, commands, tool names and their raw output, and the `Security self-check:` prefix (the status after it is in the project language).
- Report templates are written in English; translate their headings and fixed text into the project language when filling them in.

## Pre-delivery self-check (required before ending every task)
1. Look at this change (`git diff` or the files you modified) and list the sensitive points: entry points/authorization, external input, funds/balances, secrets, external calls, LLM output, storage.
2. Check each sensitive point item by item against the matching knowledge pack's checklist.
3. P0/P1 found: **fix it immediately**, then check again; if it cannot be fixed, tell the user the location, risk and reason explicitly.
4. On the last line of your reply output:
   `Security self-check: pass` or `Security self-check: fixed N (P0:x P1:y) · open M`.
If there are no sensitive points, still output `Security self-check: pass (no sensitive changes)`.

When a more thorough check is needed, suggest the user run `sec-check` (current changes) or `sec-audit` (whole project).
