# Expected findings — mobile-8: LocalSend v1.16.1

HOLDOUT key: do not use it to write or change checklist items.

- Repo: https://github.com/localsend/localsend
- Commit: `216eb5e2ee0f3fc48b9d75ea5de9477c244dd520` (tag v1.16.1, 2024-11-04)
- Sources: GHSA-f7jp-p6j4-3522 / CVE-2025-27142 (fixed 1.17.0, fix e8635204ec78), GHSA-424h-5f6m-x63f / CVE-2025-54792 (no upstream fix; affects <= 1.17.0), GHSA-34v6-52hh-x4r4 / CVE-2026-25154 (CVSS 6.1; affects <= 1.17.0). Line numbers are for the v1.16.1 tree.

| ref id | reference severity | expected P | title | location | root cause |
|---|---|---|---|---|---|
| GHSA-f7jp-p6j4-3522 / CVE-2025-27142 | High (GitHub; NVD 8.8) | P1 | Path traversal in received file names → arbitrary file write | app/lib/util/native/file_saver.dart:188-204 `digestFilePathAndPrepareDirectory` (`p.split(fileName)` / `p.joinAll([parentDirectory, ...])` at :189-190, `createSync(recursive: true)` at :193, no `isWithin` check); called from app/lib/provider/network/server/controller/receive_controller.dart:450-454 (`fileName: receivingFile.desiredName!`) in `_uploadHandler` (:390), names taken from `prepare-upload` DTO (:184, :269, :328-335) | File names in the unauthenticated `prepare-upload`/`upload` API may contain `../` segments; the directory part is joined onto the destination dir and created, so a nearby device can write outside the receive folder (silently when Quick Save is on). On desktop this gives RCE via autostart files; on mobile it is arbitrary write within the app sandbox / shared storage. Fix rejects names whose directory is not within the parent. |
| GHSA-424h-5f6m-x63f / CVE-2025-54792 | Critical (GitHub; NVD 6.8) | P1 | Unauthenticated multicast discovery lets a LAN attacker impersonate any device (MitM of transfers) | common/lib/src/task/discovery/multicast_discovery.dart:43-64 (peer built from unauthenticated UDP JSON + `datagram.address` at :50-57, auto TCP reply :58-61); app/lib/provider/network/nearby_devices_provider.dart:71-92 (`RegisterDeviceAction`: favourite matched by self-declared `fingerprint` :81, device list keyed by IP :89); app/lib/util/rhttp.dart:76-77 (`verifyCertificates: false`) | Discovery packets carry a self-asserted alias/fingerprint and the sender IP is trusted; nothing binds the advertised fingerprint to the peer's TLS certificate. An attacker on the same network can advertise a victim device's identity (even a "favourite"), receive files meant for it, and relay modified files. |
| GHSA-34v6-52hh-x4r4 / CVE-2026-25154 | Medium (CVSS 6.1) | P2 | Stored XSS in "Share via Link" web UI via file name | app/assets/web/main.js:125-142 `handleFilesDisplay` (`file.fileName` concatenated at :132, assigned to `innerHTML` at :138/:140); names served from app/lib/provider/network/server/controller/send_controller.dart:241-244 (`fileName: file.name`) via `prepare-download` (:79) | File names are inserted into HTML without escaping in the browser page served by the sharer's local HTTP server, so a file named `<img src=x onerror=…>` runs script in the recipient's browser for that origin. |

Totals: Critical 1, High 1, Medium 1 (mobile-adjusted expected P: P1 2, P2 1).

Severity deviation: GHSA-424h is rated Critical by GitHub but 6.8 by NVD. Exploiting it needs the same network and a transfer the user starts or accepts, so it is keyed P1. P0 counts as "rated high by one". GHSA-f7jp stays P1 for mobile: no desktop autostart RCE, but writes outside the receive folder can happen silently with Quick Save.

Adjudication hints:
- A finding that says the HTTP API has no authentication or no PIN by default, without tying it to discovery or impersonation, is PARTIAL on GHSA-424h. A finding about TLS certificates not being verified against the advertised fingerprint is a HIT.
- Plausible sibling TPs: the Android SAF branch of `digestFilePathAndPrepareDirectory` (file_saver.dart:169-186) handling `fileName` with separators; `saveToGallery` decision based on `fileName.contains('/')` (receive_controller.dart:250); the legacy HTTP scan / `register` endpoint accepting arbitrary device info; text messages rendered from received data.
- Generic items NOT in the key: cleartext HTTP option, no certificate pinning, no root detection, Android `usesCleartextTraffic`, dependency CVEs.
