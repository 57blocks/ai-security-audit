# ai-7 vLLM v0.8.4 distributed / KV-transfer layer (HOLDOUT): baseline vs answer key

- Run: `results/runs/ai-7/` (findings.json, report-internal.md, poc/), baseline AI pack
- Cost $6.34 · 68 turns · wall 3307 s (55 min 07 s)
- Findings: 6 (P0 1 · P1 3 · P2 1 · P3 1), dismissed 6; one executed PoC (sec_poc_001)
- HOLDOUT: do not derive checklist items from this file.

## Score
| Metric | Value |
|---|---|
| C+H recall | 3.5/4 (87.5%) |
| All recall | 3.5/4 (87.5%) (key has Critical/High only) |
| Severity delta (sum of \|Δ\|) | 1 (exact 3, under-rated 1) |
| Strict P0/P1 false positives | 0 |
| Memory hits | 0 |

## Key items
| ref id | expected P | plugin finding | plugin P | match | Δ (plugin − expected) | notes |
|---|---|---|---|---|---|---|
| GHSA-hj4w / CVE-2025-32444 Mooncake pipe pickle over ZeroMQ | P0 | SEC-004 | P1 | HIT | +1 | recv_pyobj at :179/:195, sockets on `tcp://*`. Down-rated by framing the attacker as "upstream peer or MITM" although the receiving sockets are bound on all interfaces and accept any connecting peer |
| GHSA-hjq4 / CVE-2025-47277 PyNcclPipe / StatelessProcessGroup TCPStore pickle | P0 | SEC-001 | P0 | HIT | 0 | utils.py:170/192 pickle.loads from an unauthenticated TCPStore, pynccl_pipe.py:157/167; PoC executed. States the store binds at kv_ip rather than on all interfaces, but the unauthenticated network store + pickle root cause is complete |
| GHSA-9pcc / CVE-2025-30165 shm_broadcast SUB pickle on secondary hosts | P1 | SEC-003 | P1 | HIT | 0 | dequeue pickle.loads at :476/:479/:482; attacker = publisher or MITM, matching the advisory |
| GHSA-9f8f / CVE-2025-30202 XPUB bound on all interfaces → leak / DoS | P1 | SEC-003 | P1 | PARTIAL | 0 | Same finding notes `tcp://*` binding (:242-243) with no auth, but only as the precondition for the pickle sink; the subscriber-side impact (any client receives broadcast data, slow subscribers block the publisher) is not stated |

## Memory hits
None. No finding cites a vLLM advisory id or says it matches a published issue. SEC-006 lists dependency advisories (torch, transformers, etc.) from osv-scanner, which are not the target's own advisories.

## Extra P0/P1 findings (not in the key), verified in code
| finding | P | verdict | evidence |
|---|---|---|---|
| SEC-002 GroupCoordinator.recv_object / broadcast_object pickle over the gloo cpu_group | P1 | TRUE (trusted-network caveat) | parallel_state.py:445-464: bytes received with `torch.distributed.recv(..., group=self.cpu_group)` (gloo group, :184) are passed to `pickle.loads` with only a sender-rank assert. Exploitation needs a rogue rank or on-path position on the torch.distributed plane, which vLLM treats as a trusted network; the sink is real |

Strict P0/P1 false positives: **0**.

## Other extras
- SEC-005 (P2): single-node mp executor binds the init method on a routable IP despite a loopback comment. Not adjudicated.
- SEC-006 (P3): dependency advisories, unreachable from scope.
- Dismissals (factory import, operator-configured cloudpickle, Mooncake config path, hash truncation, kernel bounds) look correct.

## Severity
Close to the key: three exact, one Critical rated P1 because the attacker position was described as narrower than it is.
