#!/usr/bin/env python3
"""Mask secret values in text, so they never reach an agent transcript, a finding or a report.

Usage:
  python3 redact.py [--lines A,B] <file> [<file> ...]
  git show <commit>:<path> | python3 redact.py --name <path>
  git log -p -- <path> | python3 redact.py            (not with --graph)

Two modes, chosen from the file name (an argument, --name, or the headers of a diff):
  strict  files that exist to hold secrets or settings (.env*, signing properties, credential JSON, .npmrc,
          *.tfvars, ...; see is_secret_file). Every value is masked; what is shown is structure, true / false /
          null / ${VAR}, and names that look like names. A line that is not understood is masked whole. Key
          material (*.pem, *.jks, id_rsa, ...) shows nothing but its size. --strict forces this mode. Input
          without a name that looks like an env file is strict too.
  text    everything else. Known token formats, literals tied to a secret-looking name and (outside source
          code, where an unquoted word is an expression) unquoted values are masked, then whatever gitleaks
          finds. This mode can miss a secret: it recognises formats. Pass the name, so a secret-bearing file
          never falls into it and source code stays readable.

A secret is replaced by `…[redacted N chars, sha256 <8 hex>]`, after its first 4 characters in text mode or
when it is a known token format: enough to tell two secrets apart, not enough to use one. check_report.py
imports find_secrets() to reject reports and findings that still hold a secret value.
"""

import argparse
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile

# ---------- patterns ----------
TOKEN_PATTERNS = [
    r"AKIA[0-9A-Z]{16}", r"ASIA[0-9A-Z]{16}",                       # AWS access key ids
    r"gh[pousr]_[A-Za-z0-9]{30,}", r"github_pat_[A-Za-z0-9_]{40,}",  # GitHub
    r"glpat-[A-Za-z0-9_\-]{20,}",                                    # GitLab
    r"xox[abposr]-[A-Za-z0-9\-]{10,}",                               # Slack
    r"https://hooks\.slack\.com/(?:services|workflows|triggers)/[A-Za-z0-9/_\-]{20,}",  # Slack webhook URL
    r"SK[0-9a-f]{32}(?![0-9a-fA-F])",                                # Twilio API key secret id
    r"AGE-SECRET-KEY-1[0-9A-Z]{58}",                                 # age
    r"shp(?:at|ca|pa|ss)_[a-fA-F0-9]{32}",                           # Shopify
    r"sk-(?:proj-|ant-)?[A-Za-z0-9_\-]{20,}",                        # OpenAI / Anthropic style
    r"(?:sk|rk|pk)_(?:live|test)_[A-Za-z0-9]{16,}",                  # Stripe
    r"AIza[0-9A-Za-z_\-]{35}",                                       # Google API key
    r"ya29\.[0-9A-Za-z_\-]{20,}",                                    # Google OAuth access token
    r"eyJ[A-Za-z0-9_\-]{10,}\.eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}",  # JWT
    r"SG\.[A-Za-z0-9_\-]{16,}\.[A-Za-z0-9_\-]{16,}",                 # SendGrid
    r"npm_[A-Za-z0-9]{36}", r"pypi-[A-Za-z0-9_\-]{40,}",
    r"suiprivkey1[a-z0-9]{50,}", r"S[A-Z2-7]{55}(?![A-Za-z0-9])",    # Sui and Stellar secret keys
    r"(?<=Basic )[A-Za-z0-9+/]{12,}={0,2}", r"(?<=Bearer )[A-Za-z0-9._\-]{16,}",  # HTTP auth headers
    r"(?:0x)?[0-9a-fA-F]{64}(?![0-9a-fA-F])",                         # raw 32-byte keys (EVM private keys, seeds)
]
# "-" before a token is part of a longer word, except as the prefix of a removed diff line (git log -p)
TOKEN = re.compile(r"(?m)(?:(?<![A-Za-z0-9_\-])|(?<=^-)|(?<=^--)|(?<=^ -))(?:" + "|".join(TOKEN_PATTERNS) + r")")
HEX64 = re.compile(r"(?:0x)?[0-9a-fA-F]{64}")
# what makes a 64-hex value a key and not a commit, content hash, transaction id or typehash
KEY_BEFORE = re.compile(r"(?i)(?:(?:private|secret|seed|mnemonic|signing|signer|deployer)\w*[ _\-]?(?:key)?\W{0,6}"
                        r"|(?<!public)(?<!public[ _\-])(?<!storage)(?<!storage[ _\-])(?<!cache)(?<!cache[ _\-])\bkey[\"']?\s*[=:]\s*[\"']?)$")
# what says the opposite, in source code: there a 64-hex value is masked unless its line calls it a hash or a slot
HASH_NEAR = re.compile(r"(?i)hash|slot|topic|digest|checksum|sha_?\d|root|integrity|merkle|commit|event|salt|keccak|selector|domain|genesis|order|prime|modul|curve|\bid\b|txid")
PEM = re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?(?:-----END [A-Z0-9 ]*PRIVATE KEY-----|\Z)", re.S)
BASE64_LINE = re.compile(r"(?m)^(?P<pre>[ +\-]{0,2}[ \t]*[\"']?)(?P<val>(?=[A-Za-z0-9+/]{48})(?=[a-z+/]*[A-Z0-9])(?=[A-Z0-9+/]*[a-z])(?=[A-Za-z]*[0-9+/])[A-Za-z0-9+/]{48,}={0,2})"
                         r"(?=(?:\\n)?[\"',]*[ \t]*$)")
KEY_BYTES = re.compile(r"\[\s*(?:\d{1,3}\s*,\s*){63}\d{1,3}\s*,?\s*\]")  # a Solana keypair: 64 byte values
BASE58_KEY = re.compile(r"(?<![1-9A-HJ-NP-Za-km-z])[1-9A-HJ-NP-Za-km-z]{87,88}(?![1-9A-HJ-NP-Za-km-z])")
PHRASE = re.compile(r"""(?<=["'`])(?:[a-z]{3,8} ){11,23}[a-z]{3,8}(?=["'`])""")
MNEMONIC = re.compile(r"^(?:[a-z]{3,8}\s+){11,23}[a-z]{3,8}$")

# Words that make a name the name of a secret. "pass" counts as a whole word only (DB_PASS, dbPass; not bypass, passport)
WORD = (r"(?:secret|passw(?:or)?d|pwd|passphrase|token|api[_\-]?key|apikey|access[_\-]?key|private[_\-]?key|client[_\-]?key|credentials?|"
        r"auth|signing[_\-]?key|keystore[_\-]?pass|store[_\-]?pass|key[_\-]?pass|connection[_\-]?string|accountkey|instrumentationkey|"
        r"mnemonic|seed|(?<![A-Za-z0-9])(?:sas|sig)|(?:(?<![A-Za-z])pass|(?-i:Pass))(?![a-z]))")
# the name must end with the word or a short suffix: "tokenizer", "designDoc" and "AuthService" are not secret names
KEY = r"(?P<key>(?<!\w)[\w.\-]{0,60}?" + WORD + r"(?:[_\-]?(?:key|value|token|secret|string|data|phrase|[0-9]{1,2}))?s?(?![A-Za-z0-9]))"
# Each character of a value has one way to match: an escape pair or a plain character, so a literal full of escaped
# quotes is matched in linear time (an earlier form let every \" match two ways: exponential, SEC-005). A lone
# backslash ("C:\\dir\\") is taken only right before a quote that ends the value, one followed by , ; ) ] } or the
# end of the line; a check of a few characters, not a scan of the rest of the line for another quote.
_LONE_BACKSLASH = r"\\(?=(?P=lq)[ \t]*(?:[,;)\]}]|\r?\n|$))"
LITERAL = (r"""(?P<lq>\\?["'`]|\"{3}|'{3})(?P<val>(?:(?!(?P=lq))(?:\\[^\n]|[^\\\n]))+?(?:""" + _LONE_BACKSLASH
           + r")?|" + _LONE_BACKSLASH + r")(?=(?P=lq))")
# A literal tied to a secret name on one line: password = "x", config["password"] = 'x', define('DB_PASSWORD', 'x'),
# process.env.JWT_SECRET || "x", const p: &str = "x", setPassword("x"), storePassword "x"
LINK = re.compile(r"(?i)" + KEY + r"""(?P<mid>\\?["'`]?\]?(?:[ \t]*|[^"'`{};\n]{0,80}?(?:[,(=:|?]|\bor)[ \t]*(?:(?:\(\w\)|[\[(])[ \t]*)?)(?:(?:@|[bruf]{1,2})(?=["'`]))?)""" + LITERAL)
# name/value pairs: Kubernetes and ECS env entries, appsettings lists; the pair may span two lines of a diff
PAIR = re.compile(r"(?i)(?P<key>\b(?:name|key|id)[\"']?[ \t]*[:=][ \t]*[\"']?[\w.\-]{0,60}?" + WORD + r"[\w.\-]{0,20}[\"']?[ \t]*,?[ \t]*(?:\r?\n[ +\-]{0,2}[ \t]*)?"
                  r"[\"']?value[\"']?[ \t]*[:=][ \t]*[\"']?)(?P<val>[^\"'\n]+)")
PARAM = re.compile(r"(?i)(?P<key>[?&][\w.\-]{0,60}?" + WORD + r"=)(?P<val>[^\s&\"'<>`)]+)")
UNQUOTED = re.compile(r"(?i)(?<![?&])" + KEY + r"(?P<sep>\\?[\"']?\]?[ \t]*(?:=>|:=|={1,2}|:(?!:))[ \t]*)(?P<val>[^\s\"'`][^\n]*)")
BLOCK = re.compile(r"(?im)^(?P<key>(?P<ind>[ +\-]?[ \t]*)(?:- )?[\w.\-]{0,60}?" + WORD + r"[\w.\-]{0,20}[ \t]*:[ \t]*[|>][+\-\d]*[ \t]*\n)(?P<val>(?:(?P=ind)[ \t]+\S[^\n]*(?:\n|\Z))+)")
COMMAND = re.compile(r"(?im)(?P<key>(?<!\w)--?[\w\-]{0,40}?" + WORD + r"[\w\-]{0,12}(?:=|[ \t]+)[\"']?|^[ +\-]?[ \t]*(?:ENV|ARG)[ \t]+\w*?" + WORD
                     + r"\w{0,12}[ \t]+[\"']?|\bIDENTIFIED[ \t]+BY[ \t]+[\"']?)(?P<val>[^\s\"'\-][^\s\"']*)")
TF_DEFAULT = re.compile(r"(?i)(?P<key>\bvariable[ \t]+\"[\w\-]{0,60}?" + WORD + r"[\w\-]{0,20}\"\s*\{[^}]{0,400}?\bdefault[ \t]*=[ \t]*\")(?P<val>[^\"\n]+)")
_XW = r"[\w:.\-]{0,60}?" + WORD
# The value starts and ends on a non-space: the spaces before it belong to the tag and those after it to the
# closing tag, each matched one way only. A value that could start or end inside whitespace made a long run of spaces
# take cubic time (SEC-006)
XML_ELEM = re.compile(r"(?i)(?P<key><(?P<tag>" + _XW + r"[\w\-]{0,12})(?:\s[^<>]{0,300})?>\s*(?:<!\[CDATA\[\s*)?)(?P<val>[^<\s](?:[^<]{0,3998}?[^<\s])?)(?=(?:\s*\]\]>)?\s*</(?P=tag)\s*>)")
XML_NAMED = re.compile(r"(?i)(?P<key><(?:string|item|entry|setting|property)\b[^<>]{0,300}?\bname\s*=\s*[\"']" + _XW + r"[\w.\-]{0,30}[\"'][^<>]{0,300}>)(?P<val>[^<]{1,4000})(?=</)")
XML_TAG = re.compile(r"""<[A-Za-z](?:[^<>"']|"[^"<]{0,2000}"|'[^'<]{0,2000}'){0,400}>""")
XML_NAME_ATTR = re.compile(r"(?i)\b(?:name|key|id)\s*=\s*[\"'][\w:.\-]{0,60}?" + WORD)
XML_VALUE_ATTR = re.compile(r"""(?i)(?P<key>\bvalue\s*=\s*)(?:"(?P<dq>[^"]+)"|'(?P<sq>[^']+)')""")
PLIST = re.compile(r"(?i)(?P<key><key>[^<]{0,60}?" + WORD + r"[^<]{0,30}</key>\s*(?:\n[+\-]\s*)?<(?:string|data)>)(?P<val>[^<]{1,8000})(?=</(?:string|data)>)")
INLINE = re.compile(r"(?i)(?P<key>\b(?:AccountKey|SharedAccessKey|SharedAccessSignature|Password|Pwd|sig|InstrumentationKey)=)(?P<val>[^;&\s\"']{4,})")
# scheme://user:password@host, the password up to the last "@" of the word; scheme://token@host
URL_CRED = re.compile(r"(?i)(?P<key>(?<![a-z0-9])[a-z][a-z0-9+]{1,20}://[^\s:/@\"'<>`]{0,200}:)(?P<val>(?!\d{1,5}/)[^\s\"'<>`]{1,300})(?=@[\w\[$.{])")
URL_TOKEN = re.compile(r"(?i)(?P<key>(?<![a-z0-9])(?:[a-z][a-z0-9]{1,10}\+)?https?://)(?P<val>[^\s:/@\"'<>`]{8,300})(?=@[\w\[$.{])")

MASKED = re.compile(r"\S{0,4}…\[redacted[^\]\n]*\]")
# Values that are not secrets: placeholders, references to variables, booleans
NOT_SECRET = re.compile(
    r"(?ix)^(?:\$\{|\$\(|\$[A-Z_][A-Z0-9_]*$|%\(|\{\{|<|process\.env|os\.environ|getenv|env\(|true$|false$|null$|none$|nil$|undefined$|"
    r"(?:\.{3}|…)(?:&[\w.\-]+=(?:\.{3}|…))*`?$|x{4,}|\*{3,}|changeme|example|placeholder|your[_\-]|dummy|redacted|"
    r"(?:test|user|secret|pass|passwd|password|pwd|token)$)")
# Only identifiable references are exempt as paths: a URL, a rooted or ./ ../ ~/ path, a relative path ending in a file
# extension, or a file name with a line number (onboarding.controller.ts:82), in brackets or not. A bare
# slash-containing literal is not (an AWS secret access key may contain "/").
PATH_LIKE = re.compile(r"(?i)^(?:[a-z][a-z0-9+.\-]*://[^\s@]*$|\.{1,2}/|~/|(?-i:/[a-z_\-]+(?:/[a-z_.\-]+)*/?$))|^[\w.\-]+(?:/[\w.\-]+)+\.[a-z]{1,5}(?::\d+(?:-\d+)?)?$"
                       r"|^[(\[]?[\w.\-]+(?:/[\w.\-]+)*\.[a-z]{1,5}:\d+(?:-\d+)?[)\],]*(?:\s|$)")
# Literals that sit next to a secret in code without being one: hash("password", "sha256")
ALGORITHM = re.compile(r"(?i)^(?:sha-?\d+|md5|[hrep]s\d{3}|aes[\w\-]*|utf-?8|hex|ascii|latin1|base64(?:url)?|bcrypt|argon2\w*|scrypt|pbkdf2\w*|string|text|"
                       r"required|hidden|bearer|basic|jwt|lax|strict|none|json|\W*)$")
# An unquoted expression: a call, an index, a member chain, a type, a keyword followed by something
_ID = r"[A-Za-z_$][A-Za-z_$]*\d{0,3}[A-Za-z_]*\d{0,3}"
EXPRESSION = re.compile(r"^(?:[!&*(]*" + _ID + r"(?:(?:\.|::|->|\?\.)" + _ID + r")*\s*(?:[(\[<]|::)|" + _ID + r"(?:(?:\.|::|->|\?\.)" + _ID + r")+[\s;,)}`.]*$"
                        r"|(?:await|new|async|function|typeof|not|if|return|lambda|this|self)\b"
                        r"|(?:string|str|number|int|bool|boolean|any|bytes\d*|address|uint\d*|object|void|unknown|never|required|optional)\b[\s\[\]?]*(?:[;,)}|=]|$))")
TYPE_WORD = re.compile(r"^(?:string|str|number|int|bool|boolean|any|object|required|optional|read|write)\b[\s\[\]?]*(?:[;,)}|]|$)")
CODE_EXT = re.compile(r"(?i)\.(?:[cm]?[jt]sx?|py|pyi|go|rs|java|kts?|scala|groovy|swift|mm?|[ch](?:c|pp|xx|h)?|cs|fs|vb|php|rb|dart|sol|vy|move|cairo|fc|func|tact|tolk|"
                      r"vue|svelte|astro|lua|exs?|erl|clj|hs|ml|pl|r|jl|sql|html?|cshtml|erb|css|scss)$")


# ---------- helpers ----------
def decode(data):
    """Text of a file, whatever its encoding; a BOM is dropped."""
    for bom, enc in ((b"\xff\xfe", "utf-16"), (b"\xfe\xff", "utf-16"), (b"\xef\xbb\xbf", "utf-8-sig")):
        if data.startswith(bom):
            return data.decode(enc, "replace")
    if data[:200].count(b"\0") * 3 > len(data[:200]):  # UTF-16 without a BOM: every other byte is 0 in ASCII text
        return data.decode("utf-16-le" if data[1:2] == b"\0" else "utf-16-be", "replace")
    return data.decode("utf-8", "replace")


def mask(value, prefix=True):
    """A short value shows nothing of itself: four characters of an eight-character password are half of it, and an
    unsalted hash of a 4-digit PIN is recovered in 10,000 guesses."""
    if len(value) < 16:
        return f"…[redacted {len(value)} chars]"
    h = hashlib.sha256(value.encode("utf-8", "replace")).hexdigest()[:8]
    # no prefix for phrases (the first letters of a passphrase or mnemonic are part of the secret)
    head = value[:4] if prefix and not re.search(r"\s", value) else ""
    return f"{head}…[redacted {len(value)} chars, sha256 {h}]"


def _entropy(v):
    counts = {c: v.count(c) for c in set(v)}
    return -sum(n / len(v) * math.log2(n / len(v)) for n in counts.values())


def _generated(v):
    """Reports name things: only a value that looks generated is taken for a secret there."""
    return len(v) >= 16 and bool(re.search(r"\d", v)) and bool(re.search(r"[A-Za-z]", v)) and _entropy(v) >= 3.5


def _generated_text(v):
    """The same for a quoted value that may hold several words; paths and expressions in it are references."""
    words = (w.strip(".,;:()[]") for w in v.split())
    return any(_generated(w) and not _not_value(w) and not EXPRESSION.match(w) and not re.search(r"[/*].*\.\w|^/|->|,\w+/", w) for w in words)


# In report prose an apostrophe (the token's balance) or a `quoted name` further on is no value: the literal must
# follow the name with an operator between them
TIGHT = re.compile(r"""(?i)^\\?["'`]?\]?[ \t]*(?::?[ \t]*&?\w{1,20}\??[ \t]*(?==))?(?::=|=>|={1,3}|:|\|\||\?\?|,|\()[ \t]*(?:(?:\(\w\)|[\[(])[ \t]*)?(?:@|[bruf]{1,2})?$""")


def _public(key, v):
    """Values that look generated and are public: addresses, public keys, resource names."""
    return bool(re.fullmatch(r"0x[0-9a-fA-F]{40}|[1-9A-HJ-NP-Za-km-z]{43,44}|G[A-Z2-7]{55}|arn:\S+", v)
                or re.search(r"(?i)(?:sig|auth)$", key) and HEX64.fullmatch(v) or re.search(r"(?i)seed$", key) and re.fullmatch(r"[a-z]{3,}(?:[-_][a-z0-9]{1,10})+", v))


def _sub_links(text, fn):
    """LINK over text; when fn leaves a literal alone (returns None), the search goes on inside it, because that literal
    may be the name of the next value: os.environ.get("SECRET_KEY", "value")."""
    out, last, pos = [], 0, 0
    while True:
        m = LINK.search(text, pos)
        if not m:
            return "".join(out) + text[last:]
        new = fn(m)
        if new is None:
            pos = m.start("val")
        else:
            out += [text[last:m.start("val")], new]
            last = pos = m.end("val")


def _not_value(v):
    return bool(NOT_SECRET.search(v) or PATH_LIKE.search(v) or MASKED.fullmatch(v.strip()))


def _keep_literal(m):
    """A literal next to a secret name that is itself a name, a message or an algorithm."""
    v, mid = m.group("val"), m.group("mid")
    if _not_value(v) or ALGORITHM.match(v) or m.group("lq") == "`" and v[:1] == " ":  # between two `quoted` words
        return True
    # in a call or comparison, "password" / "password is required" are names and messages; assigned, they are values
    assigned = re.search(r"(?:[=:|?]|\bor)[ \t]*(?:\[[ \t]*)?(?:@|[bruf]{1,2})?$", mid, re.I)
    return not assigned and bool(re.search(WORD, v, re.I)) and not re.search(r"\d", v)


def _plain_hash(text, m):
    """A 64-hex value is usually a commit, content hash or tx id: a secret only with a key name just before it."""
    return bool(HEX64.fullmatch(m.group(0))) and not KEY_BEFORE.search(text[max(0, m.start() - 40):m.start()])


# ---------- text mode ----------
def redact(text, name=None):
    """Text mode, patterns only (no gitleaks): see redact_input() for the whole chain. `name` says whether this is
    source code, where an unquoted word is an expression; "prose" is for report text and diagnostics."""
    # prose only serves printing, so it masks readily: a word too many there costs nothing
    prose, code = name == "prose", bool(name and CODE_EXT.search(name))
    # newlines are kept, so line numbers after the block still match the file
    text = PEM.sub(lambda m: "-----BEGIN PRIVATE KEY----- …[redacted private key block] -----END PRIVATE KEY-----"
                   + "\n" * m.group(0).count("\n"), text)
    # a line of a key block cut out of its BEGIN/END lines (sed -n 'a,bp' on a key)
    text = BASE64_LINE.sub(lambda m: m.group("pre") + mask(m.group("val")), text)

    def put(m):
        v = m.group("val")
        return m.group(0) if _not_value(v) else m.group(0)[:m.start("val") - m.start()] + mask(v) + m.group(0)[m.end("val") - m.start():]

    def tag(m):
        if not XML_NAME_ATTR.search(m.group(0)):
            return m.group(0)
        return XML_VALUE_ATTR.sub(lambda a: a.group("key") + ('"' + _m(a.group("dq")) + '"' if a.group("dq") else "'" + _m(a.group("sq")) + "'"), m.group(0))

    def _m(v):
        return v if _not_value(v) else mask(v)

    def unquoted(m):
        v = m.group("val")
        bare = v.rstrip().rstrip(";,")
        # in a settings file new-Pa55 or Tiger.Lion is a password; only code and prose have expressions
        if _not_value(bare) or (EXPRESSION.match(v) if code or prose else TYPE_WORD.match(v)) or re.match(r"^[|>{\[(][+\-\d]*\s*$", v):
            return m.group(0)
        if code:  # only inside a comment can an unquoted word be a value
            before = m.string[m.string.rfind("\n", 0, m.start()) + 1:m.start()]
            # or inside a string: "psql DB_PASSWORD=Summer2024x", an env file in a template literal
            shell = re.fullmatch(r"[A-Z][A-Z0-9_]*", m.group("key")) and m.group("sep") == "=" and re.match(r"[^\s\"'`]*\d", v)
            if shell:
                word = re.match(r"[^\s\"'`]+", v).group(0)
                return m.group("key") + m.group("sep") + mask(word) + v[len(word):]
            if not re.search(r"(?:(?<!:)//|#|/\*|^\s*\*|--)", before):
                return m.group(0)
        if prose:
            word = re.match(r"[^\s\"'`,;<>]+", v)
            word = word.group(0).rstrip(").]") if word else ""
            masked = re.search(r"\d", word) and not re.match(r"(?:SEC|C)-\d", word)
            return m.group("key") + m.group("sep") + mask(word) + v[len(word):] if masked else m.group(0)
        return m.group("key") + m.group("sep") + mask(v)

    def block(m):
        return m.group("key") + "".join(re.sub(r"\S.*", lambda x: mask(x.group(0)), ln) for ln in m.group("val").splitlines(True))

    for rx in (XML_ELEM, XML_NAMED, PLIST, PAIR, TF_DEFAULT):
        text = rx.sub(put, text)
    text = XML_TAG.sub(tag, text)
    text = BLOCK.sub(block, text)
    text = URL_CRED.sub(put, text)
    text = URL_TOKEN.sub(put, text)
    text = _sub_links(text, lambda m: None if _keep_literal(m) or prose and " " in m.group("val") and not TIGHT.match(m.group("mid")) else mask(m.group("val")))
    text = PARAM.sub(put, text)
    text = COMMAND.sub(put, text)
    text = INLINE.sub(put, text)
    text = UNQUOTED.sub(unquoted, text)
    text = PHRASE.sub(lambda m: mask(m.group(0)), text)
    text = KEY_BYTES.sub(lambda m: "[" + mask(m.group(0)[1:-1], prefix=False) + "]", text)
    if not prose:
        text = BASE58_KEY.sub(lambda m: mask(m.group(0)), text)
    # Source and reports hold hashes; anywhere else a bare 64-hex value may be a key with no name before it
    def token(m):
        line = m.string[max(m.string.rfind("\n", 0, m.start()) + 1, m.start() - 200):m.start()]
        public = _plain_hash(m.string, m) and (prose or code and HASH_NEAR.search(line))
        return m.group(0) if public else mask(m.group(0))

    text = TOKEN.sub(token, text)
    return text


def find_secrets(text):
    """Names of the secret-looking values left in report text (already-masked values are ignored). The result is
    printed, so it holds the name before a value at most, never the value."""
    found = []
    # each private key block on its own: one redacted block does not excuse another
    for m in PEM.finditer(text):
        if "…[redacted private key block]" not in m.group(0):
            found.append("private key block")
    text = MASKED.sub("…", text)
    for m in TOKEN.finditer(text):
        tok = m.group(0)
        if _plain_hash(text, m):
            continue
        # after Basic/Bearer, prose such as "Bearer accessTokenFromStorage" is not a token: need a digit
        if text[max(0, m.start() - 7):m.start()].rstrip().endswith(("Basic", "Bearer")) and not re.search(r"\d", tok):
            continue
        found.append(tok[:4] + "…")
    found += ["key bytes" for _ in KEY_BYTES.finditer(text)] + ["<mnemonic>" for _ in PHRASE.finditer(text)]

    def named(m):
        key = re.search(r"(?i)[\w.\-]*" + WORD + r"[\w.\-]*", m.group("key"))
        return (key.group(0) if key else "value") + "=…"

    links = []
    _sub_links(text, lambda m: links.append(m) or (None if _keep_literal(m) else ""))
    for rx, matches in [(LINK, links)] + [(r, r.finditer(text)) for r in (PARAM, PAIR, TF_DEFAULT, BLOCK, COMMAND, XML_ELEM, XML_NAMED, PLIST, INLINE, UNQUOTED)]:
        for m in matches:
            v = m.group("val")
            if rx is UNQUOTED:
                if EXPRESSION.match(v):
                    continue
                w = re.match(r"[^\s\"'`,;<>]+", v)
                v = w.group(0).rstrip(").]") if w else ""
            if _not_value(v) or (rx is LINK and (_keep_literal(m) or not TIGHT.match(m.group("mid")))):
                continue
            if _public(named(m)[:-2], v):
                continue
            if MNEMONIC.match(v.strip()):
                found.append("<mnemonic>")
            elif _generated_text(v):
                found.append(named(m))
    for t in XML_TAG.finditer(text):
        if XML_NAME_ATTR.search(t.group(0)):
            found += ["value attribute" for a in XML_VALUE_ATTR.finditer(t.group(0)) if _generated(a.group("dq") or a.group("sq"))]
    for rx in (URL_CRED, URL_TOKEN):  # credentials inside URLs need no key name
        for m in rx.finditer(text):
            if not _not_value(m.group("val")) and (rx is URL_CRED or _generated(m.group("val"))):
                found.append(m.group("key").split("://")[0] + "://…:…@")
    return found


# ---------- strict mode: secret-bearing files ----------
# Key material: nothing in it is worth showing
KEY_FILE = re.compile(r"(?i)(?:\.(?:pem|key|p8|p12|pfx|jks|keystore|bks|ppk|kdbx|asc|gpg|der|mobileprovision)|^id_(?:rsa|dsa|ecdsa|ed25519)(?:_\w+)?)"
                      r"(?:\.(?:bak|old|orig|txt))?$")
SECRET_FILE = re.compile(r"""(?ix)^(?:
    \.env.* | (?:.*\.)?env(?:rc)?(?:[._\-~].*)? | \.flaskenv | \.?dev\.vars.* | \.?vault[_\-]?pass.* | \.secrets.* | \.passwd
    | .*adminsdk.*\.json | \.dockerconfig | settings\.xml | \.terraformrc | terraform\.rc | \.boto | \.s3cfg | rclone\.conf | (?:.*[._\-])?(?:private[_\-]?)?key\.txt
    | exportoptions.*\.plist | (?:credential|secret|password)s?[_\-][a-z]+
    | google-services.*\.json | googleservice-info.*\.plist | (?:local|appsettings)\.settings\.json
    | .*service[_\-]?account.*\.(?:json|ya?ml) | (?:.*[._\-])?(?:id|keypair|wallet|deployer)\.json
    | .*(?:credential|secret|password|passwd|token)s?(?:[._\-].*)?\.(?:json|ya?ml|toml|ini|cfg|conf|properties|xml|plist|txt|env|csv)
    | \.?(?:credentials?|secrets?|passwords?|tokens?) | client_secret.*\.json | (?:key|keystore|signing|local|gradle|release|secrets?)[\w\-]*\.properties
    | .+\.tfvars(?:\.json)? | .*\.tfstate(?:\..*)? | \.npmrc | \.yarnrc(?:\.yml)? | \.pypirc | [._]netrc | \.pgpass | \.my\.cnf
    | \.git-credentials | \.htpasswd | \.dockercfg | \.dockerconfigjson | kubeconfig.* | auth\.json | nuget\.config | .*vault.*\.ya?ml
    )(?:\.(?:bak|old|orig|example|sample|template|dist|enc|dec|local|prod|production|staging|dev))?~?$""")


def is_key_file(path):
    return bool(KEY_FILE.search(_base(path)))


def _base(path):
    return os.path.basename(str(path or "").strip().strip("\"'").rstrip("/"))


def is_secret_file(path):
    name = _base(path)
    if re.search(r"(?:^|/)\.(?:kube|docker|aws)/config(?:\.json)?$", str(path or "").strip().strip("\"'")):
        return True
    return is_key_file(path) or bool(SECRET_FILE.match(name) and (name.lower().startswith(".env") or not CODE_EXT.search(name)))


# Values a strict file may show: they say how the file is wired and cannot be a secret
SAFE_VALUE = re.compile(r"(?i)^(?:|true|false|null|none|yes|no|on|off|\$\{[A-Za-z_]\w*\}|\{\{\s*[\w.]+\s*\}\}|[\[\]{}(]+)$")
STRICT_KEY = re.compile(r"""^(?P<lead>\s*(?:-\s+)?(?:export\s+|set\s+)?)(?P<q>["']?)(?P<key>[A-Za-z_][\w.\-/\[\]]{0,79})(?P=q)(?P<sep>\s*(?:=>|:=|=|:)\s*)(?P<val>.*)$""")
COMMENT = re.compile(r"^(\s*(?:#|;|//|--|/\*|\*)\s?)(.*)$")
ODD_CHARS = re.compile(r"[\r\x0b\x0c\x1c-\x1e\x85\u2028\u2029]")


def _hide(v):
    """Strict masking: no prefix, unless the value is a token of a known format."""
    v = str(v)
    t = TOKEN.fullmatch(v)
    return mask(v, prefix=bool(t) and not HEX64.fullmatch(v))


def _hide_value(v):
    """One value with its quotes and trailing comma kept."""
    m = re.match(r"""^(?P<open>["']?)(?P<body>.*?)(?P<close>["']?[,;]?\s*)$""", v, re.S)
    return v if SAFE_VALUE.match(v.strip().rstrip(",").strip("\"'")) else m.group("open") + _hide(m.group("body")) + m.group("close")


def _odd_name(key):
    """A "name" that is itself generated or a token: such files also use secrets as keys."""
    mixed = bool(re.search(r"[a-z]", key) and re.search(r"[A-Z]", key) and re.search(r"\d", key))
    return (bool(re.fullmatch(r"(?:0x)?[0-9a-fA-F]{16,}", key)) or bool(re.search(r"\d", key)) and len(key) >= 16 and _entropy(key) >= 3.5 and "_" not in key
            or mixed and len(key) >= 12 and "_" not in key or bool(TOKEN.search(key)) or bool(MNEMONIC.match(key)) or bool(re.search(r"://[^/]*@", key)))


def _is_name(key, quoted_json):
    """Without a parser a line "word=x" may be the middle of a value (a base64 tail, a passphrase), so a name is
    shown only when it has the shape of one: UPPER_CASE, separators, a secret word, or a quoted JSON key."""
    if _odd_name(key):
        return False
    return quoted_json or bool(re.fullmatch(r"[A-Z][A-Z0-9_]+", key) or re.search(r"[A-Za-z0-9][._\-][A-Za-z]", key) or re.search(WORD, key, re.I))


def strict_json(text):
    """Valid JSON, token by token with its layout kept: keys are shown, every other string and number is masked."""
    out, last = [], 0
    for m in re.finditer(r'"(?:[^"\\]|\\.)*"(?P<colon>\s*:)?|[^\s"{}\[\],:]+', text):
        out.append(text[last:m.start()])
        last, tok = m.end(), m.group(0)
        if m.group("colon"):
            body = tok[1:tok.rindex('"')]
            out.append(tok if not _odd_name(body) else '"' + _hide(body) + '"' + m.group("colon"))
        else:
            out.append(tok if tok in ("true", "false", "null", '""') else _hide_value(tok) if tok[0] == '"' else _hide(tok))
    return "".join(out) + text[last:]


XML_TOKEN = re.compile(r"""</?[A-Za-z][\w:.\-]*(?:\s+[\w:.\-]+\s*=\s*(?:"[^"<]*"|'[^'<]*'))*\s*/?>|<\?xml(?:\s+(?:version|encoding|standalone)\s*=\s*["'][\w.\-]{1,12}["'])*\s*\?>""")


def strict_xml(text, plist=False):
    """Well-formed tags are shown with their attribute values masked; everything between them (text, comments,
    CDATA, declarations, broken tags) is masked. Attribute values shown: name=, and key= beside a value=."""
    out, last, tag = [], 0, ""

    def gap(s):
        if plist and tag == "key" and re.fullmatch(r"[\w.\-]{1,80}", s.strip()) and not _odd_name(s.strip()):
            return s
        return "".join(x if not x.strip() else re.sub(r"\S.*\S|\S", lambda v: _hide(v.group(0)), x) for x in s.splitlines(True))

    def attrs(t):
        has_value = re.search(r"(?i)\svalue\s*=", t)

        def one(a):
            n, v = a.group(2).lower(), a.group(4)[1:-1]
            show = (n == "name" or n == "key" and has_value) and re.fullmatch(r"[\w:.\-]{0,80}", v) and not _odd_name(v)
            return a.group(0) if show or SAFE_VALUE.match(v) else a.group(1) + a.group(2) + a.group(3) + a.group(4)[0] + _hide(v) + a.group(4)[0]
        return re.sub(r"""(\s)([\w:.\-]+)(\s*=\s*)("[^"]*"|'[^']*')""", one, t)

    for m in XML_TOKEN.finditer(text):
        out += [gap(text[last:m.start()]), m.group(0) if m.group(0).startswith("<?") else attrs(m.group(0))]
        tag = re.match(r"</?\??([\w:.\-]*)", m.group(0)).group(1).lower() if not m.group(0).startswith("</") else ""
        last = m.end()
    return "".join(out) + gap(text[last:])


class Strict:
    """Masks a secret-bearing file line by line (one output line per input line), failing closed: a line
    that is not a known structure is masked whole. Keeps the state of values that span lines."""

    def __init__(self, name=None):
        self.quote, self.block, self.cont, self.until = None, None, False, None
        self.sections = bool(re.search(r"(?i)(?:\.(?:toml|ini|cfg|conf|cnf|pypirc)|credentials?)$", _base(name)))
        self.plist = _base(name).lower().endswith(".plist")

    def opens(self, line):
        """A value opened on this line that goes on below it: triple quotes, a heredoc, a quote without its end."""
        for q in ('"""', "'''"):
            if line.count(q) % 2:
                self.until = q
                return
        heredoc = re.search(r"<<[-~]?\s*[\"']?([A-Za-z_]\w*)[\"']?\s*[),]*\s*$", line)
        if heredoc:
            self.until = heredoc.group(1)
            return
        rest = re.sub(r"""\"{3}.*?\"{3}|'{3}.*?'{3}|"(?:[^"\\]|\\.)*"|'(?:[^']|'')*'""", " ", line)
        q = re.search(r"""(?:^|[\s=:\[({,])(["'])""", re.sub(r"\s#.*$", "", rest))
        if q:
            self.quote = q.group(1)

    def line(self, line):
        indent = len(line) - len(line.lstrip())
        hidden = line[:indent] + _hide(line.strip())
        cont, self.cont = self.cont, line.rstrip().endswith("\\")
        if not line.strip():
            return ""
        if self.until:  # a heredoc or a triple-quoted value: up to its terminator
            if self.until in line:
                self.until = None
            return hidden
        if self.quote:  # a quoted value opened on an earlier line
            if re.search(r"(?<!\\)" + re.escape(self.quote), line.replace("''", "") if self.quote == "'" else line):
                self.quote = None
            return hidden
        if self.block is not None:  # a YAML block scalar
            if indent > self.block:
                return hidden
            self.block = None
        if cont or ODD_CHARS.search(line):  # continued with a backslash, or holding characters some tools take for line ends
            return hidden
        m = re.match(r"^\s*(?:- )+\s*(?:[!&]\S+\s+)*[|>][+\-\d]*\s*(?:#.*)?$", line)
        if m:
            self.block = indent
            return line[:indent] + "- |"
        if line.lstrip().startswith("<"):
            return strict_xml(line, self.plist)
        m = COMMENT.match(line)
        if m and not re.match(r"^\s*-\s", line):
            return m.group(1) + (_hide(m.group(2).strip()) if m.group(2).strip() else "")
        if re.match(r"^\s*(?:[\[\]{}(),;]+|---|\.\.\.)\s*$", line):
            return line
        self.opens(line)
        if self.sections and re.match(r"^\s*\[{1,2}[A-Za-z][\w .\-]{0,60}\]{1,2}\s*$", line) and not re.search(r"\d", line):
            return line
        m = STRICT_KEY.match(line)
        val = m.group("val") if m else ""
        if m:  # values that go on below this line, whether or not its name is shown
            if re.match(r"^(?:[!&]\S+\s+)*[|>][+\-\d]*\s*(?:#.*)?$", val):
                self.block, val = indent, "|"
        # base64 padding: "dGVzdA==" is no assignment, and neither is "dGVzdA=" unless the name has the shape of one
        padded = m and m.group("sep").strip() == "=" and (val.startswith("=") or not val.strip() and not re.search(r"[_.\-]|^[A-Z][A-Z0-9]+$", m.group("key")))
        if not m or padded or not _is_name(m.group("key"), bool(m.group("q")) and m.group("sep").strip() == ":"):
            return hidden
        return line[:m.start("val")] + (val if val == "|" else _hide_value(val))


def redact_strict(text, name=None):
    text = re.sub(r"\r\n?", "\n", text)
    start = text.lstrip()[:1]
    if start in ("{", "[", '"'):
        try:
            json.loads(text)
            return strict_json(text)
        except (ValueError, RecursionError):
            pass
    if start == "<":
        return strict_xml(text, _base(name).lower().endswith(".plist") or bool(re.search(r"<plist\b", text[:2000])))
    st = Strict(name)
    return "\n".join(st.line(x) for x in text.split("\n"))


# ---------- diffs ----------
HUNK = re.compile(r"^@@+ ((?:-\d+(?:,\d+)? )+)\+\d+(?:,(\d+))? @@+")
# Lines git writes around hunks; with a strict name everything else outside a hunk is masked
HEADER = re.compile(r"^(?:diff --(?:git|cc|combined) |index [0-9a-f]{4,}(?:\.\.|,)[0-9a-f.,]+(?: \d+)?$|(?:---|\+\+\+) (?:\"?[\w]{1,2}/|/dev/null|\S+\t)|@@|\\ No newline|"
                    r"commit [0-9a-f]{40}|(?:new|deleted) file mode \d+$|(?:old|new) mode \d+$|={10,}$|From [0-9a-f]{40})")


def _paths(line):
    """The file names of a diff header, whole and split: git quotes odd names and joins the two with a space."""
    s = re.sub(r"^(?:diff(?: --?\w[\w\-]*)*|---|\+\+\+|\*\*\*|Index:) ", "", line).split("\t")[0]
    return [s, *re.findall(r'"(?:[^"\\]|\\.)*"', s), *s.split(" ")] + re.split(r" (?=\"?[\w]{1,2}/)", s)


def redact_diff(text, name=None, all_strict=False):
    """git log -p / git show / diff -u: each file's hunks in the mode of that file. A hunk ends when its line
    counts are used up, so nothing inside one is taken for a header, and a line in a strict hunk that has no
    diff prefix (--word-diff) is masked whole."""
    out, buf, bufname, cur = [], [], name, name
    strict = key = loose = False
    old, new, width, sides = [], 0, 1, {}

    def flush():
        if buf:
            out.append(redact("\n".join(buf), bufname))
            buf.clear()

    def hide_line(line):
        flush()
        body = line[width:]
        lead = line[:width]
        if set(lead) - set(" +-"):
            out.append(_hide(line) if line.strip() else "")
        elif key:
            out.append(lead + (_hide(body) if body.strip() else ""))
        elif lead.strip():
            out.append(lead + sides["+" if "+" in lead else "-"].line(body))
        else:
            sides["-"].line(body)
            out.append(lead + sides["+"].line(body))

    body = False  # between the first @@ of a strict file and the next file or commit
    lines = [x[:-1] if x.endswith("\r") else x for x in text.split("\n")]
    for n, line in enumerate(lines):
        boundary = re.match(r"^(?:diff --(?:git|cc|combined) |commit [0-9a-f]{40}|From [0-9a-f]{40} )", line)
        hunk = HUNK.match(line)
        if (new > 0 or any(o > 0 for o in old)) and not boundary and not hunk:
            lead = line[:width]
            if line[:1] != "\\":
                if not set(lead) - set(" +-"):
                    # a merge: "-" marks the parents that had a removed line, "+" the parents that lack an added one
                    gone = "-" in lead
                    new -= not gone
                    old = [o - (lead[i:i + 1] == "-" if gone else lead[i:i + 1] != "+") for i, o in enumerate(old)]
                if strict:
                    hide_line(line)
                    continue
            buf.append(line)
            continue
        old, new = [], 0
        header = bool(re.match(r"^(?:diff |Index: )", line) or re.match(r"^--- \S", line) and n + 1 < len(lines) and lines[n + 1].startswith("+++ "))
        if strict and body and not (hunk or boundary or header):
            # the counts can be off (--word-diff=porcelain splits lines): in a strict file nothing is shown before the next header
            if line.strip():
                hide_line(line)
            else:
                buf.append(line)
            continue
        body = bool(hunk)
        if hunk:
            old = [int((x.split(",") + ["1"])[1]) for x in hunk.group(1).split()]
            new, width = int(hunk.group(2) or 1), len(old)
            sides = {"-": Strict(cur), "+": Strict(cur)}
            if strict:  # git puts a line of the file after the second @@
                line = hunk.group(0)
            loose = False
        elif re.match(r"^(?:diff |Index: |(?:---|\+\+\+|\*\*\*) \S)", line):
            first = line.startswith(("diff ", "Index: ")) or line.startswith(("--- ", "*** ")) and not loose
            flush()
            paths = [p for p in _paths(line) if p]
            hit = [p for p in paths if is_secret_file(p)]
            # formats without @@ hunks (diff -r, diff -c): everything up to the next file is masked whole
            plain = bool(re.match(r"^(?:diff (?!--(?:git|cc|combined) )|\*\*\* )", line))
            strict = all_strict or bool(hit) or (strict and not first)
            key = any(is_key_file(p) for p in hit) or (key and not first)
            loose = strict and (plain or loose and not line.startswith("diff "))
            named = [p.strip('"') for p in paths if not p.endswith("/dev/null")]
            cur = hit[0] if hit else named[-1] if named else cur
            bufname = cur
            if all_strict and not HEADER.match(line) and not line.startswith("diff -"):
                line = _hide(line)
        elif strict and (loose or all_strict and not HEADER.match(line)) or (strict and re.match(r"^[<>!] ", line)):
            flush()
            out.append(_hide(line) if line.strip() else "")
            continue
        elif boundary:
            flush()
            strict, key, loose, bufname = all_strict, False, False, None
        buf.append(line)
    flush()
    return "\n".join(out)


# ---------- gitleaks ----------
def gitleaks_hits(text):
    """(rule, secret) pairs gitleaks finds in text, or None when it cannot run. The project's own gitleaks
    configuration, ignore file and gitleaks:allow markers are not honoured: they would hide secrets here."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GITLEAKS_")}
    with tempfile.TemporaryDirectory() as empty:
        try:
            r = subprocess.run(["gitleaks", "stdin", "--no-banner", "--log-level", "error", "--ignore-gitleaks-allow",
                                "--exit-code", "0", "--report-format", "json", "--report-path", "-"],
                               input=text.encode("utf-8", "replace"), stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=empty, env=env, timeout=180)
            hits = json.loads(r.stdout.decode("utf-8", "replace") or "[]") if r.returncode == 0 else None
        except (OSError, ValueError, subprocess.TimeoutExpired):
            return None
    if hits is None:
        return None
    return [(h.get("RuleID", "?"), h["Secret"]) for h in hits if h.get("Secret") and "…[redacted" not in h["Secret"]]


def mask_hits(text, hits):
    for _, secret in sorted(hits, key=lambda h: -len(h[1])):
        if len(secret) >= 6:
            text = text.replace(secret, mask(secret))
    return text


def looks_like_env(text):
    lines = [x for x in text.splitlines() if x.strip() and not x.lstrip().startswith("#")]
    return len(lines) >= 2 and sum(bool(re.match(r"^\s*(?:export\s+)?[A-Z][A-Z0-9_]*\s*=", x)) for x in lines) >= 0.8 * len(lines)


class Refused(Exception):
    pass


def redact_input(text, name=None, strict=False, warn=None):
    """The whole chain for one file or stream."""
    text = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", text)  # colour codes split values and diff prefixes
    if re.search(r"(?m)^[ |*\\/]*[|*][ |*\\/]*(?:diff --(?:git|cc|combined) |@@ -\d|commit [0-9a-f]{40})", text) and not name:
        raise Refused("git log --graph output cannot be read safely: run it without --graph")
    secret = strict or is_secret_file(name)
    size = f"…[key material, {len(text)} characters, not shown]"
    first = next((x for x in text.split("\n") if x.strip()), "")
    # "--- # comment" opens a YAML file and "Index: x" can be a setting: the line after tells
    starts_diff = bool(re.match(r"^(?:diff -|commit [0-9a-f]{40}|From [0-9a-f]{40} |@@+ -\d)", first)
                       or re.match(r"^\s*(?:--- \S[^\n]*\r?\n\+\+\+ \S|\*\*\* \S[^\n]*\r?\n--- \S|Index: [^\n]*\r?\n={10,})", text))
    has_diff = bool(re.search(r"(?m)^(?:diff |@@+ -\d|\*\*\* \S|--- \S)", text))
    if is_key_file(name) and not starts_diff:
        return size + "\n"
    if "\0" in text[:8192]:
        return f"…[binary content, {len(text)} characters, not shown]\n"
    if secret:
        # a secret file may hold a line that looks like a diff header: only input that begins as a diff is one
        out = redact_diff(text, name or ".env", all_strict=True) if starts_diff else redact_strict(text, name)
    elif has_diff and not (name and CODE_EXT.search(_base(name)) and not starts_diff):
        out = redact_diff(text, name)
    elif not name and looks_like_env(text):
        out = redact_strict(text, name)
    else:
        if not name and warn:
            warn("redact.py: no --name given; only known secret formats are masked")
        out = redact(text, name)
    # the raw text goes to gitleaks (masking first would hide the context its rules need), also without diff prefixes
    hits = gitleaks_hits(text + "\n" + re.sub(r"(?m)^[+\-]", "", text))
    if hits is None and warn:
        warn("redact.py: gitleaks did not run (missing, or older than 8.19); only the built-in patterns were applied")
    return mask_hits(out, hits or [])


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="*")
    ap.add_argument("--name", help="path of the file whose content comes on standard input")
    ap.add_argument("--lines", help="A,B: print only these lines; the whole file is still read, so multi-line values are known")
    ap.add_argument("--strict", action="store_true", help="mask every value whatever the file name")
    a = ap.parse_args()
    if a.lines and not re.fullmatch(r"\d+,\d+", a.lines):
        ap.error("--lines takes two line numbers, e.g. 40,60")

    def warn(msg):
        print(msg, file=sys.stderr)

    inputs = [(f, None) for f in a.files] or [(a.name, sys.stdin.buffer.read())]
    for name, data in inputs:
        if data is None:
            with open(name, "rb") as fh:
                data = fh.read()
        try:
            out = redact_input(decode(data), name, a.strict, warn)
        except Refused as e:
            sys.exit(f"redact.py: {e}")
        except RecursionError:
            sys.exit("redact.py: nested too deeply to read; nothing shown")
        if a.lines:
            lo, hi = map(int, a.lines.split(","))
            out = "\n".join(out.split("\n")[max(0, lo - 1):hi]) + "\n"
        sys.stdout.buffer.write(out.encode("utf-8", "replace"))


if __name__ == "__main__":
    main()
