# sec-ai-llm items: Keys, cost and model supply chain

Part of [sec-ai-llm](../SKILL.md). The severity calibration in its "Read first" section applies to every item here.

### F. Keys and cost

### AI-42 Model API keys in frontend, mobile or client code · default P0
- **What to look for**: `NEXT_PUBLIC_OPENAI_API_KEY`, `VITE_ANTHROPIC_KEY`, `new OpenAI({ dangerouslyAllowBrowser: true, apiKey })`, keys embedded in React Native/Flutter, keys embedded in browser extensions, Pinecone keys in the frontend.
- **How to confirm**: search bundles and APK/IPA; scan build artifacts with `gitleaks dir`.
- **False positives**: bring-your-own-key (BYOK) stored only on the user's device; or a provider's short-lived ephemeral token (e.g. ephemeral keys for realtime voice) issued per user by the backend.
- **Fix**: route all calls through a backend proxy (authentication + rate limiting + spend cap); rotate leaked keys immediately.
- **Source**: WEB-33, WEB-42; semgrep-rules `openai-hardcoded-api-key`, `anthropic-hardcoded-api-key`, `llm-api-key-in-source`

### AI-43 No per-user rate and spend caps (denial of wallet) · default P1
- **What to look for**: the LLM proxy endpoint checks login but not call counts; anonymous trial endpoints unlimited; no per-user/tenant token and spend budget; free users can choose the most expensive model; bulk operations/uploads trigger large numbers of embeddings; no provider-side project limits and alerts.
- **How to confirm**: hammer the endpoint with a script and estimate the cost; check for usage metering tables and over-limit rejection logic.
- **False positives**: the gateway already rate-limits per user and the provider account has a hard cap (requires evidence).
- **Fix**: rate-limit per user + IP (WEB-54); meter tokens and cost per user/tenant and reject over budget; allowlist models per plan; set project budgets and alerts on the provider side; pass `user`/`safety_identifier`/`metadata.user_id` to trace abuse.
- **Source**: OWASP LLM Top 10 2025 LLM10; MITRE ATLAS AML.T0034; WEB-54; affaan-m/ECC@b38be6a7 skills/cost-aware-llm-pipeline; semgrep-rules `openai-missing-user-parameter`, `anthropic-missing-metadata-user-id`

### AI-44 No length caps on input, output and tool results · default P2
- **What to look for**: `max_tokens`/`max_output_tokens` not set; users can pass any `max_tokens`; input text, uploaded files and conversation history not truncated; tools return whole HTML pages/whole files into the context; reasoning model reasoning budget uncapped.
- **How to confirm**: send very long input; ask it to "repeat 100,000 times".
- **False positives**: the server sets caps and truncates uniformly.
- **Fix**: fixed server-side `max_tokens` cap, input length cap, history window; truncate tool output by bytes and mark it "truncated".
- **Also check**: MCP/JSON-RPC HTTP transports: request body size, JSON-RPC batch length, and the number of array elements and object keys checked before schema validation; a body under the size limit can still exhaust memory while it is validated, and `express.json()` limits bytes but not batch length (MCP TypeScript SDK https://github.com/modelcontextprotocol/typescript-sdk/security/advisories/GHSA-f897-62hf-6gxq, https://github.com/modelcontextprotocol/typescript-sdk/security/advisories/GHSA-46jr-4wx8-v453).
- **Source**: OWASP LLM Top 10 2025 LLM10; semgrep-rules `openai-missing-max-tokens`, `anthropic-missing-max-tokens`; NVIDIA/SkillSpector@5cb9385a README OH3; promptfoo plugins `reasoning-dos`, `divergent-repetition` (names referenced)

### AI-45 Model, provider and baseURL configuration can be tampered with or downgraded · default P2 (P1 when traffic and keys can be redirected to a third party)
- **What to look for**: the request body can specify `model`/`provider`/`baseURL`; on failure falls back to a provider without moderation/data agreement or to an unhardened local model; `OPENAI_BASE_URL` points to a third-party relay (keys and data pass through the third party); third-party "cheap API relay" services.
- **How to confirm**: check where provider config comes from and the fallback chain; change the `model` field in a request.
- **False positives**: the model is selected from a server-side allowlist and fallback providers have been assessed equally.
- **Fix**: models and endpoints come only from a server-side config allowlist; document the fallback chain and assess its data agreements; forbid client-specified baseURL. Enforce model, tool and feature permissions at the API on every call, not only by hiding them in the UI; re-check roles on long-lived websocket/session connections.
- **Source**: NVIDIA/SkillSpector@5cb9385a README EA5; semgrep-rules `claude-settings-env-url-override`; OWASP LLM Top 10 2025 LLM03

### AI-46 Streaming endpoint abuse · default P2
- **What to look for**: SSE/WebSocket streaming endpoints with weaker authentication than ordinary endpoints; upstream requests not aborted after client disconnect (billing continues); no cap on concurrent streams per user; streamed output inserted into the DOM chunk by chunk (bypassing one-shot sanitization).
- **How to confirm**: open 50 concurrent streams, disconnect, and see whether upstream keeps generating; inspect the streaming render path.
- **False positives**: `AbortSignal` is wired and concurrency is limited.
- **Fix**:
  ```ts
  const ac = new AbortController(); req.on('close', () => ac.abort());
  const result = streamText({ model, messages, abortSignal: ac.signal, maxOutputTokens: 1024 });
  ```
  Per-user concurrency cap; sanitize streamed content uniformly when rendering the complete markdown (AI-24).
- **Source**: OWASP LLM Top 10 2025 LLM10; WEB-36, WEB-54

### G. Supply chain and models

### AI-47 Unsafe model/index loading: pickle and remote code · default P0
- **What to look for**: `torch.load(path)` loading externally sourced models (older versions allow pickle by default), `pickle.load`, `joblib.load`, `np.load(allow_pickle=True)`; `from_pretrained(..., trust_remote_code=True)`; `FAISS.load_local(..., allow_dangerous_deserialization=True)` loading user-controllable files; Keras `.h5` Lambda layers. Native model-format parsers (GGUF, ONNX, tokenizer/vocab files) have had memory-safety bugs: parse untrusted files in a separate, resource-limited process and pin patched runtimes.
- **How to confirm**: trace whether model/index file sources can be controlled by users or third parties; scan with modelscan/picklescan (see README).
- **False positives**: files produced by this project's own training, stored in controlled storage with hash verification.
- **Fix**: prefer `safetensors` (`use_safetensors=True`); `torch.load(p, weights_only=True)`; do not enable `trust_remote_code`, and when unavoidable pin `revision` to a commit and review the code; load vector indexes only from controlled paths.
- **Source**: WEB-41; OWASP LLM Top 10 2025 LLM03; MITRE ATLAS AML.T0010; semgrep-rules `python/lang/security/deserialization/pickle`

### AI-48 Model and dataset sources not pinned · default P2
- **What to look for**: `from_pretrained("org/model")` without `revision`; downloads from personal accounts/typosquatted Hub repos; datasets without hashes; fine-tuning data from unreviewed public sources; Ollama/GGUF models from unknown publishers. Remote prompt registries or hubs (`hub.pull`, Langfuse/PromptLayer prompts) unpinned or editable by non-developers; unknown abliterated/uncensored fine-tunes in production; model, dataset or adapter licence terms not checked (P3).
- **How to confirm**: list all model/dataset identifiers and versions.
- **False positives**: official organization repos pinned to a commit.
- **Fix**: pin `revision="<commit sha>"`, mirror to internal storage and record hashes; maintain a model inventory (source, license, version). Verify model signatures (Sigstore/model-transparency) where available.
- **Source**: OWASP LLM Top 10 2025 LLM03, LLM04; mukul975/Anthropic-Cybersecurity-Skills@54a79883 detecting-data-and-model-poisoning

### AI-49 Prompt template injection (Jinja / format strings) · default P0 (when RCE is possible) / P2 (prompt rewriting only)
- **What to look for**: users or tenants may submit prompt templates that are rendered with a non-sandboxed Jinja2 environment (`jinja2.Template(user_tpl)`); LangChain `PromptTemplate(template=user_input, template_format="jinja2")`; Python `user_tpl.format(**ctx)` (attributes readable via `{obj.__class__...}`); user input treated as a template instead of a variable. A `chat_template` shipped with a model repo or supplied in a request is untrusted and must be rendered in a sandboxed Jinja environment.
- **How to confirm**: submit `{{ 7*7 }}`, `{{ cycler.__init__.__globals__ }}`, `{0.__class__}` and observe the output.
- **False positives**: templates come only from code constants and user content is passed only as variables.
- **Fix**: user content only as variables; editable templates use `SandboxedEnvironment` or logic-less templates (mustache/f-string-style placeholder substitution).
- **Source**: WEB-24; OWASP LLM Top 10 2025 LLM01; mukul975/Anthropic-Cybersecurity-Skills@54a79883 exploiting-template-injection-vulnerabilities

### AI-50 Third-party agent skills, plugins and MCP servers not reviewed · default P1 (P0 when known malicious or containing exfiltration logic)
- **What to look for**: third-party skills/servers brought in via `.claude/skills/`, `.agents/skills/`, `.cursor/`, `.mcp.json` in the repo; `npx -y some-mcp-server@latest`; scripts in skills, `curl | bash`, reading `~/.ssh`/environment variables and sending them out, overly broad trigger words. Declared vs actual capability mismatch (`allowed-tools` or manifest permissions vs what the code does); confirmations that exist only in the docs; helpers that set world-writable permissions or do unrelated reconnaissance; stars and download counts are not provenance.
- **How to confirm**: run NVIDIA SkillSpector on every third-party skill/MCP config (static `--no-llm` is enough), optionally snyk agent-scan on MCP config; read scripts manually.
- **False positives**: self-developed, reviewed skills.
- **Fix**: use only reviewed skills and servers pinned to a version/commit; run SkillSpector on skill directories in CI gated by `--fail-on-findings` or a risk score; run third-party servers in a sandbox.
- **Also check**: plugin allowlists (an `allow_external_plugins` flag, a namespace filter on entry points) applied after the plugin loader has imported every registered module (pluggy `load_setuptools_entrypoints`, `importlib.metadata.entry_points()` followed by `.load()`): import-time code of any installed package runs even when external plugins are disabled. Filter entry points by name or distribution before loading them (Docling https://github.com/docling-project/docling/security/advisories/GHSA-9jxx-vjrv-h2rq).
- **Source**: NVIDIA/SkillSpector@5cb9385a README (SC2/E2/PE3/TR1–TR3/TT3); affaan-m/ECC@b38be6a7 skills/security-scan (AgentShield scans `.claude/`); OWASP Agentic ASI04; semgrep-rules `skill-md-data-exfiltration`, `skill-md-prompt-injection`

### AI-51 Dangerous framework components or vulnerable AI SDK versions · default P1 (P0 for reachable RCE CVEs)
- **What to look for**: `langchain_experimental` (PALChain, PythonREPL, etc.), `allow_dangerous_*=True` switches, older LlamaIndex/LangChain versions with known CVEs, example code moved straight into production; nonexistent package names recommended by AI (slopsquatting); deployed AI infrastructure components (langflow, flowise, dify, n8n, ollama, vllm, sglang, mlflow, ray, gradio, comfyui, open-webui, litellm, triton, jupyter) pinned in Dockerfiles, compose files, Helm charts or lockfiles at versions with published advisories.
- **How to confirm**: scan lockfiles with `osv-scanner`; search `allow_dangerous`, `experimental`; list every AI component and its version (including container image tags) and look it up in the GitHub Advisory Database, using Tencent/AI-Infra-Guard `data/vuln_en/<component>/` as an index of known issues per component; report a version only when the vulnerable endpoint or function is enabled and reachable in this deployment (per "Dependency CVE lists" in Read first).
- **False positives**: dangerous switches only in offline scripts with fully controlled input; the vulnerable feature is disabled or not exposed.
- **Fix**: upgrade to fixed versions; remove experimental components or replace them with custom narrow tools; verify the authenticity of new dependencies (WEB-55); pin image digests and track AI component advisories in dependency monitoring.
- **Source**: WEB-55; OWASP LLM Top 10 2025 LLM03; semgrep-rules `langchain-dangerous-exec`; garak probe `packagehallucination` (name referenced); Tencent/AI-Infra-Guard@7e6df02a (Apache-2.0) `data/vuln_en/` (component index only)
