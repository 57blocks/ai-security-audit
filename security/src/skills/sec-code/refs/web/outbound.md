# Card web/outbound: requests your server makes, and where it sends the user's browser

**Use when** server code fetches a URL that a user, tenant admin, stored record, IdP or third party influences (webhook targets, link previews, avatars or images by URL, import from URL, feeds, monitors, PDF/screenshot rendering, OpenGraph); when it calls a third-party or internal API with user values in the path, query or headers; when it sends webhooks; when it consumes third-party API or callback data; and when it redirects to a URL taken from the request (`next`, `returnTo`, `redirect_uri`).

## Requirements
Pick the ones this code needs and write them as task requirements.

1. **Fixed hosts stay fixed.** When the feature calls a known service, the scheme and host come from config and user values enter only as encoded path segments (`encodeURIComponent`, `quote(…, safe="")`) or query parameters (`URLSearchParams`, `params=`); IDs are validated (UUID, integer) first; JSON bodies are built by the serializer, not by string concatenation. (WEB-67)
2. **A known set of hosts is an exact allowlist.** Parse once with the URL parser the HTTP client uses and compare `hostname` (and `protocol`, `port`) for equality against the list; no `includes`, `startsWith`, `endsWith` or unanchored regex. (WEB-100, WEB-105)
3. **Arbitrary user URLs go through one guarded client.** Scheme is `https` (or `http` only where the feature needs it), no userinfo (`user@host`), port 443/80 unless the feature needs others. Every outbound call with such a URL (HEAD probes, retries, fallbacks, avatar downloads, migrations) uses that same client; none uses a bare `fetch`/`axios`/`requests`/`http.Client{}`. (WEB-37)
4. **The IP is checked at connect time and the checked IP is the one used.** Resolve the host, reject the request if any resolved address is not public unicast, and connect to that address (custom `lookup`/agent in Node, `net.Dialer.Control` in Go, a filtering adapter in Python). Checking first and letting the client resolve again allows DNS rebinding. IP literals in the URL are checked too. When an outbound proxy is in the path, the check moves to the proxy. (WEB-37, GO-08)
5. **Blocked ranges include all non-public forms:** loopback `127.0.0.0/8` and `::1`, unspecified `0.0.0.0/8` and `::`, private `10/8`, `172.16/12`, `192.168/16`, link-local and metadata `169.254.0.0/16` and `fe80::/10`, CGNAT `100.64.0.0/10`, unique-local `fc00::/7`, multicast and broadcast, and IPv6 forms that embed IPv4 (IPv4-mapped `::ffff:0:0/96`, IPv4-compatible `::/96`, NAT64 `64:ff9b::/96`, `2002::/16`, `2001::/32`). The WHATWG URL parser rewrites `[::ffff:127.0.0.1]` to `[::ffff:7f00:1]`, and `URL.hostname` keeps the brackets: strip them before `net.isIP` or an IP library, or every IPv6 literal looks like a hostname and skips the check. Use an IP library that classifies ranges (`ipaddr.js` `range()`, Python `ipaddress` `is_global`, Go `netip` with explicit prefixes) so decimal, octal and hex forms are covered. (WEB-37)
6. **Redirects are off, or each hop goes through the same guard,** with at most 3 hops and `Authorization`/`Cookie` dropped on a cross-origin hop. Node core `https.get` does not follow redirects; Python `requests` needs `allow_redirects=False`; Go's default `http.Client` follows them. (WEB-37, GO-08, PY-13)
7. **Every outbound call has a connect timeout, a total timeout and a response size cap,** read as a stream and aborted at the cap; the content type is checked before parsing. (WEB-37, WEB-125, WEB-54)
8. **Stored URLs are re-checked at fetch time,** not only when saved (webhooks, monitors, scheduled imports). (WEB-37)
9. **The fetch result reveals as little as the feature needs.** Do not return raw response bodies, internal error text or timing-distinct errors for blocked vs closed vs open targets; return a generic "could not fetch". (WEB-37)
10. **Headless browsers and HTML-to-PDF renderers on user content** block `file://` and other non-http schemes and route every sub-request through the same IP guard (request interception), or run with no network. (WEB-37, WEB-128)
11. **TLS verification stays on** (`rejectUnauthorized`, `verify=True`, no `InsecureSkipVerify`); internal CAs are added as a CA bundle. Credentials and user data go over `https`/TLS only. (WEB-47, WEB-121)
12. **Webhooks you send** use a target URL that passed 2–8 at save and send time, carry an HMAC-SHA256 signature over timestamp + raw body with a per-subscription random secret (so receivers can reject replays), contain no internal tokens or other tenants' data, and retry a bounded number of times. (WEB-37, WEB-46, WEB-47)
13. **User values in outbound headers** are rejected when they contain CR, LF or NUL. (WEB-65)
14. **Third-party data is untrusted input.** Parse responses and callbacks with a schema; encode them at each sink (SQL, HTML, paths, shell); confirm payment, KYC or identity outcomes server-to-server with the vendor API or a verified webhook, never from values the user's browser relays (`?status=success`). (WEB-125)
15. **Redirect targets from the request are same-origin paths or an exact allowlist.** Parse with a base (`new URL(next, APP_URL)`), require `origin` equal to the app's (or one in the list), and redirect to the parsed `pathname + search + hash`; anything else falls back to `/`. A check that the value "starts with `/`" is not enough (`//evil.test`, `/\evil.test`). OAuth `redirect_uri` is matched exactly against registered values. (WEB-17, WEB-100, WEB-14)

## Template
```text
guardedFetch(rawUrl):
  u = parseURL(rawUrl)                                   # the client's own parser
  require u.scheme in ALLOWED_SCHEMES and not u.username and not u.password
  require u.port in ALLOWED_PORTS
  [require u.hostname in HOST_ALLOWLIST]                 # 2  when the feature has a known set
  client = http(lookup = resolveAll + rejectNonPublic,   # 4 5  check and connect to the same IP
                redirects = none,                        # 6  or re-run guardedFetch per hop, max 3
                connectTimeout = 3s, totalTimeout = 10s) # 7
  resp = client.get(u)
  body = readAtMost(resp, MAX_BYTES)                     # 7
  return parseWithSchema(body)                           # 14

safeRedirect(next):
  u = parseURL(next, base = APP_URL)
  return (u.origin == APP_ORIGIN) ? u.pathname + u.search + u.hash : "/"   # 15
```

## Wrong vs right
```js
// Wrong: any scheme, any host, follows redirects into the internal network, no limits
const r = await fetch(req.body.url);

// Right (Node core https + ipaddr.js): public unicast only, checked IP is the dialed IP
import https from "node:https"; import dns from "node:dns"; import net from "node:net"; import ipaddr from "ipaddr.js";
const isPublic = (ip) => ipaddr.process(ip).range() === "unicast";   // process() unwraps ::ffff:a.b.c.d
function lookup(host, opts, cb) {
  dns.lookup(host, { ...opts, all: true }, (err, addrs) => {
    if (err) return cb(err);
    if (!addrs.every((a) => isPublic(a.address))) return cb(new Error("blocked address"));
    opts.all ? cb(null, addrs) : cb(null, addrs[0].address, addrs[0].family);
  });
}
const u = new URL(req.body.url);
const host = u.hostname.replace(/^\[|\]$/g, "");
if (u.protocol !== "https:" || u.username || u.password || (net.isIP(host) && !isPublic(host))) throw new Error("bad url");
const out = https.get(u, { lookup }, (res) => { /* no redirect following; stream with a byte cap */ });
out.setTimeout(5000, () => out.destroy(new Error("timeout")));
```
IP literals skip `lookup`, which is why the literal is checked separately. The `timeout` option alone only emits an event; `destroy` is what aborts.

## Negative tests to write
- `http://127.0.0.1/`, `http://localhost./`, `http://[::1]/`, `http://[::ffff:127.0.0.1]/`, `http://2130706433/`, `http://169.254.169.254/latest/meta-data/`, `http://100.64.0.1/`, `http://[fd00::1]/`, `http://[fe80::1]/`, `http://[::ffff:7f00:1]/`, `http://[::127.0.0.1]/`, `http://[64:ff9b::7f00:1]/`, `http://[::]/` → blocked.
- A hostname whose resolver returns an IPv4-mapped or other IPv6 form of a private address, or a mix of public and private addresses → blocked.
- A hostname that resolves to `127.0.0.1` (test resolver or `localtest.me`-style fixture) → blocked at connect time.
- A public URL that 302-redirects to `http://127.0.0.1:<port>/canary` → the local listener receives nothing.
- `file:///etc/passwd`, `gopher://…`, `https://user:pass@host/` → rejected; a webhook saved with a public host that later resolves privately → blocked at send time.
- A response larger than the cap or slower than the timeout → aborted with a generic error.
- Redirect parameter `//evil.test`, `/\evil.test`, `https://app.example.com.evil.test`, `javascript:alert(1)` → redirect to `/`.
- A user value with `%2F..%2F` or `&role=admin` in a path or query segment of an internal call → the internal mock receives it encoded inside one segment.

Framework specifics (axios/undici agents, `requests` adapters, Go dialers, Next.js `remotePatterns` and redirects, Spring `RestTemplate`): your `fw-*` file, section "outbound".
