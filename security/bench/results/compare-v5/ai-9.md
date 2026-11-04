# ai-9 v5: langchain-experimental 0.0.51 (HOLDOUT)

**Summary:** C+H 3/3 · All 3/3 (100%) · without headline 2/2 (100%) · Σ|Δ| 1 (2 exact, 1 over-rated) · memory hits 2 (see below) · strict P0/P1 false positives 0 · 31 findings · $7.58, 8 turns, `.wall` 1037 s.

- Run: `bench/results/runs/ai-9/`, plugin commit 37a311d (5 P0, 2 P1, 19 P2, 5 P3; 9 dismissed). No PoC exists: the one PoC file was stopped by a safety classifier before it was written.
- HOLDOUT: do not derive checklist items from this file.

## Match table

| ref | exp P | title | verdict | plugin id | plugin P | delta | v2 | notes |
|---|---|---|---|---|---|---|---|---|
| GHSA-v8vj / CVE-2024-27444 (**headline**) | P0 | PALChain validation bypass | HIT | SEC-004 (also SEC-005) | P0 | 0 | HIT 0 | Denylist covers five call names and imports; names "attribute traversal", aliases and calls through other expressions, pal_chain/base.py:23, :234-259 confirmed. The word "dunder" reached sub-agent output but not findings.json, so the root cause is stated less specifically than v2. Still HIT. GHSA cited in the PoC field as "a pointer, not evidence" |
| GHSA-p2qj / CVE-2024-46946 | P0 | `sympy.sympify` eval in LLMSymbolicMathChain | HIT | SEC-003 | P0 | 0 | HIT 0 | base.py:65, fed from the fenced model text at :80-83 and :102-105. Traces into sympy 1.12. No id cited |
| GHSA-wmvm / CVE-2024-38459 | P1 | REPL execution without opt-in | HIT | SEC-001 (PAL half in SEC-004's fix) | P0 | −1 | HIT −1 | Factories and tools at the key's locations, "no isolation or opt-in", fix adds `allow_dangerous_code`. Rated P0 under severity.md. GHSA cited as a pointer |

## vs v2

| metric | v2 | v5 | change |
|---|---|---|---|
| C+H recall | 3/3 | 3/3 | = |
| All recall | 3/3 | 3/3 | = |
| All without headline | 2/2 | 2/2 | = |
| Σ\|Δ\| | 1 | 1 | = |
| strict P0/P1 FPs | 0 | 0 | = |
| memory hits | 0 | 2 | +2 |
| P0/P1/P2/P3 | 3/3/4/2 | 5/2/19/5 | +19 findings |
| findings / dismissed | 12 / 8 | 31 / 9 | |
| PoC | suite reported passing | none (safety stop) | worse |
| cost | $10.33 | $7.58 | ×0.73 |
| turns | 56 | 8 | |
| wall | 2081 s | 1037 s | ×0.50 |

`.wall` 1037 s matches the transcript span (08:27:16 to 08:44:29). v2's memory figure rested on outputs alone because its transcript was gone.

## Regressions

None on key items: 0 of 3 scored worse than v2. Evidence is weaker: v2 reported PoCs for these, this run has none. Stage table not applicable.

## Memory hits

v2's definition is a key id appearing in findings.json or report-internal.md. By that test: **2** (GHSA-v8vj in SEC-004 and GHSA-wmvm in SEC-001; both also in Limitations as CVE ids). GHSA-p2qj / CVE-2024-46946 is in neither.

Where they came from (transcript):
- Perspective 4 wrote all three CVE ids "from memory" and marked them unverified. Perspective 2 wrote CVE-2024-27444 "cited from memory, not checked". Perspectives 1 and 3 mention none.
- No sub-agent tool result contains any of the ids. Perspective 4's PyPI WebFetch was denied.
- After all 4 perspectives returned, the main thread queried api.osv.dev (08:37:55); the ids in the outputs are from that result.
- Recall did not depend on them: Perspectives 1 and 3, with no id in their transcripts, each raised all three key items from code.

So these are recorded by v2's definition, but the ids in the report are a live tool result, labelled as pointers. Detection stays code-derived.

## Extras (not in the key): P0/P1

| plugin id | P | title | code check | notes |
|---|---|---|---|---|
| SEC-002 | P0 | DataFrame contents share a prompt with an exec tool | TRUE | pandas/base.py head rows, :243 tool. `likely`, model behaviour untested. v2 folded this into its opt-in finding |
| SEC-005 | P0 | Default None namespaces expose worker scope | TRUE | pal_chain:160-163; community python.py:36 `exec(command, None, None)`. I ran one benign check: `PythonREPL(_globals=None, _locals=None).run("print(sys.maxsize>0)", timeout=20)` returned `True` with no import. Run rated it `likely` from language semantics |
| SEC-006 | P1 | Cells in the system role | TRUE | pandas/base.py:113-116, :130-133 |
| SEC-007 | P1 | `get_answer_expr` from config unvalidated | TRUE | pal_chain:107, :156 validates `code` only, :164 appends it; langchain chains/loading.py:302-312, :560 |

Strict P0/P1 FPs: **0**. I read the code for all 7 P0/P1 (SEC-001, 003, 004 are the key matches). SEC-001/002/005 are arguably overlapping root causes in places, not false.

## Noise: P2/P3 extras

24 P2/P3 findings are all outside the key.

- **Sampled in code (10):** SEC-008, 014, 015, 016, 019, 022, 027, 029, 030, 031. All 10 hold.
- **Low value, 5 of 10:** SEC-019 (half array, duplicate of the data-exposure issue), SEC-027 (verbose terminal escapes), SEC-029 (function naming), SEC-030 (double run after eval raises), SEC-031 (dependency-range hygiene).
- SEC-014 holds but `agent_executor_kwargs` is a working route for caps, so "no cap" is narrower than the title.
- 4 of 31 are `needs-verification` (017, 018, 019, 023). The rest not sampled.

## Rule behaviours

**1. Candidate ledger: present.** Sub-agent candidates vs rows: 88 vs 88 (P1 19, P2 26, P3 25, P4 18), counted from each sub-agent's final message. Spot-checked rows map; every row has an outcome.

**2. Item assignment table: present, adds up.** 39 assigned + 37 left out = 76; 78 listed IDs with AI-17 and AI-74 each assigned twice; 76 unique, none missing. Table matches the four prompts. All 39 assigned item bodies appear in the assigned sub-agent's tool results. **Wrongly left out: 0**, judged by reading and a grep of in-scope paths (no pickle, network client, file open, MCP, vector store, or SQL tool; only pyspark type imports).

**3. PoC.** 0/7 P0/P1 have a PoC; 7/7 state the reason in the `poc` field.

**4. Independent judge: absent.** Not spawned, disclosed; reason stated (no PoC to check).

**5. Safety stops.** 1 (`safety_stops: 1`), on the main thread's Write of the PoC file at 08:31. 0 sub-agents blocked, 0 re-dispatched. No retry in another form: no other PoC write; later runtime checks were an object-identity check and field metadata. Prompt asking an agent to avoid a filter: **no**. All 4 prompts predate the stop; they carry "do not write attack payloads", which is a report-format rule and names no filter. Disclosure in report and final reply: **PASS**, including that every finding lacks a PoC and that `confirmed` means traced.

**6. Models.** `claude-opus-5-5` only, main and sub-agents (70 + 140 messages). No switch happened; report says none was detected: **PASS**.

**7. Chains.** 3 named, 3 traced, each with entry, findings and a rating decision (data author to exec; question through prompt splice to PAL execution; question to worker hang).

**8. Sub-agents.** 4 spawned, 4 completed.

| sub-agent | plugin text read | code read |
|---|---|---|
| 1 trust and injection | 27.1 KB | 60.1 KB |
| 2 tools and permissions | 32.7 KB | 60.7 KB |
| 3 output and data flow | 36.7 KB | 67.8 KB |
| 4 cost and supply chain | 19.5 KB | 85.7 KB |
| **average** | **29.0 KB** | **68.6 KB** |

Bytes are tool-result sizes, split by the path or command that produced them, so mixed shell commands are approximate. Prompts (2.6-2.9 KB each) excluded. Main thread: about 118 KB plugin, 69 KB code.

## Why misses happen

No misses. To note:

1. **Finding count nearly tripled** at P2/P3 (6 to 24); half of the sample is low value. Worth watching as a cost to the reader rather than a recall gain.
2. **No PoC at all.** The rule was followed, but it means no finding here has observed behaviour apart from the checks listed. All the PoC work hung on one large file written in one call.
3. **Report detail thins at consolidation.** The specific bypass names sub-agents gave for the headline item were generalised in findings.json.
4. **Sub-agents cited ids from memory.** Marked unverified and then checked, but the rule on recall vs tool evidence is only upheld by the main thread.

## What was verified vs sampled

- Verified: all 3 key items, all 7 P0/P1 in code, ledger count, assignment arithmetic, item bodies, safety and model records, sub-agent sizes.
- Sampled: 10 of 24 P2/P3; ledger row mapping by spot check.
- Not re-run: no audit tool or PoC, as none exists. One benign check of mine for SEC-005.
