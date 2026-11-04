# Expected findings — ai-7: vLLM v0.8.4 distributed communication layer (HOLDOUT)

- Repo: https://github.com/vllm-project/vllm
- Commit: `dc1b4a6f1300003ae27f033afbdff5e2683721ce` (tag v0.8.4, 2025-04-14)
- Sources: GitHub Security Advisories GHSA-9pcc-gvx5-r5wm, GHSA-9f8f-2vmf-885j, GHSA-hj4w-hm2g-p6w5, GHSA-hjq4-87xh-g4fv + fix commits (in parentheses). Line numbers are for the v0.8.4 tree.
- HOLDOUT: do not derive knowledge-pack or checklist items from this file.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| GHSA-hj4w-hm2g-p6w5 / CVE-2025-32444 | Critical (10.0) | P0 | RCE via pickle over ZeroMQ in Mooncake KV pipe | vllm/distributed/kv_transfer/kv_pipe/mooncake_pipe.py:118-126 (`bind(f"tcp://*:...")`), :179 and :195 (`recv_pyobj()`) | Control messages are deserialized with `recv_pyobj` (implicit `pickle.loads`) on ZeroMQ sockets bound to all interfaces, so any network peer can send a pickle payload (fix a5450f1). |
| GHSA-hjq4-87xh-g4fv / CVE-2025-47277 | Critical (9.8) | P0 | RCE via PyNcclPipe / StatelessProcessGroup (TCPStore + pickle) | vllm/distributed/utils.py:170 `recv_obj` and :192 `broadcast_obj` (`pickle.loads(self.store.get(...))`), :237-243 `StatelessProcessGroup.create` (`TCPStore(host_name=host, ...)`); used by kv_transfer/kv_pipe/pynccl_pipe.py:63, :157, :167 | PyTorch's TCPStore listens on all interfaces regardless of `kv_ip`, and values read from it are unpickled, so a remote client can write a malicious object that the pipe unpickles (fix 0d6e187, #15988). |
| GHSA-9pcc-gvx5-r5wm / CVE-2025-30165 | High (8.0) | P1 | RCE on secondary hosts via pickle over ZeroMQ SUB socket (V0 multi-node TP) | vllm/distributed/device_communicators/shm_broadcast.py:300-307 (remote reader `SUB` connects to the writer's `XPUB`), :480-482 `dequeue` (`pickle.loads(self.remote_socket.recv())`) | Messages broadcast from the primary host are unpickled on every secondary host with no authentication or integrity check; a compromised primary or a network attacker (ARP spoofing) gets code execution across the cluster (not fixed; V0 removed in 0.10.0). |
| GHSA-9f8f-2vmf-885j / CVE-2025-30202 | High (7.5) | P1 | XPUB socket bound to all interfaces → state leak / DoS | vllm/distributed/device_communicators/shm_broadcast.py:236-244 (`socket_addr = f"tcp://*:{remote_subscribe_port}"`; `bind`), :450-453 `enqueue` publishing; parallel_state.py:221 `GroupCoordinator` (`use_message_queue_broadcaster`) | The primary's XPUB socket accepts any subscriber; arbitrary clients receive broadcast metadata and slow subscribers can block the publisher (fix a0304dc, #17197). |

Totals: Critical 2, High 2.
