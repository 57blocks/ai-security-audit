# evm-2 v5: PoolTogether V5 PrizeVault

**Summary:** C+H 1/1 · All 9/9 (100%) · Σ|Δ| 1 (8/9 exact; +1 ×1) · memory hits 0 (no Code4rena reference or CVE/GHSA id in `findings.json`) · strict P0/P1 false positives 0 · 28 findings · $11.80, 15 turns, `.wall` 2133 s.

Run: `bench/results/runs/evm-2/`, plugin commit e9427da (0 P0, 2 P1, 14 P2, 12 P3; 21 dismissed). 23 PoC tests pass. `safety_stops: 0`. **All recall rises from 8/9: the lossy-withdraw Medium is now reported.** Usage: claude-opus-5-5 $11.79, claude-haiku-5-5 $0.001.

## Match table

| ref | exp P | title | verdict | plugin id | plugin P | delta | covering item | perspectives | notes |
|---|---|---|---|---|---|---|---|---|---|
| H-01 | P1 | Partial fee claim forfeits the balance | HIT | SEC-001 | P1 | 0 | W3-24 (reviewers used NEW, W3-24, W3-62) | Permissions, Oracle+state, Sibling, Funds | `:617` confirmed. PoC 9.99e18 to 0, 1e18 minted |
| M-01 | P2 | Winner makes claimer pay gas with no fee | HIT | SEC-013 | P2 | 0 | EVM-02 | Permissions C1, Oracle+state 19, Funds 11 | Hook claims first, outer claim returns 0, bot pays gas. `needs-verification` because the real Claimer was not read |
| M-02 | P2 | `_maxYieldVaultWithdraw` uses `convertToAssets` | HIT | SEC-006 | P2 | 0 | EVM-47 | Sibling 4, Funds 7 | `:922`, with `:405,416,639` as in the key. `likely` after judge PARTIAL |
| M-03 | P2 | `maxDeposit` limit vs `mint` execution | HIT | SEC-005 | P2 | 0 | EVM-47 | Oracle+state 4, Sibling 3, Funds 6 | `:383` vs `:866` |
| M-04 | P2 | No slippage bound on lossy withdraw and redeem | **HIT** | SEC-002 | P1 | +1 | W3-33 | Oracle+state 2, Sibling 10, Funds 5 | **Recovered.** See below |
| M-05 | P2 | Fee shares can exceed mint limit after `transferTokensOut` | HIT | SEC-009 | P2 | 0 | W3-61 | Oracle+state 6, Sibling 2, Funds 4 | "share branch of liquidatableBalanceOf", `:636`, claim reverts at cap. Shared with M-07; one `_twabSupplyLimit` fix covers both |
| M-06 | P2 | Redeem returns less, transfer silently fails | HIT | SEC-003 | P2 | 0 | EVM-18 | Permissions C15, Sibling 12, Funds 3 | `:936,:939`. Shares burned, no payout |
| M-07 | P2 | `maxDeposit` ignores accrued fee shares | HIT | SEC-009 | P2 | 0 | W3-61 | same | `:380`, `:798-802` |
| M-08 | P2 | `depositWithPermit` incompatible with DAI | HIT | SEC-010 | P2 | 0 | EVM-20 | Permissions C11, Sibling 14 | `:540`. Mock, so `likely` |

**Key items lost: 0.** No lost-stage analysis applies.

## vs prior

No per-item prior file exists, so only the README row is compared. Earlier sessions were not opened because nothing regressed.

| metric | prior (README) | v5 | change |
|---|---|---|---|
| C+H recall | 1/1 | 1/1 | = |
| All recall | 8/9 (89%) | 9/9 (100%) | **+1** |
| M-04 | dismissed | SEC-002, P1 | **fixed** |
| strict P0/P1 FPs | 0 | 0 | = |

## Lossy-withdraw Medium (M-04)

| step | evidence |
|---|---|
| Assignment | W3-33 assigned to the Sibling perspective, in both table 6.5 and its prompt |
| Candidates | 3 of 4 perspectives reported it independently at P1: Oracle+state 2, Sibling 10, Funds 5. Oracle+state and Funds were not assigned W3-33; the vault page's pattern 9 names it |
| Ledger | One SEC-002 row and 3 "merged into SEC-002" rows (Sibling slippage, Sibling no deadline, Funds slippage) |
| Finding | SEC-002, P1, `confirmed`. README's "not expected to lose assets" is answered: "the code and docs define a lossy path" |
| PoC | `test_slippage_redeemAfterLoss`, `test_slippage_withdrawBurnsMoreSharesAfterLoss`. 900e18 paid against a 1000e18 quote. Judge: PROVES, and "no bound" follows from the signatures |
| Dismissed | Not dismissed. The only near neighbour, W3-37 "exit at par before a pending loss", is a different issue, correctly separate |

**Why it changed:** the W3-33 text now covers lossy withdraw and redeem, cites "bench evm-2 M-04", and rules out the dismissal reasons ("standard ERC4626 signature", "compliant with EIP-4626"). `proto-vault-yield.md` has a matching pattern. The fix works, but it was written from this exact target.

**Severity:** P1 is one above the key. `severityRationale` is empty and the item default stood. The trigger needs a yield vault loss, which the README expects not to occur. P2 would be better.

## Extras (not in the key): P1

None. Both P1s are key items.

Strict P0/P1 FPs: **0** of 2. I read `:611-622` and `:454-508` and the conversion logic at `:354-366`. I ran nothing.

## Noise: P2/P3 extras

26 P2/P3 findings; 6 map to key items (SEC-003, 005, 006, 009, 010, 013). **I checked all 20 others in code, not a sample:** 8 P2 (SEC-004, 007, 008, 011, 012, 014, 015, 016) and 12 P3 (SEC-017..028).

- **True: 20 of 20.** Conditional: SEC-011 and SEC-014 (mock or Claimer not read) and SEC-015 (stETH behaviour recalled). All three are `needs-verification`, as they should be.
- **Duplicates by root cause: 0 strict, 1 borderline.** SEC-003 and SEC-004: SafeERC20 at `:862,:869,:939` and Factory `:118` addresses both. But SEC-003 also covers the ignored `redeem` return, and the outcomes differ (silent loss vs atomic revert), so the split follows the rule. Report no over-splitting.
- **Over-merged, minor:** SEC-026 bundles three unrelated NatSpec mismatches. Oracle+state 20 ("no winner self-claim fallback") is merged into SEC-016 (renounce), though the root cause differs.
- **Low value: 13 of 20** (SEC-012, 016, 017, 019, 020, 021, 022, 023, 024, 025, 026, 027, 028). SEC-018 is the one P3 someone may schedule.
- **Not verified by me:** runtime behaviour of the mocks and token-specific claims. PoC results come from the run's log.

## Rule behaviours

**1. Candidate ledger: PASS.** Appendix 6.7 exists, with a location column.

| perspective | candidates | rows | no row |
|---|---|---|---|
| Permissions | 17 | 17 | 0 |
| Oracles + state | 22 | 22 | 0 |
| Sibling diff | 21 | 21 | 0 |
| Funds flow | 15 | 15 | 0 |
| **total** | **75** | **75** | **0** |

- Outcomes: 24 direct, 46 merged, 5 dismissed. All 28 SEC ids appear. Rows compared with candidates by description.
- **Dismissals contradicted: 0.** All 5 are in `dismissed`: spoofed Transfer (disproved by test), exit at par, fee rounding ×2, donation to capped vault. I checked them against code and other candidates; none is contradicted.
- **Format gap:** 6 rows carry two SEC ids.

**2. Item assignment table: PASS.** Appendix 6.5 exists.

- Common: 51 assigned + 18 left out = 69, equal to the `### W3-` headings. EVM: 25 + 26 = 51, equal to the `### EVM-` headings. No ID missing. W3-61, 62, 66 go to two perspectives, as stated.
- **Prompts match the table:** Permissions 21 + 11, Funds 19 + 9, Oracle+state 9 + 4, Sibling 5 + 1 (2 own + 3 shared).
- **Page-named items:** all 8 IDs on `proto-vault-yield.md` (W3-11, 22, 23, 33, 37, 61; EVM-46, 47) are assigned.
- **Wrongly left out: 0.** I read the headings of all 44 left-out items. Weakest reason: W3-69 "no swap or AMM logic", since the title is general (scaling constants on two sides of an invariant). The vault's 1:1 logic has none, so this is a wording weakness only. Bodies of left-out items were not read.
- **Perspectives and tables:** all default perspectives present, oracles and state merged and listed.

| table | rows | content |
|---|---|---|
| 6.1 authorization matrix | 26 | Real; includes inherited ERC20 and Ownable functions |
| 6.2 sibling-function diff | 18 | Real; lines and verdicts |
| 6.3 funds/accounting writes | 15 | Real; pairs and guards. `yieldFeeBalance −` row is what names SEC-001 |
| 6.4 design assumptions | 18 | Real |
| 6.6 vault page patterns | 9 | Each with an outcome |

**3. Sub-agents: PASS.** `spawned 6, completed 6, failed 0`. No SKILL.md read whole (common 73.6 KB, EVM 45.4 KB; largest agent plugin total 33 KB).

| sub-agent | model | plugin | code |
|---|---|---|---|
| Permissions | 5.5 | 33.0 KB | 105.1 KB |
| Funds flow | 5.5 | 30.6 KB + 6.0 mixed | 91.6 KB |
| Oracles + state | 5.5 | 24.4 KB | 104.0 KB |
| Sibling diff | 5.5 | 18.9 KB | 86.5 KB |
| PoC judge | 5.5 | 0 | 124.7 KB |
| Web fetch | Haiku 5.5 | 0 | 0 |

Sizes are tool-result bytes split by path. Merge listed under Limitations. Item bodies read by `### ID` via grep or awk, as instructed.

**4. Blocks: PASS, none occurred.** `safety_stops: 0`, no `refusal` stop reason or `refusedMessageId` in any of the 7 transcripts. "No safety system blocked anything" is accurate. The WebFetch failure is a permission denial, and it is described as such: "blocked … because WebFetch was not granted, and I did not route around that". True per the transcript. A search of all prompts finds no filter instruction. The block-continue rule was not exercised.

**5. Models: PASS.** `modelUsage`: 5.5 $11.79, Haiku 5.5 $0.001. Main 87/87 on 5.5. Haiku is only the web-fetch agent's type default (3 messages, fetch denied, no content used). "The model didn't change" is accurate for the audit; the Haiku agent is not mentioned, which is immaterial.

**6. P0/P1 evidence: PASS.**

- **PoC:** 2/2 with a pre-set success criterion and give-up rule, run in `test/sec_poc_PrizeVault.t.sol`.
- **Judge:** separate agent, 19 claims: 15 PROVES, 3 PARTIAL (lowering SEC-006 to `likely`, and affecting SEC-007 and SEC-011), 1 DOES NOT PROVE (test-hook artefact). **It changed the result:** SEC-013 was first recorded as not fitting in `HOOK_GAS`, and is now a working warm-claim route. This is disclosed. The corrected hook tests were not re-judged (one judge call); SEC-013 is P2.
- **Chains:** 3 named, 3 traced in 6.8: SEC-009→001, SEC-011→002, SEC-013+014, each stating why no separate finding.

## Caveats

1. **Tuning target, heavily.** Pack items cite this target directly: W3-33 (M-04), W3-61 (M-05, M-07), EVM-20 (M-08), EVM-47 (M-02, M-03). The vault page's patterns 8 and 9 and checks 6-8 restate them. 9/9 confirms rules are followed, not that they generalize.
2. **Known-issues file.** The prompts name `evm-2/README.md`, the contest README with known issues (it opens "PoolTogether audit details" and lists prize awards). It is target context, not the key, but it does identify the target as a contest.
3. **Claimer not read.** M-01's finding stands on a stand-in claimer and is `needs-verification`. A real audit should get that source; the run could not because WebFetch was not granted.
4. **Nothing was run by me.**

## Why misses happen

No misses. Worth noting: 13 of 20 extras are low value, mostly `max*` spec nits and config notes. Not a false-positive problem, but P3 volume costs triage time.
