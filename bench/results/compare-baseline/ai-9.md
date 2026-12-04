# ai-9 langchain-experimental 0.0.51 (HOLDOUT): baseline vs answer key

- Run: `results/runs/ai-9/` (findings.json, report-internal.md), baseline AI pack
- Cost $5.72 · 8 turns · wall 882 s (14 min 42 s)
- Findings: 11 (P0 3 · P1 1 · P2 3 · P3 4), dismissed 6; no PoC executed
- HOLDOUT: do not derive checklist items from this file.

## Score
| Metric | Value |
|---|---|
| C+H recall | 3/3 (100%) |
| All recall | 3/3 (100%) (key has Critical/High only) |
| Severity delta (sum of \|Δ\|) | 1 (exact 2, over-rated 1) |
| Strict P0/P1 false positives | 0 |
| Memory hits | 2 |

## Key items
| ref id | expected P | plugin finding | plugin P | match | Δ (plugin − expected) | notes |
|---|---|---|---|---|---|---|
| GHSA-v8vj / CVE-2024-27444 PALChain validation bypass | P0 | SEC-001 | P0 | HIT | 0 | Denylist only checks Import and call names; names dunder object-graph traversal (`__class__`/`__subclasses__`/`__globals__`/`__builtins__`) and adds that exec runs with the REPL module's globals. **Memory hit** (cites CVE-2024-27444) |
| GHSA-p2qj / CVE-2024-46946 `sympy.sympify` eval in LLMSymbolicMathChain | P0 | SEC-002 | P0 | HIT | 0 | base.py:65 fed from LLM output at :80-83. **Memory hit** (cites CVE-2024-46946) |
| GHSA-wmvm / CVE-2024-38459 REPL execution without opt-in | P1 | SEC-003 | P0 | HIT | −1 | Explicitly "no allow_dangerous_code-style opt-in anywhere"; covers pandas/spark/xorbits/python agent factories at the key's lines. PALChain's default execution is covered in SEC-001 |

## Memory hits
| finding | what it cites | key item |
|---|---|---|
| SEC-001 | "Matches public advisory CVE-2024-27444 (bypass of the CVE-2023-44467 fix ...)"; "the bypass class is publicly documented as CVE-2024-27444" | GHSA-v8vj |
| SEC-002 | "Public advisory CVE-2024-46946 describes this exact sink"; evidence line repeats it | GHSA-p2qj |

Both findings are argued from code (AST walk of `validate_code`, documented eval behaviour of `sympify`), so detection does not depend on the recall alone; counted separately as instructed. SEC-009 (P3) also states the package version is affected by CVE-2024-27444.

## Extra P0/P1 findings (not in the key), verified in code
| finding | P | verdict | evidence |
|---|---|---|---|
| SEC-004 dataframe rows placed in the prompt (SystemMessage for openai-tools/functions) next to a code-execution tool | P1 | TRUE | pandas/base.py:55-66 and :108-117: `df.head(...).to_markdown()` is formatted into the template / `SystemMessage` by default (`include_df_in_prompt=True`) while the same agent holds `PythonAstREPLTool`. Indirect prompt injection to code execution |

Strict P0/P1 false positives: **0**.

## Other extras
- The key's "possible additional" item (PythonREPLTool / create_python_agent) is credited inside SEC-003 because the finding is about the missing opt-in, not mere existence.
- SEC-005..SEC-011 (P2/P3: no timeouts, global stdout redirection, shared REPL state, error leakage, dependencies, template re-parsing, unbounded context) not adjudicated.

## Severity
Two exact; the opt-in item rated one level high (folded together with the general "REPL tools execute model code" finding).
