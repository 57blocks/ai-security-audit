# sec-web3-ton

Security knowledge pack for TON smart contracts (FunC / Tact / Tolk). The AI loads it when writing or auditing `*.fc`, `*.func`, `*.tact`, `*.tolk` contracts or Blueprint `wrappers/**/*.ts`. Depends on `sec-web3-common` (cross-chain general items W3-xx).

**Covers**
- TON attacker model and platform guarantees (async message model; avoids false positives on forged senders, silent overflow, synchronous reentrancy, cross-contract getters, etc.)
- 61 checklist items TON-01~61:
  - Messages and senders: sender checks, forged Jetton `transfer_notification`, source of the trusted jetton wallet address, workchain, external message replay and `accept_message`, signature binding, bounce handling and parsing, guard branches that refund but do not end the handler, relative bounce rollback, bounce flag, op routing, async responses, generic executors (multisig / DAO) reaching privileged entry points under their own identity, orders whose early actions change authority for later ones, non-idempotent responses and `query_id` used as authorization, multi-leg pending children keyed by an attacker-chosen field, default/zero credentials
  - Funds and gas: mode 128 / 64 / +2 / 128+32, attached value for the whole trace, excess refunds, `raw_reserve` and storage-fee freezing, storage growth, `forward_ton_amount`, sending in loops, `myBalance()` including inbound value, recovering child contract balances in non-success terminal states, send-mode flags combined with `+`, extra currencies
  - State and concurrency: partial execution and carry-value, asset-holding handlers that throw instead of refunding, message races, negative amounts, division and known FunC compiler issues, cell parsing, randomness, sensitive data, exit codes, return values, unbounded loops, guard bypass by direct transfers to the protocol's jetton wallet, message-ordering and `now()` monotonicity assumptions
  - Upgrades and standards: `set_code` / delayed upgrades / hot upgrades, Jetton and NFT/SBT implementations, Tact (deprecated 2026-06) and FunC language pitfalls, wrappers and off-chain crediting, third-party code and libraries, masterchain / elector contracts, deployment and initialisation
  - Tolk and FunC language: `lazy` loading and `match`/`else`, `fromSlice` options, `!` / `any_address` / casts, FunC `-1` booleans (`refs/items-tolk-func.md`)
  - Wallets, claims and jetton integration: Merkle-proof claims (mintless jettons, compressed NFTs), Wallet V5 extensions and owner-signed internal requests, governed / non-standard jettons (`refs/items-wallets-jettons.md`)
- Platform changes through TVM v15 (mainnet 2026-07-23) and Tolk 1.5 folded into the items (rich bounces, `+2` semantics, outbound size caps, library restrictions, anycast removal, Jetton 2.0 shard-prefixed wallets)
- Protocol pages: DEX with jetton vaults or router (`refs/proto-dex-jetton-vaults.md`), staking and liquid staking with nominator pools (`refs/proto-liquid-staking.md`)
- Mapping of Misti detectors (Tact) and Acton `acton check` lint rules (Tolk) to items
- PoC guide (Blueprint + `@ton/sandbox`: forged notifications, partial execution, race interleaving, external message replay, modes and balances): `refs/poc-guide.md`

**Does not cover**
- Frontend security of TON Connect / wallet apps / Telegram Mini Apps → web and wallet packs
- Dedicated review of validators, node operations, cross-chain bridges (TON Bridge); Fift assembly and TVM bytecode-level audits
- General DeFi economic attacks (first depositor, oracle manipulation) → `sec-web3-common`

## Upstream sources

| Source | commit | License | Parts used |
|---|---|---|---|
| ton-org/docs | `a474c2a5`, `4fa476c9` | MIT (code) / CC-BY-SA-4.0 (docs text) | **Link only** (decided 2026-11-18): pages are cited by URL as further reading, mainly for facts with no primary source (Jetton 2.0 release and recommendation, extra-currency mainnet status, Tolk version history, `lazy` write-back, FunC known-issue list, gasless relayer model); no text, structure or examples are rewritten from them. Facts the pack keeps were re-sourced to the rows below |
| nowarp/misti | `2d6a5613` | Apache-2.0 | `src/detectors/builtin/*.ts` (detector names, severities and descriptions, mapped to TON items), `README.md`, `src/cli/options.ts` (CLI arguments) |
| ton-blockchain/ton | `doc/GlobalVersions.md` @ `5e839c00` (2026-10-07) and `857b8a5` (2026-10-19); `crypto/block/{transaction.cpp,transaction.h,block.tlb}`, `crypto/vm/{vm.cpp,excno.hpp,arithops.cpp}`, `crypto/func/{analyzer.cpp,builtins.cpp}`, `tolk/{ast-from-tokens.cpp,pipe-ast-to-legacy.cpp}`, `tolk-tester/tests`, `crypto/smartcont/{stdlib.fc,wallet3-code.fc,elector-code.fc,tolk-stdlib/*.tolk}` @ `857b8a5`; issues #1656–#1658, #1678 | LGPL-2.0 | TVM v9–v17 behaviour changes, action-phase rules (send/reserve modes, result codes, action limit, bounce body), storage-phase freezing, exit codes, FunC/Tolk compiler behaviour, stdlib API names and elector opcodes, cited as facts; no code copied |
| ton-blockchain/TEPs | master `6b83acf` (2026-10-26) | TEP text (no licence file) | TEP-2 (address flags), TEP-62, TEP-74, TEP-85, TEP-89, TEP-126 (compressed NFT), TEP-160 (dispatch queue), TEP-467 (normalized message hash), TEP-526 (scaled-UI jettons) — opcodes and rules cited as facts |
| ton-blockchain/token-contract | `1182ad9` | MIT | `ft/jetton-wallet.fc`, `ft/jetton-minter.fc`, `ft/params.fc`, `nft/nft-item.fc` — reference checks (sender, value, bounce) cited as facts |
| ton-blockchain/jetton-contract | `f2fb1fbb` (branch `jetton-2.0`) | none declared | `contracts/jetton-utils.fc` (shard-prefixed wallet address) — cited as facts |
| ton-blockchain/wallet-contract-v5 | `ff2a9cd` | MIT | `contracts/wallet_v5.fc` (auth prefixes, c5 validation, exit codes), code hash — cited as facts |
| ton-blockchain/stablecoin-contract | `5a3b500` | MIT | README and `contracts/jetton-wallet.fc` (admin powers, master-only burn) — cited as facts |
| ton-community/mintless-jetton | `77763e6` | none declared | claim opcode, proof checks, claim window — cited as facts |
| ton-org/sandbox | `4fb4a5c` | MIT | README API names used in poc-guide (`printTransactionFees`, `blockchain.now`, `sendMessageIter`) |
| ton-blockchain/acton | `fbbc3c3e` | Apache-2.0 OR MIT | `acton check` command and lint rule ids/descriptions (`docs/content/docs/rules/*`) mapped to items |
| espritoxyz/tsa | `61391281` | MIT | CLI modes (`func`, `tact`, `fift`, `boc`) from `docs/modes/error-detection-mode.md` |
| sanbir/ton-auditor-skills | `0fa20be` | MIT | attack vectors V9, V20, V45–V47, V50, V90, V114, V115 — ideas rewritten into TON-49/55/56/58/53 |
| fjor1025/InfoSec-Framework | `e505d3f` | MIT | `TON-FunC/TON-CHECKS.md` contract-lifecycle checks — ideas rewritten into TON-58 |
| ton-org/blueprint | README (accessed 2026-11-02) | MIT | `npm create ton@latest`, `npx blueprint build/test` commands |
| mukul975/Anthropic-Cybersecurity-Skills | `54a79883` | Apache-2.0 | Searched; no TON content; not used |
| pashov/skills | `eacfc09b` | MIT | Searched; no TON content; not used |
| ton-blockchain/skills (`tolk`, `func2tolk`, `acton`) | `35ddd7f` | none declared | Link only: https://github.com/ton-blockchain/skills (used to confirm Tolk API names) |
| trailofbits/skills `ton-vulnerability-scanner` | `149d7b2` | CC-BY-SA-4.0 | Link only: https://github.com/trailofbits/skills |
| PositiveSecurity/ton-audit-guide | `55827b9` | none declared | Link only: https://github.com/PositiveSecurity/ton-audit-guide |
| elsvv/ton-best-practices-skill | `fe0f74f` | none declared | Link only: https://github.com/elsvv/ton-best-practices-skill |
| tact-lang/tact | `e3d66056` (deprecation notice, 2026-06-23) | MIT | Deprecation status; `setData` caution from `docs/.../ref/core-contextstate.mdx` — rewritten |
| Public audit reports and post-mortems: TonBit MeMeStore (bench ton-1), Trail of Bits TON multisig v2 (bench ton-2), TAC bridge post-mortem (2026-05), Quantstamp Storm Trade; gap-mining 2026-11: Mayan TON (OtterSec), Torch DEX (Zellic), FIVA (Trail of Bits), Crouton Finance (Quantstamp) | — | proprietary | Cited by URL in item sources; findings described in our own words |
| slowmist/Toncoin-Smart-Contract-Security-Best-Practices, ton-community/ton-docs (GPL-3.0, archived), TonBit / Zellic / OtterSec blogs, CertiK "Tolk Security Explained" (2026-09) | — | No license / GPL-3.0 / undeclared | "Further reading" links only, not rewritten |

**NOTICE**: parts of this pack are adapted from nowarp/misti (https://github.com/nowarp/misti , commit 2d6a5613, Apache License 2.0), ton-blockchain/acton (https://github.com/ton-blockchain/acton , commit fbbc3c3e, dual Apache License 2.0 / MIT, used under Apache-2.0, Copyright (c) 2025 TON Core), espritoxyz/tsa (https://github.com/espritoxyz/tsa , commit 61391281, MIT License, Copyright (c) 2024 Esprito Tech QFZ LLC), sanbir/ton-auditor-skills (https://github.com/sanbir/ton-auditor-skills , commit 0fa20be, MIT License, Copyright (c) 2024 AI Skills Contributors), fjor1025/InfoSec-Framework (https://github.com/fjor1025/InfoSec-Framework , commit e505d3f, MIT License, Copyright (c) 2026 pontifex73) and tact-lang/tact (https://github.com/tact-lang/tact , commit e3d66056, MIT License, Copyright (c) 2023 The Tact Authors). Full Apache-2.0 text: https://www.apache.org/licenses/LICENSE-2.0 . Changes: translated, reorganized into TON-numbered checklist items, rewrote example code, added audit perspectives and PoCs. ton-org/docs (CC BY-SA 4.0 text) is cited by link only; no text from it is used.

## Required audit tools

```bash
# 1. Misti (static analysis, Tact only; optionally install Souffle to enable more detectors)
#    Tact is deprecated (2026-06-23) and Misti has had no detector release since 2025-09 (pin 2d6a5613); still use it for existing Tact code
npm install -g @nowarp/misti
misti --version
misti <contract dir or tact.config.json> --output-format json --output-path security-audit/raw/misti/   # directory; writes warnings.json
#   -A / --all-detectors enables all (including optional) detectors; -m, --min-severity <info|low|medium|high|critical>
#   Blueprint users can also use the plugin @nowarp/blueprint-misti

# 2. Blueprint + Sandbox (compile and run PoC tests; works for FunC / Tact / Tolk)
npm install                     # in the project root; installs @ton/blueprint, @ton/sandbox, @ton/test-utils
npx blueprint build --all
npx blueprint test              # optional --gas-report, --coverage

# 3. Acton (official TON toolchain; `acton check` is the Tolk linter)
curl -LsSf https://github.com/ton-blockchain/acton/releases/latest/download/acton-installer.sh | sh
acton check --output-format sarif --output-file security-audit/raw/acton.sarif   # also json/github/gitlab
acton check --explain E016      # rule explanation
#   Security-relevant rules: E007 no-bounce-handler, E012 send-mode-literal, E013 unauthorized-access, E014 several-not-null-assertions,
#   E015 reserve-mode-literal, E016 dangerous-send-mode-missing-safety-comment, E018 random-requires-initialization, E019 divide-before-multiply,
#   E006 pure-function-call-unused, E011 asm-function-missing-safety-comment, E024 enum-cast-missing-safety-comment, E031 unnecessary-not-null-assertion
#   Acton also offers `acton test` (with mutation testing and coverage) and `acton func2tolk`.

# 4. TSA — TON Symbolic Analyzer (bytecode level, any language once compiled; finds TVM runtime errors: cell under/overflow, bad types, division by zero; generates tests; jetton honeypot mode)
docker run --platform linux/amd64 -it --rm -v "$PWD":/project ghcr.io/espritoxyz/tsa:latest --help
java -jar tsa-cli.jar func -i contracts/x.fc --fift-std <fift-stdlib-dir> -o security-audit/raw/tsa.sarif   # or: tact -c tact.config.json -p <project> -i <contract>; fift; boc (for compiled Tolk)
```

Acton rules mapped to items: E007 → TON-08; E012/E015/E016 → TON-45 (and TON-13/14/15); E013 → TON-01; E006 → TON-37; E011/E014/E024/E031 → TON-48; E018 → TON-28; E019 → TON-26; E020/E021 (duplicated condition, identical branches) → review as TON-11/TON-31.

Misti detectors mapped to items: `unprotectedCall` → TON-01/36; `zeroAddress` → TON-04; `stringReceiversOverlap`, `implicitOpcode` → TON-11; `suspiciousMessageMode` → TON-13/36; `unboundMap` → TON-20; `sendInLoop` → TON-22; `divideBeforeMultiply` → TON-26; `cellBounds` → TON-27; `ensurePrgSeed` → TON-28; `exitCodeUsage` → TON-30; `unusedExpressionResult` → TON-31; `unboundLoop`, `suspiciousLoop` → TON-32; `argCopyMutation`, `inheritedStateMutation`, `stateMutationInGetter` → TON-36; the rest (`preferSenderFunction`, `suboptimalSend`, `optimalMathFunction`, etc.) are mostly gas/readability hints, P3 or ignored. Only these gas/style detectors may be ignored as a group; hits of security detectors are judged one by one (TON-36).

**What Misti cannot find**: jetton wallet source verification (TON-02/03/34), bounce rollback (TON-08/09/43), partial execution and races across the whole trace (TON-17/23/24), external message replay (TON-05/06), upgrade governance (TON-33) — these require manual review + sandbox PoCs.

**FunC / Tolk projects**: Misti analyzes only Tact. For Tolk, run `acton check` (lint rules above); for FunC, Tolk and Tact alike, TSA analyzes the compiled code symbolically and finds runtime errors and some inter-contract issues. Neither replaces manual review of message flows; rely on `npx blueprint test` / `acton test` (with coverage) + manual review. For non-Tact projects, sec-audit should mark the `misti` step as "not applicable", not as failed; mark `acton check` "not applicable" for non-Tolk projects.

## Known limitations

- TON docs have recently been calling the native coin "Gram" (Tolk constants such as `SEND_MODE_CARRY_ALL_BALANCE`, `acceptExternalMessage`, `setCodePostponed` are Tolk 1.x spellings); the FunC/Tact equivalents (`send_raw_message`, `accept_message`, `set_code`, `SendRemainingValue`, etc.) come from general knowledge and were not individually checked against each language's latest docs.
- The Tact `bounced<T>` truncation rule in TON-36 comes from memory and was not verified against the fetched upstream. (The freeze/delete thresholds in TON-19 and the `ownership_assigned` op in TON-35 were checked on 2026-11-18 against ton-blockchain/ton `transaction.cpp`, TEP-62 and token-contract `nft/op-codes.fc`.)
- Sandbox APIs in the PoC templates: `sendMessageIter` and the `inMessageBounced` match field were checked against @ton/sandbox v0.45.0 and @ton/test-utils v0.12.0 source (2026-11); the import location of `external()` and `blockchain.getContract().balance` were not compiled. Go by the `@ton/sandbox` version pinned by the project.
- TVM version facts (v9–v17) were checked against ton-blockchain/ton `doc/GlobalVersions.md` at 5e839c00; v16 and v17 were not activated on mainnet when written. Extra currencies have no active mainnet currency as of 2026-11.
- The TAC bridge root cause in TON-03/TON-38 is taken from the public post-mortem summary; the post-mortem page could not be re-fetched during writing.
- Misti (commit 2d6a5613) has 42 built-in detectors, some of which depend on Souffle and are skipped when it is not installed; Misti supports only Tact.
- Network parameters such as `freeze_due_limit` can be adjusted by config votes; use the current network configuration in calculations.
