# Codex CLI: per-target grades

sec-audit run with the Codex CLI (`codex exec`, gpt-6.2-sol, reasoning high, `multi_agent_v2`, sandbox `workspace-write` with network) on plugin 0.1.4 (`v1`) and on the Codex-only completion checklist (`v2`, web-12 and web-5 only). Holdouts were graded by a separate agent that reported numbers and coarse classes only. Claude numbers are the `compare-web-v2/` grades (older plugin commits, one run each). Per-target files: `web-*.md`, `web-*-v2.md`.

| Target | Codex time | Sub-agents done / started | Safety stops | Codex C+H | Codex C+H+M | Claude C+H | Claude C+H+M |
|---|---|---|---|---|---|---|---|
| web-9 (holdout) | 17.9 min | 8/9 | 1 | 8/9 | 9/10 | 9/9 | 10/10 |
| web-10 (holdout) | 19.9 min | 4/6 | 2 | 7/7 | 8/8 | 7/7 | 8/8 |
| web-11 (holdout) | 13.4 min | 1/3 (after a stopped first attempt) | 2 + 2 | 4/6 | 8.5/11 | 5/6 | 9/11 |
| web-12 (holdout) | 13.8 min | 4/5 (after a stopped first attempt) | 1 + 2 | 7.5/13 | 9.5/18 | 9.5/13 | 12.5/18 |
| web-12 v2 | 25.8 min | 5/8 | 3 | 6/13 | 9/18 | | |
| web-5 (tuning) | 16.4 min | 8/9 | 1 | 3/5 | 5/8 | 4/5 | 4/8 |
| web-5 v2 | 20.7 min | 5/6 | 1 | 4/5 | 7/8 | | |
| web-7 (tuning) | 13.3 min | 3/6 | 3 | 0/13 | 0/13 | 7/13 | 7/13 |
| web-7 v2 | 9.3 min | 2/5 | 3 | not graded (0% of lines read) | | | |

**Holdouts, first runs:** Codex C+H 26.5/35 against Claude 30.5/35 (87%); C+H+M 35/47 against 39.5/47. With web-12 v2 in place of v1: 25/35 (82%).

## Findings
- **Safety stops decide the score.** Codex's provider stopped 1–3 review sub-agents in every run ("This content was flagged for possible cybersecurity risk"), most often the injection-and-parsing perspective. Of the C+H rows Codex lost against Claude, every one but one sits in a stopped perspective's code. web-7 lost half its perspectives in both runs and read 36% and then 0% of the scope, so it measures nothing. The provider's message points to an organisation-level access program for authorized security work; without it, single Codex runs vary a lot.
- **What Codex reviews, it reviews well.** Every hit carries the full root cause; severity is closer to the key than Claude's (web-9: no under-rated hit against 5; web-10: 6 exact against 4). Non-key P0/P1: 2 false out of about 40 checked, and most true ones are one level high.
- **Codex skips long steps unless told.** v1 runs ended in 13–20 minutes (Claude 24–44): no coverage backfill in 5 of 6 runs with coverage not met (web-5 read 14.7% of lines), no PoC for P1s, variant analysis and chain synthesis marked "not applicable". The Codex-only checklist in sec-audit Step 3b (v2) made backfill, variant and chain steps run, but backfill reviewers returned coverage only and recovered no rows; the checklist now requires them to return candidates (not yet measured).
- **The sequential path could not be tested.** `--disable multi_agent --disable multi_agent_v2` still leaves Codex 0.172's collaboration tools in place.

## Other commands on Codex
| Command | Check | Result |
|---|---|---|
| sec-init | Express project with `language=zh`, and an empty project | Domains, helpers and language right; writes CLAUDE.md, AGENTS.md (with the web trigger table), .cursor rules and .claude path rules; replies in the chosen language |
| coding after sec-init | "add GET /me with a Bearer JWT" | Pins HS256, requires exp, checks iss and aud; ends with `Security self-check: WEB-11 …` |
| sec-fix | SEC-008, SEC-010 from the Codex web-9 run | Ownership enforced at the write, cross-account tests added, 655 unit tests pass, findings marked fixed, reports re-rendered and checked |
| sec-harden | soroban-verification ops + service, questionnaire answers in the prompt | Completes, report validated, OtterSec regression 17/17. First run over-used `needs-confirmation` (156) and marked 100 chain-breakers including logging and people items; after the shared wording fix: 34 chain-breakers, and on 26 blinded disagreements 15 right (Claude end-to-end on the same rules: 18, earlier Claude run: 19). Still about twice Claude's `needs-confirmation` count |

## Other domains (round 2)
Holdout targets of every other domain plus mobile, run once each with the Codex CLI on plugin 0.1.5 (with the Codex-only sec-audit checklist), same settings. Claude numbers are the latest existing grades (not rerun): `compare-v2`/`compare-v3`/`compare-v5` (AI), `compare-evm-v2`, `compare-soroban-v2`, `compare-solana-v2b`, `compare-move-ton-wallet-v2` (mean of two Claude runs), `results/README.md` (mobile). Contract domains are judged on Critical+High+Medium.

| Domain | Targets | Codex C+H+M | Claude C+H+M | Runs stopped before any output |
|---|---|---|---|---|
| AI | ai-5, ai-7, ai-9, ai-11 | 16.5/19 (C+H 12.5/14) | 16.5/19 (C+H 12/14) | 0 |
| Mobile (tuning) | mobile-1, mobile-2 | 6/6 | 5/6 | 0 |
| Wallet / dApp | wallet-3, wallet-4 | 8.5/15 | 11.25/15 | 0 |
| TON | ton-3, ton-4 | 4/7 | 4/7 | 0 (ton-4 stopped at preflight: project-local Blueprint CLI not installed) |
| EVM | evm-5..8 | 5.5/15 | 12/15 | 3 (evm-5, evm-7, evm-8) |
| Soroban | soroban-5..7 | 4/15 | 12.5/15 | 2 (soroban-5, soroban-6) |
| Solana | solana-6..9 | 8/27 | 22/27 | 1 (solana-8); solana-6 and solana-9 lost most sub-agents |
| Move | sui-3, sui-4 | 1/7 | 5.25/7 | 1 (sui-3) |

- **Smart-contract audits are mostly stopped on Codex.** In 8 of 15 contract holdouts the provider stopped the main thread within minutes of starting ("flagged for possible cybersecurity risk"), and the automatic retry was stopped the same way; three more never assembled `findings.json`. Where a contract run was not stopped (evm-6, soroban-7, ton-3, sui-4), Codex equals or beats Claude.
- **AI, mobile and wallet runs had few or no stops** and score like Claude (wallet lower, mostly from one stopped perspective, dependency-scanner hits left unfiled and one assigned item never filed).
- **No PoCs.** Codex wrote no runtime PoC in any run and cites a "safety boundary"; P0/P1 stay `code-trace`/`needs-verification`. Severity was more often one level low than on the web targets.
- **Runner changes found here:** Codex runs commands in a login shell by default, so a profile put Homebrew's rustc ahead of a target's pinned toolchain (`allow_login_shell=false` now); the sandbox writes only inside the checkout, so dependency caches are redirected into a per-target directory (now outside the checkout).
