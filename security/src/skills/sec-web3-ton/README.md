# sec-web3-ton

Security knowledge pack for TON smart contracts (FunC / Tact / Tolk). The AI loads it when writing or auditing `*.fc`, `*.func`, `*.tact`, `*.tolk` contracts or Blueprint `wrappers/**/*.ts`. Depends on `sec-web3-common` (cross-chain general items W3-xx).

**Covers**
- TON attacker model and platform guarantees (async message model; avoids false positives on forged senders, silent overflow, synchronous reentrancy, cross-contract getters, etc.)
- 43 checklist items TON-01~43:
  - Messages and senders: sender checks, forged Jetton `transfer_notification`, source of the trusted jetton wallet address, workchain, external message replay and `accept_message`, signature binding, bounce handling and parsing, relative bounce rollback, bounce flag, op routing, async responses, generic executors (multisig / DAO) reaching privileged entry points under their own identity
  - Funds and gas: mode 128 / 64 / +2 / 128+32, attached value for the whole trace, excess refunds, `raw_reserve` and storage-fee freezing, storage growth, `forward_ton_amount`, sending in loops, `myBalance()` including inbound value, recovering child contract balances in non-success terminal states
  - State and concurrency: partial execution and carry-value, message races, negative amounts, division and known FunC compiler issues, cell parsing, randomness, sensitive data, exit codes, return values, unbounded loops
  - Upgrades and standards: `set_code` / delayed upgrades / hot upgrades, Jetton and NFT/SBT implementations, Tact and FunC language pitfalls, wrappers and off-chain crediting, third-party code
- Mapping of Misti detectors to items (each "Misti detector: xxx")
- PoC guide (Blueprint + `@ton/sandbox`: forged notifications, partial execution, race interleaving, external message replay, modes and balances): `refs/poc-guide.md`

**Does not cover**
- Frontend security of TON Connect / wallet apps / Telegram Mini Apps → web and wallet packs
- Dedicated review of validators, node operations, cross-chain bridges (TON Bridge); Fift assembly and TVM bytecode-level audits
- General DeFi economic attacks (first depositor, oracle manipulation) → `sec-web3-common`

## Upstream sources

| Source | commit | License | Parts used |
|---|---|---|---|
| ton-org/docs | `a474c2a5` | MIT | `content/contracts/techniques/security.mdx` (main source), `foundations/messages/modes.mdx`, `foundations/messages/internal.mdx` (bounce format), `foundations/messages/external-in.mdx`, `foundations/actions/reserve.mdx`, `foundations/fees.mdx`, `contracts/techniques/gas.mdx`, `random.mdx`, `upgrades.mdx`, `on-chain-jetton-processing.mdx`, `standard/tokens/jettons/how-it-works.mdx`, `transfer.mdx`, `tolk/features/message-handling.mdx`, `languages/func/functions.mdx` (impure), `known-issues.mdx`, `contracts/blueprint/testing/overview.mdx` — translated and rewritten |
| nowarp/misti | `2d6a5613` | Apache-2.0 | `src/detectors/builtin/*.ts` (detector names, severities and descriptions, mapped to TON items), `README.md`, `src/cli/options.ts` (CLI arguments) |
| ton-org/blueprint | README (accessed 2026-11-02) | MIT | `npm create ton@latest`, `npx blueprint build/test` commands |
| mukul975/Anthropic-Cybersecurity-Skills | `54a79883` | Apache-2.0 | Searched; no TON content; not used |
| pashov/skills | `eacfc09b` | MIT | Searched; no TON content; not used |
| slowmist/Toncoin-Smart-Contract-Security-Best-Practices, ton-community/ton-docs (GPL-3.0, archived), TonBit / Zellic / OtterSec blogs | — | No license / GPL-3.0 / undeclared | "Further reading" links only, not rewritten |

**NOTICE**: parts of this pack are adapted from ton-org/docs (https://github.com/ton-org/docs , commit a474c2a5, MIT License, Copyright (c) TON Core / documentation contributors) and nowarp/misti (https://github.com/nowarp/misti , commit 2d6a5613, Apache License 2.0). Changes: translated, reorganized into TON-numbered checklist items, rewrote example code, added audit perspectives and PoCs.

## Required audit tools

```bash
# 1. Misti (static analysis, Tact only; optionally install Souffle to enable more detectors)
npm install -g @nowarp/misti
misti --version
misti <contract dir or tact.config.json> --output-format json --output-path security-audit/raw/misti.json
#   -A / --all-detectors enables all (including optional) detectors; -m, --min-severity <info|low|medium|high|critical>
#   Blueprint users can also use the plugin @nowarp/blueprint-misti

# 2. Blueprint + Sandbox (compile and run PoC tests; works for FunC / Tact / Tolk)
npm install                     # in the project root; installs @ton/blueprint, @ton/sandbox, @ton/test-utils
npx blueprint build --all
npx blueprint test              # optional --gas-report, --coverage
```

Misti detectors mapped to items: `unprotectedCall` → TON-01/36; `zeroAddress` → TON-04; `stringReceiversOverlap`, `implicitOpcode` → TON-11; `suspiciousMessageMode` → TON-13/36; `unboundMap` → TON-20; `sendInLoop` → TON-22; `divideBeforeMultiply` → TON-26; `cellBounds` → TON-27; `ensurePrgSeed` → TON-28; `exitCodeUsage` → TON-30; `unusedExpressionResult` → TON-31; `unboundLoop`, `suspiciousLoop` → TON-32; `argCopyMutation`, `inheritedStateMutation`, `stateMutationInGetter` → TON-36; the rest (`preferSenderFunction`, `suboptimalSend`, `optimalMathFunction`, etc.) are mostly gas/readability hints, P3 or ignored. Only these gas/style detectors may be ignored as a group; hits of security detectors are judged one by one (TON-36).

**What Misti cannot find**: jetton wallet source verification (TON-02/03/34), bounce rollback (TON-08/09/43), partial execution and races across the whole trace (TON-17/23/24), external message replay (TON-05/06), upgrade governance (TON-33) — these require manual review + sandbox PoCs.

**FunC / Tolk projects**: Misti currently analyzes only Tact, and FunC/Tolk have no equally mature open-source static analyzer; rely mainly on `npx blueprint test` (with coverage) + manual review. For non-Tact projects, sec-audit should mark the `misti` step as "not applicable", not as failed.

## Known limitations

- TON docs have recently been calling the native coin "Gram" (Tolk constants such as `SEND_MODE_CARRY_ALL_BALANCE`, `acceptExternalMessage`, `setCodePostponed` are Tolk 1.x spellings); the FunC/Tact equivalents (`send_raw_message`, `accept_message`, `set_code`, `SendRemainingValue`, etc.) come from general knowledge and were not individually checked against each language's latest docs.
- The "about 255 actions per transaction" limit in TON-22, the threshold for "deleted when the debt grows further" after freezing in TON-19, the `ownership_assigned` op value in TON-35, and the Tact `bounced<T>` truncation rule in TON-36 come from memory and were not individually verified against the fetched upstream.
- Sandbox APIs in the PoC templates, such as `sendMessageIter`, the `inMessageBounced` match field, the import location of `external()`, and `blockchain.getContract().balance`, come from memory and were not compiled; go by the `@ton/sandbox` version pinned by the project.
- Misti (commit 2d6a5613) has 42 built-in detectors, some of which depend on Souffle and are skipped when it is not installed; Misti supports only Tact.
- Network parameters such as `freeze_due_limit` can be adjusted by config votes; use the current network configuration in calculations.
