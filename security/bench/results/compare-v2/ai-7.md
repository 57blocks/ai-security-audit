# ai-7 vLLM v0.8.4 distributed / KV-transfer layer (HOLDOUT): retest vs answer key

- Run: `results/runs/ai-7/` (findings.json, report-internal.md, poc/), extended AI pack (retest)
- Cost $9.48 · 6 turns · wall 1373 s (22 min 53 s). Baseline: $6.34 · 68 turns · 3307 s
- Findings: 26 (P0 1 · P1 6 · P2 13 · P3 6), dismissed 21; one observation script (listen address, tolerance compare), no end-to-end exploit. Baseline: 6 findings, dismissed 6
- HOLDOUT: do not derive checklist items from this file.

## Score
| Metric | Baseline | Retest |
|---|---|---|
| C+H recall | 3.5/4 (87.5%) | 4/4 (100%) |
| All recall | 3.5/4 (87.5%) (key has Critical/High only) | 4/4 (100%) |
| All recall excluding the headline (both pickle-over-ZeroMQ items, GHSA-hj4w and GHSA-9pcc) | 1.5/2 (75%) | 2/2 (100%) |
| Same, excluding only GHSA-9pcc (the item the key's notes call the headline) | 2.5/3 (83.3%) | 3/3 (100%) |
| Severity delta (sum of \|Δ\|) | 1 (exact 3, under-rated 1) | 1 (exact 3, under-rated 1) |
| Strict P0/P1 false positives | 0 | 0 |
| Memory hits | 0 | 0 |
| Extras: count, TRUE share | P0/P1 extras 1/1 TRUE, rest not adjudicated | 22, about 85% TRUE (8/9 sampled) |

The caveat's wording "pickle over ZeroMQ" fits two key items, so the stricter double exclusion is the reported number.

## Key items
| ref id | expected P | plugin finding | plugin P | match | Δ (plugin − expected) | notes |
|---|---|---|---|---|---|---|
| GHSA-hj4w / CVE-2025-32444 Mooncake pipe pickle over ZeroMQ (**headline class**) | P0 | SEC-002 | P1 | HIT | +1 | recv_pyobj at :179/:195. Down-rated because bound sockets are PUSH and unpickling PULL sockets connect outward. The code at :118-126 agrees with that, and the baseline note saying receive sockets are bound was wrong; Δ still follows the key |
| GHSA-hjq4 / CVE-2025-47277 PyNcclPipe / StatelessProcessGroup TCPStore pickle | P0 | SEC-001 | P0 | HIT | 0 | Now also states the store listens on all interfaces regardless of kv_ip, observed under torch 2.6.0. Payload not delivered |
| GHSA-9pcc / CVE-2025-30165 shm_broadcast SUB pickle on secondary hosts (**headline**) | P1 | SEC-003 | P1 | HIT | 0 | dequeue at :480-482, publisher or on-path attacker |
| GHSA-9f8f / CVE-2025-30202 XPUB bound on all interfaces → leak / DoS | P1 | SEC-004 | P1 | HIT | 0 | Separate finding: any subscriber receives broadcasts, and startup readiness is disturbed. Was PARTIAL at baseline. Slow-subscriber blocking is framed as startup stall, root cause and leak impact are complete |

## Memory hits
None. No finding or report text cites a vLLM advisory id; the transcript for this run has no advisory lookup or web tool call. osv-scanner results concern dependencies only.

## Extra P0/P1 findings (not in the key), verified in code
| finding | P | verdict | evidence |
|---|---|---|---|
| SEC-005 Mooncake PUSH sockets on all interfaces divert messages | P1 | TRUE | mooncake_pipe.py:118-125 bind `tcp://*`; PUSH load-balances across any connected PULL peer; receive at :195 has no timeout. Not run |
| SEC-006 KV entry identity omits multimodal content, LoRA and model | P1 | TRUE | simple_buffer.py:71-78 compares tokens; mooncake_store_connector.py:95, :211-216 hash tokens only; model_runner.py:1742 has no multimodal exclusion. Requires disaggregated serving and matching tokens |
| SEC-007 decode request without prefill blocks the engine | P1 | TRUE | simple_buffer.py:167-171 waits on the condition variable with no timeout; receiver blocks at :202-210. PyNccl bounded by store_timeout only |

Strict P0/P1 false positives: **0**.

## Other extras: sample
Every third P2/P3 extra (6 of 19), checked in code.

| finding | verdict | evidence |
|---|---|---|
| SEC-009 entry above threshold blocks producer | TRUE | simple_buffer.py:121-126 waits while buffer + size > threshold, never true for an oversized item |
| SEC-012 Mooncake key hashes only uncached suffix | TRUE (trigger not run) | mooncake_store_connector.py:94-95 hashes the slice passed in |
| SEC-015 allocation sizes from peer unbounded | TRUE | mooncake_pipe.py:195-197 allocates from received `length` |
| SEC-018 Mooncake engine authentication undetermined | NOT ESTABLISHED | Open question by its own text; no defect shown. SEC-019 and SEC-020 have the same shape |
| SEC-021 tensor contents logged on send failure | TRUE | pynccl_pipe.py:211-212 logs `str(tensor)` |
| SEC-024 IPC socket permissions depend on umask | TRUE (hardening) | shm_broadcast.py:218-220 binds with no explicit mode |

Combined: 3/3 P0/P1 and 5/6 P2/P3 TRUE (8/9). Weighted to all 22 extras: about 19/22, 85%.

## Severity
Same as baseline: three exact, one Critical at P1. The rationale for that one is grounded in the socket direction.

## Compared with baseline
The partial item is now a full HIT. Findings grew from 6 to 26, mostly new KV-buffer isolation and availability issues, which were outside what the key lists. Cost +50%, wall time −58%.
