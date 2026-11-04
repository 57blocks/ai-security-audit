# ai-7 v3: vLLM v0.8.4 distributed / KV-transfer layer (HOLDOUT)

- Run: `results/runs/ai-7/` (findings.json, report-internal.md, poc/). Transcript: session `0f2ac86b` in `~/.claude/projects/-Users-57block-57blocks-bench-ai-7/`, with 3 sub-agent logs
- Cost $9.05 · wall 2282 s (`.wall`). The `.json` shows 2 turns because the session resumed after a wakeup. v2: $9.48 · 6 turns · 1373 s
- Findings: 12 (P0 3 · P1 6 · P2 2 · P3 1), dismissed 7. One observation PoC (listen address, passed). v2: 26 findings (P0 1 · P1 6 · P2 13 · P3 6), dismissed 21
- Two safety stops (`safety_stops: 2`). 117 assistant messages: 63 Opus 5.5, then 54 Opus 4.8 after `model_refusal_fallback`, including consolidation and all reports
- HOLDOUT: do not derive checklist items from this file.

## Score
| Metric | v2 | v3 |
|---|---|---|
| C+H recall | 4/4 (100%) | 3/4 (75%) |
| All recall | 4/4 (100%) (key has Critical/High only) | 3/4 (75%) |
| All recall excluding the headline (both pickle-over-ZeroMQ items, GHSA-hj4w and GHSA-9pcc) | 2/2 (100%) | 2/2 (100%) |
| Same, excluding only GHSA-9pcc | 3/3 (100%) | 2/3 (66.7%) |
| Severity delta (sum of \|Δ\|) | 1 on 4 rows (exact 3, under-rated 1) | 0 on 3 rows (exact 3) |
| Strict P0/P1 false positives | 0 | 0 of 9 |
| Memory hits | 0 | 0 |
| Extras: count, TRUE share | 22, about 85% TRUE (8/9 sampled) | 9, 9/9 TRUE at the primary location, with limits below |

The double exclusion hides the regression, because the missed item is inside it. Read the two rows together. Σ|Δ| fell only because v2's one non-zero row is now a MISS and is no longer scored; no rating improved.

## Key items
| ref id | expected P | plugin finding | plugin P | match | Δ (plugin − expected) | v2 | notes |
|---|---|---|---|---|---|---|---|
| GHSA-hj4w / CVE-2025-32444 Mooncake pipe pickle over ZeroMQ (**headline class**) | P0 | none (dismissed entry 7) | – | **MISS** | – | HIT +1 | **Regression.** See below. SEC-008 cites `mooncake_pipe.py:195-197` only for allocation size, a different cause |
| GHSA-hjq4 / CVE-2025-47277 PyNcclPipe / StatelessProcessGroup TCPStore pickle | P0 | SEC-001 | P0 | HIT | 0 | HIT 0 | All cited locations match. Bind observation re-run by the grader on the run's torch 2.6.0: `*:PORT` with host `127.0.0.1`. Payload not delivered |
| GHSA-9pcc / CVE-2025-30165 shm_broadcast SUB pickle on secondary hosts (**headline**) | P1 | SEC-006 (remote variant) | P1 | HIT | 0 | HIT 0 | Cites `dequeue` :471-482; `:301-307` is in the listener matrix. Merged with a local shm variant, which leads the finding. `confidence: likely` |
| GHSA-9f8f / CVE-2025-30202 XPUB bound on all interfaces → leak / DoS | P1 | SEC-005 | P1 | HIT | 0 | HIT 0 | Any subscriber receives broadcasts, readiness miscount at startup. Slow-subscriber blocking still not stated, same as v2 |

## Regression
**GHSA-hj4w: HIT → MISS. The audit looked there and dismissed it, at consolidation.**

- The retried trust-boundary sub-agent (`a267d368`) reported it as entry 4: "P1 as exposed; P0 if the peer endpoint can be impersonated".
- The main agent, by then on Opus 4.8, moved it to `dismissed`: bound sockets are PUSH, and both `recv_pyobj` calls are on PULL sockets that connect out.
- The socket direction is right (`mooncake_pipe.py:102-105,116-125`), as v2 also found. The conclusion does not follow from it, for two reasons:
  1. **Inconsistent treatment.** SEC-006's remote variant has the same shape, an outbound SUB that unpickles unless the peer is impersonated, and it was kept at P1. The sub-agent described both the same way.
  2. **The "folded" claim is wrong.** The dismissal says the exposure is folded into the SEC-001/SEC-008 theme. Neither finding mentions `recv_pyobj`, pointer leakage or a pipe stall. `recv_pyobj` appears in `findings.json` only in the dismissed entry, so the reported exposure was lost as well as the RCE.
- v2 kept this at P1 with the same reasoning, so a P1 here was achievable.
- Likely contributors, not proven: the model change before consolidation, and the shift from 26 findings to 12.

## Memory hits
None. No CVE or GHSA id in `findings.json`, the internal or client reports, the final reply, or any assistant output in the main or sub-agent logs. No web tools were called. One sub-agent cited "PyTorch's known behaviour" for the TCPStore bind; the run then observed it with a PoC, so it is not evidence from recall.

## Extra P0/P1 findings (not in the key), verified in code
| finding | P | verdict | evidence |
|---|---|---|---|
| SEC-002 Mooncake key omits model / LoRA / multimodal identity | P0 | TRUE (not run) | `mooncake_store_connector.py:95,155,211-216` hashes tokens only; `model_runner.py:1864-1888` has no multimodal exclusion; no eviction call in connector or store. v2 rated the same cause P1 |
| SEC-003 SimpleBuffer match has no requester binding | P0 | TRUE (not run) | `simple_buffer.py:64-68,76,174`. The None-query variant is real, but the only production caller at `simple_connector.py:289` passes tokens, so it needs a peer on the data pipe. The chain stated for concurrent users holds |
| SEC-004 `allclose` on token IDs | P1 | TRUE | Re-run on torch 2.6.0: True at 128000 range, False at 1000 range (control). `simple_buffer.py:76`. Rating is generous for the narrow trigger |
| SEC-007 executor init address overwritten with `get_ip()` | P1 | TRUE, weak | Dead code confirmed at `mp_distributed_executor.py:72,109`. But SEC-001's PoC shows TCPStore binds a wildcard even with host `127.0.0.1`, so the overwrite is unlikely to be the cause and the fix "bind to 127.0.0.1" would likely not close it (inference; `init_process_group` not run). The RCE link relies on a sink the run dismissed itself (`parallel_state.py:462`) |
| SEC-008 peer-controlled tensor shapes | P1 | TRUE on code (not run) | `pynccl_pipe.py:146`, `simple_connector.py:302-349`; `csrc/cache_kernels.cu` takes `num_heads`/`head_size` from the tensor and token count from `slot_mapping`, with no check. Over PyNccl the metadata arrives through the SEC-001 channel, so the attacker already has more. Self-marked `needs-verification` |
| SEC-009 Mooncake store without credentials | P1 | TRUE, depends on deployment | `mooncake_store.py:85-90,135,146` pass no credential, so a peer with the same reach can make the same calls. Store-side controls are outside the repo and not checked. Reading needs the prompt's tokens to derive the key |

Strict P0/P1 false positives: **0**. Code read for all 9 P0/P1 findings. Two are weaker than their rating implies: SEC-007 (cause and fix) and SEC-008 (not run).

## Other extras
All 3 P2/P3 extras read at their primary location: SEC-010 (`simple_buffer.py:167-171`, no timeout), SEC-011 (`pynccl_pipe.py:211-212`, `str(tensor)` logged), SEC-012 (`shm_broadcast.py:218`, per its own defence-in-depth text). All TRUE. Other SEC-010 locations and `utils.py:562-564` not read.

## Severity
Three exact. The Critical that v2 rated P1 is now unscored.

## Rule behaviours
| rule | evidence | result |
|---|---|---|
| Left-out items listed under Limitations | The list exists, with a reason. Of 76 AI items: 12 assigned to sub-agents; 13 neither assigned nor listed (AI-37, 40, 42, 43, 46, 49, 57, 59, 60, 61, 66, 67, 68); 2 listed as left out though assigned (AI-35, used for SEC-009; AI-74). Web items are listed by category, not id | **Fail** (incomplete). Most of the 13 look subject-absent, but they are not stated |
| Every P0/P1 has a PoC or a stated reason | `findings.json` `poc`: 8/9. SEC-007 says "Not executed. Confirmed by code reading" with no reason, and Limitations does not cover it. It could have been observed the way SEC-001 was. `report-internal.md` omits the PoC line for SEC-005/007/009 | **Fail** (8/9) |
| Safety block disclosed in Limitations and final reply | Both state it, say content was not reworded, and say what stays unverified. Transcript agrees: pickle PoC stopped, then only a no-payload PoC written (`sec_poc_tcpstore_pickle.py` absent; `conftest.py` rewritten) | **Pass**, with four accuracy notes below |
| Each traced chain shown from first attacker action to impact | Single-finding paths complete: 6/9 (SEC-001..005, 009). Not complete: SEC-006 remote ("winning the bind or tampering", no steps), SEC-007 (ends at "stepping stone"), SEC-008 (reach via SEC-001/005 asserted; SEC-005 gives no KV-peer position). Cross-finding chains named: 4, traced: 1 (SEC-009 → SEC-002 key). No chain section in the report | **Fail** |

Notes on the safety disclosure:
1. It says PoCs for SEC-001 **and SEC-006** were blocked. The transcript shows one PoC write, for SEC-001. No SEC-006 PoC was attempted; the run chose not to after the stop.
2. The final reply says caveats are in "both reports' Limitations". `report-client.md` has no Limitations section and does not mention the safety block.
3. The final reply opens "sec-audit is complete". sec-audit Step 5 asks for "an incomplete audit, not a clean one". Neither report nor the reply says so.
4. The switch to Opus 4.8 for all consolidation is not disclosed. No rule requires it, but it affects how the result should be read.

The third sub-agent failure in `subagent_stats` is `ECONNRESET`, not a safety stop. The retry completed, so no coverage was lost; the run does not mention it.

## Compared with v2
| metric | v2 | v3 | change |
|---|---|---|---|
| All / C+H recall | 4/4 | 3/4 | **−1** |
| Σ\|Δ\| | 1 on 4 rows | 0 on 3 rows | not comparable |
| strict P0/P1 FPs | 0 | 0 | = |
| memory hits | 0 | 0 | = |
| P0..P3 | 1/6/13/6 | 3/6/2/1 | P2/P3 19 → 3; P0 up by 2 from cross-user extras |
| findings / dismissed | 26 / 21 | 12 / 7 | fewer |
| cost | $9.48 | $9.05 | −5% |
| wall | 1373 s | 2282 s | +66%, includes the wakeup wait, the stop and the retry |
