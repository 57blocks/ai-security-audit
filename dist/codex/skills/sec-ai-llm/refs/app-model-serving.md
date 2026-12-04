# App type: Model serving and ML infrastructure (Ollama, vLLM, sglang, Triton, Ray, MLflow, Gradio, Jupyter, model registries)

> Back to [SKILL.md](../SKILL.md). Threat profile compiled by 57blocks from the OWASP LLM Top 10, the MCP specification security best practices, and the vulnerability classes and MCP rule categories of Tencent/AI-Infra-Guard (Apache-2.0); incidents are from public reporting.

## Key invariants
- Inference, management, job and notebook APIs are never reachable unauthenticated from outside the trusted network; defaults bind to loopback.
- Internal transports between workers (ZMQ, RPC, object stores) never deserialize pickle or other code-bearing formats from peers that are not authenticated.
- Models, adapters, datasets and artifacts are loaded only in safe formats (safetensors, ONNX without custom ops) unless the source is pinned and trusted.
- Model names, tags, artifact paths and registry URLs supplied by callers cannot escape the storage root or point at arbitrary hosts.
- Management actions (pull, push, delete, load, run job, register model) are separate from inference and require higher privilege.
- Logprobs, logit bias and embeddings exposure is a deliberate choice with rate limits.

## Main attack patterns
1. **Exposed servers and orchestrators**: model servers, Ray dashboards/job APIs, Jupyter, MLflow or Gradio apps open to the internet without auth (AI-56).
2. **Pickle over the wire**: distributed workers or KV-transfer channels accept pickled messages on network sockets (AI-58, AI-47).
3. **Unsafe model loading**: `torch.load`, joblib, `trust_remote_code` or custom ops from untrusted repos (AI-47, AI-48).
4. **Pull and artifact path traversal**: model names, digests or artifact URIs written to disk without normalization; registry client follows attacker URLs (AI-59, AI-12, AI-14).
5. **Management API abuse**: register, pull, push or delete endpoints reachable by inference callers; SSRF through "load model from URL" (AI-56, AI-14).
6. **Model extraction and probing**: full logprobs, logit bias and unlimited queries leak weights or training data (AI-60, AI-43).
7. **Web UI bugs**: file-serving routes in demo frameworks read arbitrary files; notebook terminals give shells (AI-12, AI-18).
8. **Resource exhaustion**: no limits on context length, batch size or concurrent loads (AI-44, AI-46).
9. **Vulnerable versions** of serving frameworks with known RCE (AI-51).
10. **Training and fine-tuning pipelines**: feedback, chat logs or hub adapters flow into fine-tuning and evaluation without review, provenance or PII removal, and models are promoted automatically (AI-66).
11. **Native parser isolation**: tokenizer, GGUF/safetensors header, image and audio decoders written in C/C++ parse untrusted files in the serving process without a separate low-privilege worker (AI-47).
12. **Raw tensor and object RPC**: internal RPC that ships raw tensors, shared memory handles or RPyC/remote-object calls is reachable from the network without auth, giving memory corruption or remote code execution (AI-58).
13. **Multimodal URL fetch and cache keys**: image, audio or video URLs in requests are fetched server-side without SSRF guards; prefix or multimodal caches keyed on URL or hash collide across tenants or leak whether content was seen (AI-56, AI-14).
14. **Gateway in front of models**: an LLM gateway or key broker holds provider and model keys, and its admin plane (key creation, routing, budgets, logs) is reachable with weak or default auth (AI-72).
15. **Building imported bundles**: `build`/`containerize`/`deploy` of an imported bento, model package or serving spec interpolates manifest fields into Dockerfile lines or deploy scripts, renders a bundle-shipped template with unsandboxed Jinja, or copies host files named by manifest paths into the artifact; a fix to one generator often misses the cloud deploy path or sibling fields (AI-77).

## Real incidents (examples)
- **Ray ShadowRay (2024)**: the unauthenticated job submission API was exploited in the wild to run code on AI clusters.
- **Ollama Probllama (2024)**: path traversal during model pull from a malicious registry could lead to code execution; many instances were exposed without auth.
- **TorchServe ShellTorch (2023)**: an exposed management API plus unsafe model loading allowed remote code execution.
- **NVIDIA Triton (2025)**: a chain of bugs in the Python backend could give unauthenticated remote code execution.
- **Hugging Face Hub (2024)**: researchers found uploaded models whose pickle payloads opened reverse shells when loaded.
- **Production LLM APIs (2024)**: academic work recovered part of a model's final layer through logprobs and logit bias.
- **Exposed Jupyter (2023)**: internet-facing notebooks without auth were hijacked for cryptomining.

## Audit first
1. Bind addresses, auth flags and defaults for every API and dashboard. 2. Every `recv_pyobj`, `pickle.loads`, `torch.load` and `trust_remote_code` path. 3. Model pull, artifact upload and download: path normalization and URL allowlist. 4. Split between management and inference privileges. 5. Logprobs/logit-bias exposure and query limits. 6. Demo UI file routes and notebook terminals. 7. Request size and concurrency limits. 8. Framework versions against advisories. 9. Native parsers: which run in-process on untrusted input. 10. Internal tensor/RPC ports and auth. 11. Media URL fetching and cache key scope. 12. Gateway admin routes, master key handling and log contents. 13. Each manifest field of an imported bundle traced to every generated Dockerfile, template and deploy script.
