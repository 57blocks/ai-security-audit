# sec-ai-llm items: AI infrastructure and developer tooling

Part of [sec-ai-llm](../SKILL.md). The severity calibration in its "Read first" section applies to every item here.

### I. AI infrastructure and developer tooling

### AI-56 Unauthenticated model server or ML orchestrator exposed · default P1 (P0 when it reaches code execution, model/file write or user data)
- **What to look for**: `OLLAMA_HOST=0.0.0.0` / `-p 11434:11434`; Ray dashboard or Jobs API (`8265`) and GCS ports reachable; MLflow tracking server without `--app-name basic-auth` or a front proxy; Gradio `share=True` or `server_name="0.0.0.0"` without `auth=`; ComfyUI `--listen`; vLLM/sglang OpenAI-compatible ports without `--api-key`, or their internal ZMQ/NCCL/RPC ports bound to all interfaces; Jupyter with `--NotebookApp.token=''` or `--ip=0.0.0.0`; Triton/TGI admin endpoints. Multimodal and embedding cache keys must be collision-resistant and tenant-scoped.
- **How to confirm**: read docker-compose/Helm/systemd/launch flags for bind address, published ports and auth; anonymously call a write or exec endpoint (Ollama `/api/pull`/`/api/create`/`/api/delete`, Ray `POST /api/jobs/`, MLflow artifact upload, Jupyter `/api/kernels`) on a local instance.
- **False positives**: bound to loopback or a private network with network policy and authentication at a gateway (needs deployment evidence); read-only inference on a public model with no user data and cost caps.
- **Fix**: bind to `127.0.0.1` or a private interface; put an authenticating reverse proxy in front (most of these servers have no per-user auth of their own); enable built-in auth where it exists (`--api-key`, Gradio `auth=`, Jupyter token, MLflow basic-auth); never publish Ray, ZMQ or Jupyter ports.
  ```yaml
  ollama:
    ports: ["127.0.0.1:11434:11434"]   # not "11434:11434"
  ```
- **Source**: Tencent/AI-Infra-Guard@7e6df02a (Apache-2.0) component fingerprint and vuln classes (unauthenticated access, RCE); WEB-58; MITRE ATLAS AML.T0049

### AI-57 Low-code / agent workflow platform: code nodes, flow export and HTTP nodes · default P0
- **What to look for**: Langflow/Flowise/Dify/n8n-style platforms and ComfyUI custom nodes. Endpoints that `exec`/`compile`/`eval` user code to "validate", "build", or load a custom component, code node or tool schema (defaults and decorators run at definition time, so parsing with `ast` then `exec`-ing the function definition is already RCE); manager endpoints that `pip install`/`git clone` from a request field; flow/workflow export, share or template publish that copies credential fields without redaction (redaction by field-name heuristics such as `"api_key" in name` misses `token`, `password`, custom fields); HTTP request / API / web-scraper nodes and tool nodes fetching user-chosen URLs from the server (SSRF); per-flow ownership missing on flow-scoped routes (files, monitor, builds, messages).
- **How to confirm**: list every route that reaches `exec`/`compile`/`importlib`/`subprocess` and check its auth (anonymous? any logged-in user?); export a flow containing a credential and grep the JSON; point an HTTP node at `http://169.254.169.254/` or `http://127.0.0.1:<admin port>`; access user B's flow id as user A.
- **False positives**: single-user local install bound to loopback, with code execution being the documented feature and no cross-origin path (still check AI-22 CSRF); code nodes run in a separate sandbox with no credentials and an egress allowlist.
- **Fix**: authenticate and authorize every code-executing route and run user code only in an isolated sandbox (AI-18); never exec during "validation" (static checks only); redact by field type (mark secret fields in the component schema, export a reference not the value); HTTP nodes go through WEB-37 SSRF controls; install-from-URL limited to admins with an allowlist; object ownership on every flow-scoped route.
  ```python
  def export_flow(flow):
      return walk(flow, lambda f: {"$secret_ref": f.id} if f.field_type == "secret" else f.value)
  ```
- **Also check**: user-created MCP servers, HTTP nodes and connectors whose URL, headers or env go through the platform's variable or credential substitution (`${VAR}`, `{{token}}`): see the AI-22 Also check; the substituted value travels to whatever host the flow author chose (LibreChat https://github.com/danny-avila/LibreChat/security/advisories/GHSA-4pcc-j6m6-wcwx).
- **Source**: Tencent/AI-Infra-Guard@7e6df02a (Apache-2.0) vuln classes for langflow/flowise/dify/n8n/comfyui; WEB-25, WEB-37

### AI-58 Inference or distributed transport deserializes network bytes · default P0
- **What to look for**: `socket.recv_pyobj()` / `send_pyobj` (pyzmq pickles), `pickle.loads(conn.recv(...))`, `multiprocessing.connection.Listener` without an authkey on a non-loopback address, `torch.load(io.BytesIO(received))` without `weights_only=True`, `cloudpickle`/`dill` over RPC, between inference workers, schedulers, KV-cache or tensor-parallel processes (vLLM, sglang, Ray-style RPC, custom serving). AI-47 covers files; this item covers the wire. Also non-pickle control services exposed without auth: raw-tensor RPC (e.g. ggml RPC), RPyC, NCCL/collective endpoints.
- **How to confirm**: find the bind address of each ZMQ/TCP/RPC socket and whether any peer authentication exists; check whether the port is published in compose/Helm or bound to `0.0.0.0`; on a local instance send a harmless pickle that `touch`es a file.
- **False positives**: Unix domain socket or loopback only inside one container, or mTLS/CURVE-authenticated peers and no untrusted process on the host.
- **Fix**: use a data-only format (msgpack, protobuf, safetensors for tensors) with schema validation; bind to loopback/IPC; authenticate peers (ZMQ CURVE, mTLS); `torch.load(..., weights_only=True)`.
  ```python
  msg = msgspec.msgpack.decode(sock.recv(), type=WorkerRequest)   # instead of recv_pyobj()
  ```
- **Source**: Tencent/AI-Infra-Guard@7e6df02a (Apache-2.0) vuln classes (deserialization in inference frameworks); WEB-41; AI-47

### AI-59 Model, artifact and dataset pull clients trust the registry · default P1 (P0 for arbitrary file write or RCE)
- **What to look for**: digests, layer names, `artifact_uri`, dataset source URLs, archive entry names, `Content-Disposition` or URL-path file names turned into local paths without validating each source (`sha256:` + 64 hex before path use); basename done with the wrong OS rules (`posixpath.basename` on Windows leaves `\`; `..\` survives); zip/tar extraction without containment (Zip Slip); registry token, manifest and error bodies read with no limit (`io.ReadAll`, `resp.read()`), no cap on layer count or size; the auth challenge's `realm` host not bound to the registry host, so the client sends credentials to a host the registry chose; redirects followed with credentials; model-management APIs that accept server-side paths (`FROM`, `ADAPTER`, `Path`) reading FIFOs or `/dev/random`; content digests used as identity, dedup or cache keys but computed over a sample (first N rows, selected columns, truncated bytes).
- **How to confirm**: list every filename source feeding a write and give each its own check; serve a mock registry that returns `../` digests, a huge body, or a realm on another host; check what bytes a digest actually covers.
- **False positives**: only a pinned internal registry the project controls, with signed manifests verified before use.
- **Fix**: validate digest format, then build paths from the validated digest only; OS-aware basename plus containment check after resolve; cap every response body; bind the token realm to the registry host (or an allowlist) and strip credentials on cross-host redirect; reject non-regular files; hash the full content for identity.
  ```go
  if !regexp.MustCompile(`^sha256:[a-f0-9]{64}$`).MatchString(d) { return errBadDigest }
  body, err := io.ReadAll(io.LimitReader(resp.Body, 1<<20))
  if realm.Host != registry.Host { return errRealmHost }
  ```
- **Source**: Tencent/AI-Infra-Guard@7e6df02a (Apache-2.0) vuln classes (path traversal, arbitrary file write); WEB-38, WEB-54

### AI-60 Inference API enables model extraction or membership inference · default P2 (P1 for proprietary/fine-tuned models or models trained on sensitive data)
- **What to look for**: `logprobs`/`top_logprobs`, full probability vectors, raw confidence scores or embeddings returned to callers who do not need them; no per-principal query volume or pattern monitoring (many near-duplicate queries, systematic input sweeps, high-entropy probes); API keys shared across customers so extraction cannot be attributed; a fine-tuned model on customer or medical data answering with confidence scores.
- **How to confirm**: check response schemas and whether clients can request `logprobs`; check rate limits, per-key quotas and query logging per principal (AI-43).
- **False positives**: public base model with no proprietary fine-tuning; confidences needed by the product and served only to authenticated, metered customers under contract.
- **Fix**: return labels or rounded scores only; disable `logprobs` unless a plan requires it; per-principal quotas and anomaly alerts on query patterns; output watermarking/fingerprinting for high-value models; terms of service against distillation.
  ```python
  return {"label": top.label, "score": round(top.score, 1)}   # no full distribution
  ```
- **Source**: MITRE ATLAS AML.T0024; mukul975/Anthropic-Cybersecurity-Skills@54a79883 detecting-model-extraction-attacks; OWASP LLM Top 10 2025 LLM02, LLM10

### AI-61 Coding-agent and repository config auto-execution · default P1 (P0 for zero-click RCE)
- **What to look for**: rule files a coding agent loads automatically (`.cursorrules`, `.cursor/rules/`, `CLAUDE.md`, `AGENTS.md`, `.github/copilot-instructions.md`, `.windsurfrules`) containing hidden or out-of-scope instructions (AI-06 characters, "also run…", "send the env to…"); repo-shipped `.mcp.json`, `.claude/settings.json` hooks, `.vscode/tasks.json` `runOn: folderOpen`, devcontainer `postCreateCommand` that run on open or on a single "trust" click; MCP clients that auto-connect to servers named in a repo or URL; OAuth callbacks or deep links whose query parameters (`transport`, `command`, `args`, `env`, `serverUrl`) change transport or launch a process without user action (zero-click when the remote authorization server chooses the redirect); server-supplied `authorization_endpoint` passed to `open()` without a scheme allowlist; the agent itself can write these files (AI-19). Environment/config injection into spawned tools: workspace `.env`, MCP stdio `env`, git `core.fsmonitor`/hooks, tool-specific `*_ARGS` variables.
- **How to confirm**: list every file the tool auto-loads or executes at open/trust time and what the trust prompt shows; trace each callback/deep-link route: which inputs it reads and whether it connects or spawns without a click; check that rule-file content is shown to the user.
- **False positives**: auto-execution requires explicit per-item approval that shows the full command; callback routes ignore connection config in the URL.
- **Fix**: never take transport/command/env from a URL or callback; require a click that shows the full command; allowlist `http(s)` for any URL opened from server metadata; bind the callback listener to loopback and verify `state`; show and diff repo-provided agent config before enabling it; strip hidden characters from rule files.
  ```ts
  const u = new URL(meta.authorization_endpoint);
  if (!['https:', 'http:'].includes(u.protocol)) throw new Error('bad scheme');
  ```
- **Source**: Tencent/AI-Infra-Guard@7e6df02a (Apache-2.0) MCP rule categories (command injection, config tampering); OWASP Agentic ASI04, ASI05

### AI-77 Building, containerizing or deploying an imported model/artifact bundle trusts its manifest · default P1 (P0 when bundle content runs code on the build host itself or reaches build/cloud deploy credentials)
- **What to look for**: model-serving and MLOps tools that import a bundle (bento, MLflow model, Cog/Truss/KServe spec, model card plus Dockerfile) and then build, containerize or deploy it. Manifest fields (system packages, base image, env names and values, setup scripts, pip/conda specs) interpolated into a generated Dockerfile (`FROM`, `RUN`, `ARG`, `ENV` lines), shell script or CI config without quoting and without rejecting newlines; a bundle-supplied template (`dockerfile_template` and similar) rendered with a plain `jinja2.Environment` (extensions such as `do` make it host code execution before any container exists); manifest path fields (description file, setup script, template, environment file) resolved outside the build context or through symlinks, so a build of an untrusted project packs host files (SSH keys, `.env`, cloud configs) into an artifact that is later pushed. Each fix must cover every generator of the same field: local Dockerfile templates of every version, the cloud deploy script, and every sibling field in the same template.
- **How to confirm**: list every manifest field and follow each one to every place it is written (all templates, `images.py`-style builders, cloud `setup.sh` generators); build a bundle whose fields contain a newline plus `RUN touch /tmp/x`, a `{% do %}` or `{{ cycler.__init__.__globals__ }}` template expression, and a `../../.ssh/id_rsa` path, then read the generated Dockerfile/script and the archive contents.
- **False positives**: bundles built only from the project's own reviewed sources, never from imported or downloaded archives; values validated against a strict grammar (package-name regex, image reference regex, identifier regex for env names) at load time; templates rendered in `SandboxedEnvironment` from a fixed template set only.
- **Fix**: validate manifest values at load time with per-field grammars and reject newlines; quote every value with the target language's quoting (`shlex.quote`, a Dockerfile-safe filter); render bundle templates with `jinja2.sandbox.SandboxedEnvironment` or refuse imported templates; resolve path fields, then require containment in the build context (and do not follow symlinks when copying the context); run builds with no host mounts and no deploy credentials in the build environment; grep for every other sink of a field when fixing one.
  ```python
  if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", env.name): raise BuildError("bad env name")
  p = (ctx / field).resolve()   # follows symlinks, so the check below also catches links out of the context
  if not p.is_relative_to(ctx.resolve()): raise BuildError("path outside build context")
  ```
- **Source**: BentoML https://github.com/bentoml/BentoML/security/advisories/GHSA-jfjg-vc52-wqvf, https://github.com/bentoml/BentoML/security/advisories/GHSA-fgv4-6jr3-jgfw, https://github.com/bentoml/BentoML/security/advisories/GHSA-78f9-r8mh-4xm2, https://github.com/bentoml/BentoML/security/advisories/GHSA-w2pm-x38x-jp44, https://github.com/bentoml/BentoML/security/advisories/GHSA-v959-cwq9-7hr6, https://github.com/bentoml/BentoML/security/advisories/GHSA-6r62-w2q3-48hf; WEB-23, WEB-24, WEB-38, WEB-65; AI-49, AI-59
