#!/usr/bin/env python3
"""Mask secret values in text, so they never reach an agent transcript, a finding or a report.

Usage:
  git show <commit>:<path> | python3 redact.py
  git log -p -- <path> | python3 redact.py
  sed -n '40,60p' <file> | python3 redact.py
  python3 redact.py <file> [<file> ...]

Each secret is replaced by `<first 4 chars>…[redacted N chars, sha256 <8 hex>]`: enough to tell two
secrets apart and to match a gitleaks fingerprint, not enough to use one. check_report.py imports
find_secrets() to reject reports and findings that still hold a secret value.
"""

import hashlib
import math
import re
import sys

# Known token formats (prefix + body)
TOKEN_PATTERNS = [
    r"AKIA[0-9A-Z]{16}", r"ASIA[0-9A-Z]{16}",                       # AWS access key ids
    r"gh[pousr]_[A-Za-z0-9]{30,}", r"github_pat_[A-Za-z0-9_]{40,}",  # GitHub
    r"glpat-[A-Za-z0-9_\-]{20,}",                                    # GitLab
    r"xox[abposr]-[A-Za-z0-9\-]{10,}",                               # Slack
    r"sk-(?:proj-|ant-)?[A-Za-z0-9_\-]{20,}",                        # OpenAI / Anthropic style
    r"(?:sk|rk|pk)_(?:live|test)_[A-Za-z0-9]{16,}",                  # Stripe
    r"AIza[0-9A-Za-z_\-]{35}",                                       # Google API key
    r"ya29\.[0-9A-Za-z_\-]{20,}",                                    # Google OAuth access token
    r"eyJ[A-Za-z0-9_\-]{10,}\.eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}",  # JWT
    r"SG\.[A-Za-z0-9_\-]{16,}\.[A-Za-z0-9_\-]{16,}",                 # SendGrid
    r"npm_[A-Za-z0-9]{36}", r"pypi-[A-Za-z0-9_\-]{40,}",
    r"(?<=Basic )[A-Za-z0-9+/]{12,}={0,2}", r"(?<=Bearer )[A-Za-z0-9._\-]{16,}",  # HTTP auth headers
    r"(?:0x)?[0-9a-fA-F]{64}(?![0-9a-fA-F])",                         # raw 32-byte keys (EVM private keys, seeds)
]
# "-" before a token is part of a longer word, except as the prefix of a removed diff line (git log -p)
TOKEN = re.compile(r"(?m)(?:(?<![A-Za-z0-9_\-])|(?<=^-)|(?<=^--)|(?<=^ -))(?:" + "|".join(TOKEN_PATTERNS) + r")")
# key = value / key: value / "key": "value" where the key names a secret
ASSIGN = re.compile(
    r"""(?ix)
    (?:(?P<param>(?<=[?&]))|(?<![?&]))
    (?P<key>\b[A-Za-z0-9_.\-]*?(?:secret|passw(?:or)?d|pwd|passphrase|token|api[_\-]?key|apikey|access[_\-]?key|
         private[_\-]?key|credentials?|auth|signing[_\-]?key|keystore[_\-]?pass(?:word)?|store[_\-]?pass(?:word)?|
         key[_\-]?pass(?:word)?|connection[_\-]?string|sas|sig|accountkey|instrumentationkey|mnemonic|seed)
         (?:[_\-]?(?:key|value|token|secret|string))?)
    (?P<sep>["']?\s*(?:(?::\s*[A-Za-z_][\w.<>\[\]?]*\??\s*)?(?:=>|=)|:)(?(param)|\s*))
    (?:"(?P<dq>(?:[^"\\\n]|\\.){4,}?)"|'(?P<sq>(?:[^'\\\n]|\\.){4,}?)'|(?P<uval>[^\s"',;}{)]{4,}))""")
# A query parameter followed by a space is empty: in "GET /config?token= (handler.ts:82)" the rest is prose
# A quoted value is taken whole, spaces included: a passphrase or a 12-word mnemonic is one value
# A type annotation between the name and "=" is skipped (let apiKey: String = "…", val token: String? = "…")
# the key must end with the secret word (or a short suffix such as _key): "tokenizer", "designDoc" and
# "AuthService" are not secret names
# Gradle / Groovy style: storePassword "value", keyPassword 'value'
SPACED = re.compile(r"""(?i)(?P<key>\b[A-Za-z0-9_]*(?:password|secret|token|apikey|api_key)[A-Za-z0-9_]*\s+)(?:"(?P<dq>(?:[^"\\\n]|\\.){4,})"|'(?P<sq>(?:[^'\\\n]|\\.){4,})')""")
# XML and plist: <AndroidSigningStorePass>v</AndroidSigningStorePass>, <string name="api_key">v</string>,
# <key>API_KEY</key><string>v</string>
_SECRET_WORD = r"(?:secret|passw(?:or)?d|pass|pwd|passphrase|token|api[_\-]?key|apikey|access[_\-]?key|private[_\-]?key|credentials?|accountkey|instrumentationkey|mnemonic|seed|connection[_\-]?string)"
XML_ELEM = re.compile(r"(?i)(?P<key><(?P<tag>[\w:.\-]*" + _SECRET_WORD + r")\b[^>]*>)(?P<val>[^<\n]{4,})(?=</(?P=tag)\s*>)")
XML_NAMED = re.compile(r"(?i)(?P<key><(?:string|item|entry|setting)\b[^>]*\bname\s*=\s*[\"'][\w.\-]*" + _SECRET_WORD
                       + r"[\w.\-]*[\"'][^>]*>)(?P<val>[^<\n]{4,})(?=</)")
XML_ATTR = re.compile(r"(?i)(?P<key><\w+\b[^>]*\b(?:name|key)\s*=\s*[\"'][\w.\-]*" + _SECRET_WORD
                      + r"[\w.\-]*[\"'][^>]*?\bvalue\s*=\s*(?P<q>[\"']))(?P<val>(?:(?!(?P=q))[^\n]){4,})(?=(?P=q))")
PLIST = re.compile(r"(?i)(?P<key><key>[^<]*" + _SECRET_WORD + r"[^<]*</key>\s*<string>)(?P<val>[^<\n]{4,})(?=</string>)")
HEX64 = re.compile(r"(?:0x)?[0-9a-fA-F]{64}")
KEY_BEFORE = re.compile(r"(?i)(private|secret|seed|mnemonic|key)\W{0,20}$")
# Secrets inside connection strings and URLs
INLINE = re.compile(r"(?i)(?P<key>(?:AccountKey|SharedAccessKey|Password|Pwd|sig|InstrumentationKey)=)(?P<val>[^;&\s\"']{6,})")
URL_CRED = re.compile(r"(?P<key>[a-z][a-z0-9+.\-]*://[^:/\s@]+:)(?P<val>[^@\s/]{4,})(?=@)")
PEM = re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?(?:-----END [A-Z0-9 ]*PRIVATE KEY-----|\Z)", re.S)
# Values that are not secrets: placeholders, references to variables, booleans
NOT_SECRET = re.compile(
    r"(?ix)^(?:\$\{?[A-Za-z_]|%\(|\{\{|<|process\.env|os\.environ|getenv|env\(|true$|false$|null$|none$|undefined$|"
    r"(?:\.{3}|…)(?:&[\w.\-]+=(?:\.{3}|…))*`?$|x{4,}|\*{3,}|changeme|example|placeholder|your[_\-]|dummy|redacted|test$|secret$|password$)")
# Paths and URLs after a secret-looking key name are references, not values (secrets inside URLs are URL_CRED)
# Only identifiable references are exempt: a URL, a ./ ../ ~/ path, or a relative path ending in a file
# extension, or a file name with a line number (onboarding.controller.ts:82), in brackets or not. A bare
# slash-containing literal is not (an AWS secret access key may contain "/").
PATH_LIKE = re.compile(r"(?i)^(?:[a-z][a-z0-9+.\-]*://|\.{1,2}/|~/)|^[\w.\-]+(?:/[\w.\-]+)+\.[a-z]{1,5}(?::\d+(?:-\d+)?)?$"
                       r"|^[(\[]?[\w.\-]+(?:/[\w.\-]+)*\.[a-z]{1,5}:\d+(?:-\d+)?[)\],]*$")
MNEMONIC = re.compile(r"^(?:[a-z]{3,8}\s+){11,23}[a-z]{3,8}$")


def _not_value(v):
    return bool(NOT_SECRET.search(v) or PATH_LIKE.search(v) or "…[redacted" in v)


def mask(value):
    """A short value shows nothing of itself: four characters of an eight-character password are half of it."""
    # no digest for short values either: an unsalted hash of a 4-digit PIN is recovered in 10,000 guesses
    if len(value) < 16:
        return f"…[redacted {len(value)} chars]"
    h = hashlib.sha256(value.encode()).hexdigest()[:8]
    # no prefix for short values or phrases (the first letters of a passphrase or mnemonic are part of the secret)
    prefix = value[:4] if len(value) >= 16 and not re.search(r"\s", value) else ""
    return f"{prefix}…[redacted {len(value)} chars, sha256 {h}]"


def _entropy(v):
    counts = {c: v.count(c) for c in set(v)}
    return -sum(n / len(v) * math.log2(n / len(v)) for n in counts.values())


def redact(text):
    text = PEM.sub(lambda m: "-----BEGIN PRIVATE KEY----- …[redacted private key block] -----END PRIVATE KEY-----", text)

    def assign(m):
        v = _val(m)
        if _not_value(v):
            return m.group(0)
        q = _quote(m)
        return m.group("key") + m.group("sep") + q + mask(v) + q

    for rx in (XML_ELEM, XML_NAMED, XML_ATTR, PLIST):
        text = rx.sub(lambda m: m.group("key") + (m.group("val") if _not_value(m.group("val")) else mask(m.group("val"))), text)
    text = ASSIGN.sub(assign, text)
    text = INLINE.sub(lambda m: m.group("key") + (m.group("val") if "…[redacted" in m.group("val") else mask(m.group("val"))), text)
    text = SPACED.sub(lambda m: m.group("key") + _quote(m) + (
        _val(m) if _not_value(_val(m)) else mask(_val(m))) + _quote(m), text)
    text = URL_CRED.sub(lambda m: m.group("key") + mask(m.group("val")), text)
    # Every 64-hex value is masked here (a .key file may hold a bare private key with no name before it);
    # only find_secrets() lets plain hashes through, where reports cite commits and digests
    text = TOKEN.sub(lambda m: mask(m.group(0)), text)
    return text


def _val(m):
    """The value of an ASSIGN or SPACED match, quoted with either quote (the other one may appear inside)."""
    for g in ("dq", "sq", "uval"):
        if g in m.re.groupindex and m.group(g) is not None:
            return m.group(g)
    return ""


def _quote(m):
    if m.group("dq") is not None:
        return '"'
    if m.group("sq") is not None:
        return "'"
    return ""


def _plain_hash(text, m):
    """A 64-hex value is usually a commit, content hash or tx id: a secret only with a key name just before it."""
    return bool(HEX64.fullmatch(m.group(0))) and not KEY_BEFORE.search(text[max(0, m.start() - 30):m.start()])


def find_secrets(text):
    """Secret-looking values left in text (already-masked values are ignored)."""
    found = []
    # each private key block on its own: one redacted block does not excuse another
    for m in PEM.finditer(text):
        if "…[redacted private key block]" not in m.group(0):
            found.append("private key block")
    for m in TOKEN.finditer(text):
        tok = m.group(0)
        # a 64-hex value is often a commit, hash or tx id in reports: only flag it when a key name is near
        if _plain_hash(text, m):
            continue
        # after Basic/Bearer, prose such as "Bearer accessTokenFromStorage" is not a token: need a digit
        if text[max(0, m.start() - 7):m.start()].rstrip().endswith(("Basic", "Bearer")) and not re.search(r"\d", tok):
            continue
        found.append(tok[:4] + "…")
    for rx in (ASSIGN, INLINE, SPACED, XML_ELEM, XML_NAMED, XML_ATTR, PLIST):
        for m in rx.finditer(text):
            v = _val(m) if rx in (ASSIGN, SPACED) else m.group("val")
            if _not_value(v):
                continue
            # a seed phrase assigned to a key: 12-24 lowercase words
            if MNEMONIC.match(v.strip()):
                found.append(f"{m.group('key')}=<mnemonic>")
            # reports name things; flag only values that look generated: long, mixed letters and digits, high entropy
            elif len(v) >= 16 and re.search(r"\d", v) and re.search(r"[A-Za-z]", v) and _entropy(v) >= 3.5:
                found.append(f"{m.group('key').strip()}=…")  # the key name only: the error output must not leak the value
    # credentials inside URLs (scheme://user:password@host) need no key name
    for m in URL_CRED.finditer(text):
        if not _not_value(m.group("val")):
            found.append(m.group("key").split("://")[0] + "://…:…@")
    return found


def main():
    if len(sys.argv) > 1:
        for path in sys.argv[1:]:
            with open(path, encoding="utf-8", errors="replace") as fh:
                sys.stdout.write(redact(fh.read()))
    else:
        sys.stdout.write(redact(sys.stdin.read()))


if __name__ == "__main__":
    main()
