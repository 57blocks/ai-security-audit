# App type: Chat assistants / RAG applications

> Back to [SKILL.md](../SKILL.md). Threat profile compiled by 57blocks from the OWASP LLM Top 10, the MCP specification security best practices, and the vulnerability classes and MCP rule categories of Tencent/AI-Infra-Guard (Apache-2.0); incidents are from public reporting.

## Key invariants
- A user can only retrieve, cite or be answered from documents they are allowed to read; the ACL filter is applied inside the vector query, not after generation.
- The system prompt carries no secrets, and the role of each message is set by the server, never by the client.
- Retrieved chunks, uploaded files and web pages are data: they cannot trigger tools, change instructions or decide what is rendered.
- One user's conversation, memory, cache entry or share link is never visible to another user or tenant.
- Model output reaches the browser only after escaping; Markdown images and links can only point at allowlisted hosts.
- Spend, length and rate are capped per user, and the model key stays on the server.

## Main attack patterns
1. **Cross-tenant retrieval**: the vector search has no tenant/document filter, or the filter is a client-supplied field (AI-31, AI-41).
2. **Indirect injection from the corpus**: a document, email or web page in the index tells the model to call a tool or leak context (AI-02, AI-05, AI-06).
3. **Corpus poisoning**: low-trust users or crawled sources can write into the shared index or long-term memory (AI-32, AI-07).
4. **Exfiltration through rendering**: injected output builds a Markdown image or link whose URL carries conversation data (AI-25), or raw HTML is rendered (AI-24).
5. **Role forgery and prompt leakage**: the client sends its own `system` message, or the system prompt embeds keys and internal rules (AI-01, AI-04).
6. **Session and cache bleed**: shared caches, memory stores or share links expose other users' conversations (AI-39, AI-40).
7. **Loader and ingestion bugs**: URL loaders reach internal hosts, and document parsers process hostile files (AI-33, AI-14).
8. **Unsafe index loading**: FAISS/pickle indexes or embeddings caches loaded from writable paths (AI-47), and an unauthenticated vector database (AI-35).
9. **Denial of wallet and leaky logs**: no per-user caps (AI-43, AI-44), full prompts with PII in logs (AI-38), sensitive data sent to providers without review (AI-37).
10. **Forged citations and overreliance**: sources the model claims are not checked against the retrieved set (AI-36, AI-30).
11. **Provider-side object IDs**: thread, file, vector store or stored-response IDs from the model provider are accepted from the client without an owner check, under one shared API key (AI-67).
12. **Realtime and voice**: ephemeral keys minted without auth or with client-chosen session config, and voice tool calls that skip text-chat confirmation (AI-68).
13. **Filter injection**: user text reaches the vector store's metadata filter or query DSL, so operators like `$or`, `$ne` or raw filter strings widen the tenant filter (AI-31).
14. **Connectors without secret scanning**: Drive, Slack, wiki or repo connectors index files full of API keys and passwords that any user can then retrieve (AI-33).
15. **No deterministic output DLP**: the only defense against leaking secrets, PII or other tenants' data is the model's judgment, with no pattern or allowlist check on output (AI-41).
16. **Serialized framework state**: chains, agents, memory or chat history are saved and reloaded with a framework's object deserializer, so an attacker-controlled field can instantiate arbitrary classes or read env secrets (AI-74, AI-47).
17. **Document converters resolve and amplify**: an uploaded document names host files or internal URLs (LaTeX `\input`, ODF `xlink:href`, HTML `file://` in render mode, image URIs in an accepted intermediate JSON format) that end up embedded in the converted output; declared spans, merged ranges, frame or member counts drive allocation before any limit; TeX engines or ffmpeg run on the document with file, shell or network primitives (AI-33, WEB-128).
18. **Placeholder expansion in user-created connectors**: a user adds an MCP server or connector whose URL or headers contain `${VAR}` or a user-token placeholder, and the app fills it from its own environment or from the calling user's token before sending the request to the creator's host (AI-22, AI-65).

## Real incidents (examples)
- **ChatGPT (2023)**: a caching library bug showed some users other users' chat titles and partial billing details.
- **Bing Chat (2023)**: prompt injection made the assistant reveal its hidden system prompt and codename.
- **Samsung (2023)**: employees pasted confidential source code and meeting notes into a public chatbot.
- **Slack AI (2024)**: a message planted in a public channel could steer answers and leak data from private channels via a crafted link.
- **Microsoft 365 Copilot (2025)**: a zero-click email injection could make the assistant pull internal data into an outbound image URL.
- **ChatGPT shared links (2025)**: shared conversations became discoverable through search engines.
- **Air Canada chatbot (2024)**: the bot invented a refund policy and the airline was held to it.

## Audit first
1. Where the ACL filter is applied in retrieval, and whether its tenant key comes from the session. 2. Who can write to the index and memory. 3. How output is rendered (HTML, Markdown images, link allowlist, CSP). 4. How message roles are built; what the system prompt contains. 5. Cache, memory and share-link keys and scopes. 6. URL/file loaders: SSRF guards, parser versions, size limits. 7. Index/cache loading format. 8. Per-user rate, token and spend caps; log redaction. 9. Metadata filter construction from user input. 10. Connector ingestion: secret scanning and redaction. 11. Deterministic output DLP. 12. How framework state and history are serialized and loaded. 13. Every reference a document converter resolves, per backend and render mode, and where size limits sit relative to decoding. 14. Which fields of user-created connector config go through variable or token substitution.
