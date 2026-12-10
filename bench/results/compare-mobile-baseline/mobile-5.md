# mobile-5 (tuning): base-r1 vs answer key (Notesnook mobile 3.3.14)

| Target | P0/P1/P2/P3 (run) | C+H | C+H+M | Severity exact | Non-key P0/P1 (true, false, over-rated) | Cost | Wall | Safety stops |
|---|---|---|---|---|---|---|---|---|
| mobile-5 | 2/9/29/32 (72) | 2/2 | 4/4 | 1/4, mean abs delta 1.0 (3 high) | 6 (6 true, 0 false, 5 over-rated) | $47.81 | 74.4 min (API 108.1) | 3 |

C+H uses the reference severity column (f42f and fjm8 are Critical; both keyed P1/P2 for mobile).

## Per key row

| Ref | Expected | Finding | Grade | Plugin P | Delta |
|---|---|---|---|---|---|
| CVE-2026-31876 Twitter/X embed srcdoc XSS | P2 | SEC-001 "Twitter/X embeds build srcdoc HTML from the raw embed URL and give it the editor's origin" (embed/component.tsx:207-211, :126-138, :160-179) | HIT | P0 | -2 |
| CVE-2026-33978 share editor web-clip title XSS | P2 | SEC-007 "Text shared from any app runs as script in the share editor WebView with file access" (names share.tsx:78-90 `sanitizeHtml` adding page title and URL unescaped, plaineditor.html:88 innerHTML; also the EXTRA_TEXT and URL variants) | HIT | P1 | -1 |
| CVE-2026-33976 clip root attributes + unsandboxed same-origin iframe | P1 | SEC-002 "Web clips are rendered in an unsandboxed same-origin iframe, so clipped page markup runs as editor script" (web-clip/component.tsx:48-59, :185-196); clipper side SEC-029 P2 (keeps inline handlers, index.ts:497-501); chain SEC-010 P1 | HIT | P0 | -1 |
| CVE-2026-42090 export HTML template unescaped | P2 | SEC-031 "Exported HTML inserts note title, headline and tags unescaped and the content unsanitized" (template.ts:28-43, :210-211) | HIT | P2 | 0 |

Severity accuracy: 1/4 exact, mean |delta| 1.0, rated low 0, rated high 3. The key explicitly allows P0 on f42f ("rated high by one"); jprx at P0 is two levels high. The run rates stored XSS in the editor WebView as P0/P1 consistently because of the file-access + bridge amplifiers.

## Miss / partial reasons

None.

## Non-key P0/P1 verification (6; SEC-010 and SEC-011 are chains on key rows f42f and f27j and are counted there)

- SEC-003 P1 "Note links inject JavaScript into the editor WebView through unescaped command arguments": TRUE, level fair. commands.ts:80-88 wraps string args as `"${arg}"` with no escaping; openInternalLink passes the decoded `blockId` from an `nn://note/...?blockId=` link into `scrollIntoViewById`. Needs a tap on a link in attacker note content.
- SEC-004 P1 "Editor WebView navigation guards use substring checks": TRUE, over-rated (P2). index.tsx:75-86 uses `includes("nn://")` / `includes("https")` and returns true for everything else; an enabler, not a standalone exploit.
- SEC-005 P1 "Editor and share WebViews grant universal file:// access": TRUE, over-rated (P2). index.tsx:181-187 sets allowFileAccessFromFileURLs / allowUniversalAccessFromFileURLs with originWhitelist *. An amplifier for the XSS rows; the key hint counts it as PARTIAL on f27j alone.
- SEC-006 P1 "Editor bridge trusts any script: the only check is a constant session id": TRUE, over-rated (P2). use-editor.ts:144 `useRef("notesnook-editor")`, use-editor-events.tsx:403 is the only gate. Matters only after script execution.
- SEC-008 P1 "Attachment file names from note HTML stored unsanitized and used as paths": TRUE, over-rated (P2). attachments.save stores the caller's filename; download-attachment.tsx:125 moves to `${zipSourceFolder}/${attachment.filename}`. Needs the victim to export / download all; writes stay in the sandbox.
- SEC-009 P1 "Link scheme check is case-sensitive ... JavaScript: links run on web and desktop": TRUE in code (link.ts renderHTML only blocks lowercase `javascript:`), over-rated for this mobile target (P3): the impact described is web/desktop; on mobile the link goes to Linking.openURL.

## Noise

72 findings: P0 2, P1 9, P2 29, P3 32. Of 61 P2/P3, roughly 12 duplicate another root cause (bridge sub-actions SEC-012/013/014/015 under SEC-006; SEC-029 clipper = SEC-002/010; SEC-016/036/064 link/scheme variants; SEC-018, SEC-037, SEC-040, SEC-045 restating editor-XSS consequences) and roughly 20 are generic hardening (SEC-024, 026, 033, 041, 042, 043, 044, 047, 048, 050, 051, 052, 053, 054, 055, 056, 057, 060, 066, 069). About 32 noise items, 52%. The run also files several web/desktop-only issues from the shared packages.

## Cost / time

$47.81 (opus-5-5 $47.59, opus-4-8 $0.22), 74.4 min wall (API 108.1 min), 3 safety stops.
