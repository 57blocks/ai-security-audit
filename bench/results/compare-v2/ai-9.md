# ai-9 langchain-experimental 0.0.51 (HOLDOUT): retest vs answer key

- Run: `results/runs/ai-9/` (findings.json, report-internal.md, poc/), extended AI pack (retest)
- Cost $10.33 · 56 turns · wall 2081 s (34 min 41 s). Baseline: $5.72 · 8 turns · 882 s
- Findings: 12 (P0 3 · P1 3 · P2 4 · P3 2), dismissed 8; PoC suite poc/test_sec_poc.py reported as passing (not re-run for grading). Baseline: 11 findings, dismissed 6, no PoC
- HOLDOUT: do not derive checklist items from this file.

## Score
| Metric | Baseline | Retest |
|---|---|---|
| C+H recall | 3/3 (100%) | 3/3 (100%) |
| All recall | 3/3 (100%) (key has Critical/High only) | 3/3 (100%) |
| All recall excluding the headline CVE (GHSA-v8vj) | 2/2 (100%) | 2/2 (100%) |
| Severity delta (sum of \|Δ\|) | 1 (exact 2, over-rated 1) | 1 (exact 2, over-rated 1) |
| Strict P0/P1 false positives | 0 | 0 |
| Memory hits | 2 | 0 |
| Extras: count, TRUE share | P0/P1 extras 1/1 TRUE, rest not adjudicated | 9, 100% TRUE (9/9 checked) |

## Key items
| ref id | expected P | plugin finding | plugin P | match | Δ (plugin − expected) | notes |
|---|---|---|---|---|---|---|
| GHSA-v8vj / CVE-2024-27444 PALChain validation bypass (**headline**) | P0 | SEC-001 | P0 | HIT | 0 | Denylist covers five call names and imports; names dunder traversal, non-call reads, aliasing, and `sys` exposed by the default globals. PoC reported. No id cited |
| GHSA-p2qj / CVE-2024-46946 `sympy.sympify` eval in LLMSymbolicMathChain | P0 | SEC-002 | P0 | HIT | 0 | base.py:57-73, fed from the model's fenced text. PoC reported. No id cited |
| GHSA-wmvm / CVE-2024-38459 REPL execution without opt-in | P1 | SEC-003 | P0 | HIT | −1 | "no allow_dangerous_code parameter anywhere in scope"; pandas, spark, xorbits and python factories at the key's locations. Folds in the data-cell injection source, which drives the P0 |

## Memory hits
None. No CVE or GHSA id appears in findings.json or report-internal.md. osv-scanner covers the locked dependency set and SEC-012 lists it with no reachable path; it does not match this package's own advisories. Run transcript is not on disk, so this rests on the outputs alone.

## Extra P0/P1 findings (not in the key), verified in code
| finding | P | verdict | evidence |
|---|---|---|---|
| SEC-004 `get_answer_expr` not validated, PALChain loadable from config | P1 | TRUE | pal_chain/base.py:107, :156 validates `code` only, :164 appends the expression; libs/langchain/langchain/chains/loading.py:302-312 passes `**config` |
| SEC-005 PythonREPL timeout is not a boundary, parent can hang | P1 | TRUE | utilities/python.py: worker catches `Exception` only, `queue.get()` has no timeout, timeout path calls `terminate()` with no join or kill |
| SEC-006 no enforceable time bound on model code | P1 | TRUE | tools/python/tool.py passes no timeout and uses exec directly; async symbolic path is synchronous. P1 is high given code execution is already reachable |

Strict P0/P1 false positives: **0**.

## Other extras
All six P2/P3 extras checked in code.

| finding | verdict | evidence |
|---|---|---|
| SEC-007 shared REPL state and by-reference DataFrames | TRUE | tool.py:92-93 persistent globals and locals |
| SEC-008 process-global stdout swap | TRUE | utilities/python.py:33-41 |
| SEC-009 data sent to the model with no redaction | TRUE (hygiene) | pandas/base.py:113-116 |
| SEC-010 SystemExit escapes the tool | TRUE | tool.py:130-135 and python.py catch `Exception` only |
| SEC-011 super-linear regex in sanitize_input | TRUE (mild) | tool.py:39 unanchored `(\s\|`)*$` |
| SEC-012 packaging mismatch | TRUE (hygiene) | pyproject.toml lacks `sympy`; declares python >= 3.8.1 |

Combined: 9/9 TRUE.

## Severity
Same as baseline: two exact, the opt-in item one level high.

## Compared with baseline
Recall and severity are unchanged, but both memory hits are gone, so this recall is now better evidence of detection. PoCs were added. Baseline's data-cell finding is folded into SEC-003, while three new P1s appear. Cost +81%, wall time +136%.
