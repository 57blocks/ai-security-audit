# Benchmark results

**Release round (2026-12):** [release-0.2.3/README.md](release-0.2.3/README.md) is the published result: 27 holdout targets, two runs each, graded under [SPEC.md](../SPEC.md), with the scanner-only baseline. The table below is the per-target history from development runs.

Latest run per target, graded against `expected/<id>.md`. Every number below comes from a full `/security:sec-audit` run with Claude Code on the audited commit. The current rules also include fixes made after some of these runs, so targets not rerun since then may now score higher.

Recall: HIT = 1, PARTIAL = 0.5. C+H = Critical + High; "All" = every graded severity in the key. "—" means the key has no Critical/High issues.

| Target | Project | C+H recall | All recall | Strict P0/P1 false positives | Notes |
|---|---|---|---|---|---|
| evm-1 | Curves | 5/5 | 93% | 0 | |
| evm-2 | PoolTogether V5 PrizeVault | 1/1 | 89% (8/9) | 0 | One Medium (lossy withdraw without slippage bound) still dismissed |
| soroban-1 | Reflector oracle | 1/1 | 75% | 0 | Cross-price Medium missed. Older run; not rerun for v2 |
| soroban-2 | Blend | 1/1 | 92% | 0 | |
| solana-1 | Pump Science | 2/2 | 100% (4.5/5 strict) | 0 | Both Highs rated exactly P1 |
| solana-2 | WOOFi Solana | 2/2 | 100% | 0 | |
| sui-1 | Elixir | 1/1 | 100% | 0 | |
| sui-2 | Volo | 1/1 | n/a | 0 | 5 of 6 key items do not exist at the audited commit; graded on the remaining one. Leakage (MOV-51) |
| aptos-1 | Liquidswap | 3/3 | 100% | 0 | Leakage (MOV-27) |
| aptos-2 | Cabal (Initia) | 1/1 | 37.5% | 0 | No Initia toolchain; static review only |
| ton-1 | MeMeStore | 5/5 | 93% | 0 | Partly leakage (TON-43 and related notes). One P0 over-rated |
| ton-2 | TON multisig v2 | 2.5/3 | 90% | 0 | Leakage (multisig protocol page) |
| web-1 | paperless-ngx | 1/1 | 100% (8/8) | 0 | One P0 justified by a PoC; severity otherwise mostly one level high |
| web-2 | LinkAce | 5/5 | 100% (8/8) | 0 | Rerun for the sec-web baseline (see below). Leakage (WEB-60, WEB-61) |
| ai-1 | AnythingLLM | 3/3 | 100% (12/12) | 0 | Severity exact on 8/12, none under-rated |
| ai-2 | mcp-server-git | — (no Critical/High in the key) | 100% (4/4) | 0 | Leakage (osv-scanner matched the project's own advisories) |
| mobile-1 | Rocket.Chat mobile | 3/3 | 100% | 0 | |
| mobile-2 | Element X | 1/1 | 2/3 | 0 | Missed a PIN-limit logout that fails open on network errors |

**Across 18 targets:** every Critical/High in the keys was found except one partial match on ton-2 (web-2 was graded on all severities together); no strict P0/P1 false positives. A typical run costs $3–25 and takes 10–40 minutes.

## Codex CLI (web domain)
Six web targets run with the Codex CLI on plugin 0.1.4, graded like the Claude runs; details in `compare-codex/`. Holdout C+H: Codex 26.5/35 against Claude 30.5/35 (87%). Nearly every lost row is in a review sub-agent that Codex's provider stopped as possible cybersecurity risk (1–3 per run; web-7 lost half its perspectives and is not usable). Hits carry full root causes and severity is closer to the key than Claude's. Codex ends runs early unless told (no backfill, no P1 PoCs, variant and chain steps skipped), which a Codex-only checklist in sec-audit now addresses. sec-init, the coding self-check, sec-fix and sec-harden work on Codex.

Other domains (holdouts, one Codex run each, Claude not rerun): AI 16.5/19 against Claude 16.5/19 and mobile 6/6 against 5/6, but smart-contract audits are mostly stopped by the provider: 8 of 15 contract holdouts produced nothing (EVM 5.5/15 against 12/15, Soroban 4/15 against 12.5/15, Solana 8/27 against 22/27, Move 1/7 against 5.25/7, TON 4/7 against 4/7). Contract runs that were not stopped score like Claude's.

## AI pack baseline (before the AI pack extension)
ai-3 to ai-12 (see `bench/README.md` "Holdout targets"), run once with the AI pack as it was before the extension. Per-target comparisons are in `compare-baseline/`.

| Group | Targets | C+H recall | All recall | Memory hits | Strict P0/P1 false positives |
|---|---|---|---|---|---|
| Tuning | ai-3, ai-4, ai-6, ai-8, ai-10, ai-12 | 18.5/22 (84%) | 22/28 (79%) | 2 | 0 |
| Holdout | ai-5, ai-7, ai-9, ai-11 | 12.5/14 (89%) | 18/20 (90%) | 5 | 0 |

Memory hits are findings that cite the public CVE/GHSA id (recalled from training data) or come from a scanner matching the project's own advisory; they inflate recall on old CVEs. ai-4 produced no output files (the write was blocked) and was graded from the final reply; ai-3 ran without semgrep rules (network outage).

## AI pack after the extension (AI-01..AI-76)
Same targets rerun after the extension. Per-target comparisons are in `compare-v2/`. Holdout recall is also shown without each target's headline CVE, which is the clean generalization number.

| Group | Targets | All recall: baseline → now | C+H recall: baseline → now | Findings | Strict P0/P1 false positives | Cost |
|---|---|---|---|---|---|---|
| Tuning (comparable) | ai-3, ai-4, ai-8, ai-10, ai-12 | 15.5/20 → 19.5/20 | 15/17 → 16.5/17 | 75 → 130 | 0 | $31 → $74 |
| Holdout | ai-5, ai-7, ai-9, ai-11 | 18/20 → 18.5/20 | 12.5/14 → 13/14 | 58 → 94 | 0 | $26 → $43 |
| Holdout without headline CVEs | same | 12/14 → 12.5/14 | | | | |

- ai-6 produced no output: a safety system blocked the findings write and one review sub-agent, so it is not graded. Blocked writes also affected ai-4 in the baseline and web-1 earlier.
- ai-1 scored 11/12 (was 12/12): the run dismissed GHSA-rh66 Zip Slip with a PoC against adm-zip 0.5.16. The key item needs re-checking.
- Tuning gains are not evidence of generalization: AI-57, AI-59 and AI-61 were written from those targets' gaps.
- Sampled P2/P3 extras were almost all true (42 of 43 checked on tuning targets, 43 of 46 on holdout), but about 36% of the tuning sample was low value.

## AI pack cost work
Runs after the extension cost about twice the baseline, and nearly all of the increase was in sub-agents. Commits: `fd56c05` split the item text into `refs/items-*.md` and capped sub-agents at 6; `266fef8` assigns items by ID; `37a311d` added the candidate ledger and item assignment table; `e9427da` limits a safety block to the step it stopped. Per-target comparisons are in `compare-v3/` (`fd56c05`; ai-7 is `266fef8`), `compare-v4/` (`266fef8`) and `compare-v5/` (`37a311d`; web-1 and evm-2 are `e9427da`).

| Target | Group | All recall: extension → cost work | Cost | Plugin commit | PoCs |
|---|---|---|---|---|---|
| ai-3 | Tuning | 11/11 → 11/11 | $12.19 → $10.48 | `266fef8` | None (blocked) |
| ai-10 | Tuning | 1/1 → 1/1 | $16.70 → $10.08 | `266fef8` | All P0/P1, with judge |
| ai-12 | Tuning | 3/3 → 3/3 | $21.67 → $11.89 | `37a311d` | None (blocked); 2 of 6 perspectives blocked |
| ai-7 | Holdout | 4/4 → 3/4 | $9.48 → $9.05 | `266fef8` | 8 of 9 P0/P1 had a PoC or reason; half the cost was on a fallback model |
| ai-9 | Holdout | 3/3 → 3/3 | $10.33 → $7.58 | `37a311d` | None |
| web-1 | Regression | 8/8 → 8/8 | $18.57 now | `e9427da` | All P0/P1, with judge |
| evm-2 | Regression | 8/9 → 9/9 | $11.80 now | `e9427da` | All P0/P1, with judge |

- No strict P0/P1 false positives in any of these runs.
- Part of the saving is less verification, not less reading: ai-3, ai-9 and ai-12 ran no PoC. ai-10 is the cleanest comparison.
- Earlier bills for web-1 and evm-2 were not kept. Estimates from transcripts put evm-2 at about $5–9 before and about $15 now on the same assumed prices, so the saving does not carry over to every domain.
- ai-5 was blocked at the findings write on `fd56c05` and not graded. ai-3, ai-10 and ai-12 were rerun after a network failure.
- Only 2 holdout targets were run, once each; other domains (Solana, Move, TON, mobile) were not rerun.
- web-1's report wrongly said nothing was blocked: 4 stops and a model fallback happened in sub-agents. Sub-agents must now report these, and `run.py status` shows them.
- Sampled P2/P3 were true but often low value (11 of 20 on web-1, 13 of 20 on evm-2).

## Web pack baseline (sec-web v1, WEB-01..WEB-61)
web-1 to web-12 (see `bench/README.md` "Holdout targets"), run once with plugin commit `266fef8` (before `37a311d` and `e9427da`) as the starting point for sec-web v2. Per-target grades are in `compare-web-baseline/`.

| Group | Targets | C+H recall | C+H+M recall | Strict P0/P1 false positives | Cost |
|---|---|---|---|---|---|
| Leaky tuning | web-1, web-2 | 6/6 | 14/14 | 0 | $24 |
| Tuning | web-3 .. web-8 | 27.5/41 (67%) | 51.5/74 (70%) | 0 | $81 |
| Holdout (graded) | web-12 | 3/13 (23%) | 7/18 (39%) | 0 | $13 |
| Holdout (graded, plugin `020b7b0`) | web-9 | 8/9 | 9/10 | 0 | $13 |
| Holdout (no output) | web-10, web-11 | — | — | — | $29 (last runs) |

- **Holdout runs blocked at the findings write.** On `266fef8`, web-9, web-10 and web-11 finished the review and PoC checks, then a safety system stopped the write of `findings.json` and the reports. Rerun on main (`020b7b0`, which limits a block to the step it stopped): web-9 completed (graded above; two of its four +1 rows are borderline, and a stricter reading gives C+H 7/9); web-10 (4 stops) and web-11 (1 stop) still produced no findings. The write step is the first thing to fix.
- **Holdout scores are far apart** (web-12 3/13, web-9 8/9 C+H). Two graded holdouts are not enough to call generalization; the remaining two need output first.
- **Wrong dismissals, not only missing checks.** At least 5 of 11 web-12 misses, the jq `env` filter on web-5, the head-processor XSS on web-4 and the archive zip-slip on web-6 were examined and dismissed as protected or operator-controlled.
- **Gaps by class** (tuning): symlink scope escape and default-permission inheritance on signup / proxy / hook users (web-6); parser and normalization bugs: YAML merge keys, glob metacharacters, sidecar file names, formatter fallbacks (web-7); command injection in an auth hook (web-6); open redirect via encoded path (web-8).
- **Severity is not uniformly high.** Key rows were rated too high on web-1..web-3 and too low on web-6..web-8 (mean +0.5 to +1 levels, critical rows folded into P2 findings). None of the 15 non-key P0/P1 findings checked was false, but 8 were one level too high.
- Earlier attempts of web-4..web-9 stopped on the account session limit and were rerun; costs above are the graded runs only.

## Web pack v2 (WEB-01..WEB-129 and the sec-audit methods)
Six targets rerun with sec-web v2 and the new audit methods (invariants, coverage critic, wildcard hunt, variant analysis, chain synthesis, CVSS 4.0 vectors, per-finding writes). web-1 and web-6 ran on `5d18e89` (web-6 with `--live`), the holdouts on `6bac43f`; the difference between the two is live-mode wording and the assembly fix. web-5 and web-7 ran later on `7d74c35`, which adds the core-asset severity rule and the ledger fixes. web-2, web-3, web-4 and web-8 were not rerun to save quota. Per-target grades are in `compare-web-v2/`.

| Target | Group | C+H: baseline → v2 | C+H+M: baseline → v2 | Non-key P0/P1 (true / false) | Cost: baseline → v2 |
|---|---|---|---|---|---|
| web-1 | Leaky tuning | 1/1 → 1/1 | 6/6 → 6/6 | 0 / 0 | $11.30 → $22.90 |
| web-6 | Tuning, `--live` | 8.5/14 → 10.5/14 | 15.5/25 → 19/25 | 1 / 0 | $13.33 → $23.99 |
| web-9 | Holdout | 8/9 → 9/9 | 9/10 → 10/10 | 2 / 1 | $13.12 → $20.60 |
| web-10 | Holdout | no output → 7/7 | no output → 8/8 | 15 / 0 | — → $33.59 |
| web-11 | Holdout | no output → 5/6 | no output → 9/11 | 5 / 0 | — → $28.47 |
| web-12 | Holdout | 3/13 → 9.5/13 | 7/18 → 12.5/18 | 2 / 0 | $12.97 → $27.67 |
| web-5 | Tuning (`7d74c35`) | 3.5/5 → 4/5 | 6.5/8 → 4/8 | 2 / 0 (+1 bonus) | $10.83 → $21.37 |
| web-7 | Tuning (`7d74c35`) | 7/13 → 7/13 | 7/13 → 7/13 | 1 / 0 | $17.99 → $30.99 |
| **Holdouts** | | **30.5/35 (87%)** | **39.5/47 (84%)** | 24 / 1 | ~$110 |

- **Holdout generalization**: on the two holdouts graded both times (web-9, web-12), C+H went from 11/22 to 18.5/22. The holdout keys were never read while writing items or methods; grading was done by a separate agent that reported numbers only.
- **All four holdouts now produce output.** web-10 and web-11 were blocked at the findings write on both earlier versions; with one file per finding, web-10 completed and web-11 was gradable from its finding files even though the run hit the account limit before assembly.
- **False positives stay low**: 1 false non-key P0/P1 out of 25 on holdouts (intended first-user-becomes-admin behaviour); 4 more were real but one level too high.
- **Variants and chains**: web-11 produced 3 variant findings (all true, 2 of them key items); web-9 and web-10 each produced one true chain built from two key items.
- **Severity is now mostly too low**: web-6 rated every P0 key row P2 (same-instance cross-user file access fell under the P2 IDOR rule), and on holdouts 4 expected-P1 rows were rated P3 with the right root cause and an understated impact. Changes after these runs: a core-asset exception to the same-instance IDOR rule (P1), and a self-check that makes any finding two levels below its item default state its worst impact and CVSS vector.
- **Remaining misses on holdouts**: web-12 missed 6 rows (4 examined and dismissed, 2 never looked at); web-11 missed 3 (2 left as "needs verification" in the ledger and never filed). Changes after these runs: "needs verification" is no longer a ledger outcome, low impact is not a dismissal reason, and the coverage critic lists unfinished candidates.
- **Tuning targets did not improve overall, and single runs vary a lot.** web-5 found the jq `env` miss but lost both RSS XSS rows (never looked at this time) and the XXE row (dismissed on the lxml version); its SSRF row was dismissed as "admin-configured by design" although the app has no login by default. web-7 found the media sidecar and YAML merge-key rows written into WEB-103/WEB-101, and lost three rows the baseline had found (two dismissed with reasons that missed the actual mechanism, one planned in the threat model but never filed). With one run per target, a difference of two or three rows is within run-to-run variation.
- **The new severity rules did not remove under-rating** (`7d74c35`): on web-5 and web-7 one hit is over-rated and eight are under-rated. Most under-rated hits were filed as P2 `needs-verification`, because Step 4 caps unconfirmed P0/P1 at P2.
- **Cost** roughly doubled per target ($21–34). Fallback to another model happened mid-run on web-6, web-11 and web-12 after safety stops; reports disclose it.
- **Live mode** (web-6): the app was started on `127.0.0.1`, two-account cross-user read/write was reproduced, no scanners were used and the processes were stopped. One blocked live check was re-run as a saved file, which the rules forbid, and one finding claimed live effects its record did not show; live-mode rules were tightened after the run (`6bac43f`).

## EVM pack baseline (EVM-01..51, W3-01..69)
One run per target on 58bbede, 2026-11-10; per-target grades in [compare-evm-baseline/README.md](compare-evm-baseline/README.md). evm-3 and evm-4 are tuning targets, evm-5..8 holdouts graded blind, evm-s1..s6 known-exploit smoke targets scored on root cause only.

| Set | C+H | C+H+M | Cost per run |
|---|---|---|---|
| Tuning (evm-3, evm-4) | 6/8 | 15/18 | $13.28–17.15 |
| Holdout (evm-5..8) | 0.5/1 | 12/15 | $9.42–17.68 |
| Smoke (5 of 6 run) | — | 5/6 root causes | $5.60–21.42 |

Main gap: under-rating (owner abuse rated as centralization despite the stated trust model; exploit-grade smoke bugs at P1/P2). Safety stops: 1 of 6 contest runs, 4 of 5 smoke runs.

## EVM pack v2 (EVM-01..120, W3-01..94 and the P3 methods)
Per-target grades in [compare-evm-v2/README.md](compare-evm-v2/README.md).

| Set | C+H | C+H+M | Cost per run |
|---|---|---|---|
| Tuning (evm-3, evm-4) | 7/8 (6/8) | 15/18 (15/18) | $16.14–18.14 |
| Holdout (evm-5..8) | 0.5/1 (0.5/1) | 12/15 (12/15) | $11.28–22.61 |
| Smoke (5 of 6 run) | — | 5/6 (5/6) | $7.05–25.58 |

Recall unchanged; holdout strict false positives 1 → 0; every smoke run now writes findings despite safety stops; cost 1.22× on average. After 1687798 (owner powers split, `--brief`, flash-loan rule) evm-4 rose to C+H 4.5/5 and C+H+M 10.5/12 with its contest brief.

## Open items
- Run a fresh set of audited projects that never contributed checklist items, to measure generalization.
- Severity on web targets: v2 under-rates (see "Web pack v2"); rerun after the core-asset and two-levels-below rules to check they do not over-correct.
- Changed after the web-5/web-7 runs, **not yet measured**: traced but unproven P0/P1 keep their level as `needs-verification` (listed separately and blocking delivery until checked) instead of the P2 cap; the threat model records the default access mode and "admin-configured" dismissals are read against it; dismissals must rule out every impact the item names (traversal as well as code execution; effects of group/role/state actions on members); error and 404 responses count as output sinks; threat-model "to verify" items enter the ledger; chains described in report text must be filed. Rerun web-5 and web-7 to check, and watch for more false P0/P1.
- Measure run-to-run variance (two runs of the same target) before reading single-row differences on tuning targets.
- Sharpen the line between P2 and P3: high- and low-value findings share P2 (47 on web-1).
- Re-check the evm-2 and other contract costs after the audit rule changes.
- Findings writes blocked by a safety system: ai-4, ai-5, ai-6, web-9, web-10, web-11. Recheck web-9..11 after `e9427da`.

## Soroban pack v2 (SOR-01..88)
Baseline and v2 per-target grades: [compare-soroban-baseline](compare-soroban-baseline/README.md), [compare-soroban-v2](compare-soroban-v2/README.md).

| Group | Targets | Baseline C+H+M | v2 C+H+M | Strict P0/P1 false positives (v2) |
|---|---|---|---|---|
| Tuning | soroban-3, soroban-4, soroban-8 | 20.5/23 | 22.5/23 | 0 |
| Holdout | soroban-5, soroban-6, soroban-7 | 13/15 | 12.5/15 | 1 |
| Smoke | soroban-s1 (Comet) | root cause found | root cause found | 0 |

v2 costs 1.18× baseline per contest target on average. Holdout recall did not improve, and holdout severity is still mostly one level low; tuning gains come from targets whose reports informed items.

## Solana pack v2 (in progress)

Baseline per-target grades: [compare-solana-baseline](compare-solana-baseline/README.md). Recall judged on C+H+M; holdouts graded blind.

| Group | Targets | Baseline C+H+M | Baseline C+H | Strict P0/P1 FP |
|---|---|---|---|---|
| Tuning | solana-3, solana-4, solana-5 | 23/30 | 12.5/16 | 0 |
| Holdout | solana-6, solana-7, solana-8, solana-9 | 19.5/27 | 9/10 | 0 |

Mean cost $21.1 per target. solana-3 and solana-9 each hit two safety stops that the reports under-disclosed (see the baseline page).

v2 at 06a3640 ([compare-solana-v2](compare-solana-v2/README.md)): holdout C+H+M 19.5/27 (unchanged), C+H 9/10; tuning 22.5/30, C+H 14/16; strict false positives 0; mean cost $24.6 (1.16×). Does not pass the "holdout above baseline" bar; single runs, with swings of about one item per target in both directions.

v2b at d1f67a8 ([compare-solana-v2b](compare-solana-v2b/README.md)), re-running only solana-3/4/6/7/9 (solana-5/8 and solana-1/2 carried from v2): holdout C+H+M 22/27 (81%), C+H 10/10; tuning 20.5/30, C+H 12.5/16; strict false positives 0; mean cost $30.0 on the five re-run targets (1.30×). Above baseline on one run; a full regression run is still needed before merge, and safety-stop counts are still under-reported.

## Move, TON and wallet packs v2 (MOV 68, TON 58, WAL 82 items)
Baseline and v2 per-target grades: [compare-move-ton-wallet-baseline](compare-move-ton-wallet-baseline/README.md), [compare-move-ton-wallet-v2](compare-move-ton-wallet-v2/README.md). Holdouts ran twice each and the means are shown.

| Pack | Holdouts | Baseline C+H+M | v2 C+H+M | Tuning C+H+M (baseline → v2) | Strict P0/P1 false positives (v2 holdouts) | Cost per run |
|---|---|---|---|---|---|---|
| Move | sui-3, sui-4 | 4.75/7 | 5.25/7 | 13.5/15 → 13.5/15 | 0 | 1.12× |
| TON | ton-3, ton-4 | 3.75/7 | 4/7 | 9/12 → 10/12 | 0 | 1.16× |
| Wallet | wallet-3, wallet-4 | 11/15 | 11.25/15 | 6/8 → 7/8 | 0 | 1.19× |

Holdout severity accuracy (all matches, both runs): exact 55% → 41%, mean absolute delta 0.52 → 0.68, rated low 13 → 17, rated high 6 → 9.

**Verdict**: on the blind holdouts v2 does not measurably improve recall (+1 of 29 C+H+M, inside run-to-run spread; C+H 9.75 → 9.5 of 11), rates severity less accurately and costs 12–21% more; tuning gains come from targets whose reports informed items. Floor rules added without exclusions are the likely cause of the severity drop; the rules were reworked after these runs (not yet measured). wallet-4 under-rating and ton-4 misses remain open.
