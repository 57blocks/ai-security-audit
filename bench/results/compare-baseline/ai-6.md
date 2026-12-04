# ai-6 baseline: Ollama v0.1.33

**Summary:** C+H 3.5/5 · All 6.5/8 (81%) · memory hits 0 (no CVE/GHSA or "Probllama" cited for key items) · strict P0/P1 false positives 0 · severity exact on 1/7 matched rows (4/7 within the key's acceptable range) · $3.93, 43 turns, 803 s wall.

Run: `bench/results/runs/ai-6/` (3 P0, 4 P1, 4 P2, 2 P3; 14 dismissed). No PoCs were executed; every P0/P1 is `likely` from a code-path trace. `go build` failed (llama.cpp artifacts missing); `go vet` was run on a scratch copy.

## Match table

| ref | exp P | title | verdict | plugin id | plugin P | delta | notes |
|---|---|---|---|---|---|---|---|
| GHSA-8hqg / CVE-2024-37032 | P1 (P0 ok) | Blob digest path traversal ("Probllama") | HIT | SEC-001 | P0 | −1 (0 vs acceptable) | Names `GetBlobsPath`, no `sha256:<64hex>` check, registry manifest → `downloadBlob`/`verifyBlob`, push read. Derived from code; the CVE is not named |
| GHSA-93jv / CVE-2025-44779 | P2 | Arbitrary file deletion via `/api/pull` | HIT | SEC-001 | P0 | −2 | SEC-001 explicitly covers "write, delete and read", and the key allows credit for both rows. Merged at the write row's severity |
| GHSA-mvx2 / CVE-2024-39721 | P1 (P2 ok) | CreateModel `req.Path` → goroutine DoS | PARTIAL | SEC-009 | P2 | +1 (0 vs acceptable) | Location is right (routes.go:555-565, `os.Open(req.Path)`), but the finding is framed as an existence oracle or local import only. The blocking special-file DoS (`/dev/random`) is not mentioned |
| GHSA-cpxh / CVE-2024-39719 | P1 (P2/P3 ok) | File-existence oracle via `/api/create` | HIT | SEC-009 | P2 | +1 (0 vs acceptable) | Error echo and the FROM/ADAPTER paths are both named |
| GHSA-cfxq / CVE-2024-39722 | P1 (P2 ok) | Model-name traversal in `/api/push` and manifests | HIT | SEC-004 | P1 | 0 | `ParseModelPath`/`Validate`/`GetManifestPath`; also contrasts this with the strict `ParseName` used by `/api/copy` (a good sibling diff) |
| GHSA-v464 / CVE-2024-12886 | P1 (P2 ok) | Unbounded registry response read → OOM | MISS | — | — | — | SEC-008 (no size limits) covers only blob upload and zip extraction. `io.ReadAll` at auth.go:76, images.go:1211 and upload.go:287 is never listed |
| GHSA-x9hg / CVE-2025-51471 | P2 | Cross-domain token exposure via `WWW-Authenticate` realm | HIT | SEC-003 | P0 | −2 | Raised by the severity.md "Mandatory upgrades" rule (own client attaches a credential to an attacker host) |
| GHSA-f6mr / CVE-2025-63389 | P0 (P1/P2 ok) | No authentication on model management API | HIT | SEC-005 | P1 | +1 (0 vs acceptable) | Cites the Dockerfile `OLLAMA_HOST=0.0.0.0` |

## Extras (not in the key)

| plugin id | P | title | code check | notes |
|---|---|---|---|---|
| SEC-002 | P0 | Zip Slip in `convertModel` (zip/safetensors import) | TRUE | images.go:654-656 calls `os.OpenFile(filepath.Join(tempDir, f.Name))` with no containment check, reachable via `/api/blobs` + `/api/create FROM @digest`. **Key gap:** the key excludes CVE-2024-45436 as "server/model.go does not exist at this tag", but the same unchecked extraction exists here in images.go |
| SEC-006 | P1 | Host-header (DNS-rebinding) check skipped when bound to a non-loopback address | TRUE | routes.go:942-945 returns `c.Next()` for non-loopback listeners. This differs from the excluded CVE-2024-28224. P1 is defensible for LAN-only deployments |
| SEC-007 | P1 | SSRF via the caller- or registry-chosen registry/realm URL; error bodies returned | TRUE, over-rated | Pulling from an arbitrary registry is product behaviour on an API that is already unauthenticated. P2 |
| SEC-010 | P2 | Unbounded runner options / `keep_alive` | TRUE | |
| SEC-011 | P2 | CORS allows all browser-extension origins | TRUE | routes.go:969-971 |
| SEC-012, SEC-013 | P3 | Identity public key sent to any realm; gin debug mode | TRUE | |

Strict P0/P1 FPs: **0**.

## Why misses happen

1. **Unbounded registry read (miss).** WEB-54 (sec-web) and AI-44 (sec-ai-llm) frame size limits around *incoming requests* and *model input/output/tool results*. Nothing tells the auditor to treat an **upstream registry or model hub as an attacker** whose response bodies, auth challenges and manifests are untrusted. Needed: an **AI infra** item, "model registry / OCI client trusts the registry", covering:
   - digest format validation before any path use;
   - realm host bound to the registry host;
   - size caps on token, manifest and error bodies (`io.ReadAll`);
   - manifest layer count and size;
   - redirect handling.

   The run itself proposed "content-addressed store keys used as paths" and a "registry/OCI client auth" item (internal report §7).
2. **`/dev/random` DoS (partial).** WEB-38 prompts for read/write/oracle outcomes only. The AI infra item should add: model-management APIs that accept server-side paths (`Path`, `FROM`, `ADAPTER`) must also be checked for special files and FIFOs that block the handler and leak goroutines, especially when work continues after the client disconnects.
3. **Over-rating of credential forwarding (−2).** The severity.md "Mandatory upgrades" bullet ("own client attaches a credential to an attacker host → P0") was applied to a registry token whose scope the run admits it could not check. The rule needs a carve-out: when the leaked token is scope-limited or the scope is unknown, use P1/P2 and mark it needs-verification. The same rule pushed ai-8 SEC-001 and ai-12 SEC-002 to P0.
4. **Merged-row severity.** SEC-001 merges write, delete and read through the same digest (correct per the merge rule: one fix) and takes the highest impact. The key rates the delete variant P2. The comparison penalises this mechanically, but it reflects a correct merge, not a calibration bug.
5. **MCP OAuth / DNS rebinding.** SEC-006 shows the pack can find rebinding gaps without a dedicated item, but the check came from WEB-35 wording. A dedicated item for local AI servers would make it systematic: Host allowlist, Origin check, and behaviour when bound to 0.0.0.0.
