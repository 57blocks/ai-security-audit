#!/usr/bin/env python3
"""List every place the project tells a security scanner to look away.

A scanner that honours `gitleaks:allow`, `nosemgrep`, `# nosec`, `NOSONAR`, `slither-disable`, an
osv-scanner ignore entry or a .gitleaksignore fingerprint reports nothing there, and the audit never
sees it (field audit: a backend credential kept in the code behind `gitleaks:allow`). Each line
this script lists is triaged in sec-audit Step 2 like a scanner result: the code it hides is either
a real issue (a candidate, noted as hidden by a suppression) or dismissed with a reason.

Usage: python3 suppressions.py <project root> [--out security-audit/raw/suppressions.json]
Text is passed through redact.py and gitleaks, so a secret on a suppressed line is not printed.
"""

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from report_common import SkippedFile, UnsafeOutput, open_output, read_project_bytes  # noqa: E402
from redact import LITERAL, decode, gitleaks_hits, mask, is_secret_file, mask_hits, redact, redact_strict  # noqa: E402

SKIP = {"node_modules", ".git", ".hg", ".svn", ".idea", ".next", ".nuxt", ".cache", ".yarn", ".tox", ".mypy_cache", ".pytest_cache", ".terraform", "build", "dist", "out", "target", "Pods", ".gradle", "vendor", "security-audit",
        ".venv", "venv", "obj", ".dart_tool", "__pycache__", "coverage"}
# Files that hold neither code nor settings; everything else that decodes as text is read
BINARY_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".bmp", ".pdf", ".zip", ".gz", ".tgz", ".bz2", ".xz", ".7z", ".jar", ".aar", ".war", ".class",
              ".so", ".dylib", ".dll", ".exe", ".a", ".o", ".lib", ".wasm", ".ttf", ".otf", ".woff", ".woff2", ".eot", ".mp3", ".mp4", ".mov", ".wav", ".ogg",
              ".webm", ".jks", ".keystore", ".p12", ".pfx", ".db", ".sqlite", ".bin", ".dat", ".map", ".lock", ".svg"}
MAX_SIZE = 5_000_000
SECURITY_LINT = (r"TrustAllX509TrustManager|BadHostnameVerifier|SetJavaScriptEnabled|AddJavascriptInterface|"
                 r"SetWorldReadable|SetWorldWritable|ExportedReceiver|ExportedService|ExportedContentProvider|"
                 r"UnprotectedSMSBroadcastReceiver|HardcodedDebugMode|AllowBackup|SecureRandom|"
                 r"UnsafeOptInUsageError|CustomX509TrustManager|SSLCertificateSocketFactory|"
                 r"security/|no-eval|no-implied-eval|react/no-danger|no-new-func|detect-|xss|csrf|sql")
class MarkerThen:
    """A marker followed later on the line by one of several words, found in linear time.

    The form marker[^\n]*(?:words) re-scans the rest of the line from every repeat of the marker, so a long minified
    line full of markers took quadratic time (SEC-007). Any repeat that is followed by a word is preceded by the first
    one too, so searching once from the end of the first marker gives the same answer. near is an optional pattern
    tried right after each marker (e.g. "eslint-disable */" with no rule list)."""

    def __init__(self, marker, words, near=None):
        self.marker, self.words = re.compile(marker), re.compile(words)
        self.near = re.compile(near) if near else None

    def search(self, line):
        m = self.marker.search(line)
        if not m:
            return None
        if self.near and any(self.near.match(line, x.end()) for x in self.marker.finditer(line, m.start())):
            return m
        return self.words.search(line, m.end())


INLINE = [
    ("gitleaks", re.compile(r"gitleaks:allow")),
    ("semgrep", re.compile(r"\bnosem(?:grep)?\b")),
    ("bandit/gosec", re.compile(r"(?:#|//)\s*#?nosec\b")),
    ("ruff/flake8-bandit", MarkerThen(r"#\s*(?:ruff:\s*)?noqa:", r"\bS\d{3}", near=None)),
    ("ruff/flake8-bandit", re.compile(r"#\s*(?:ruff:\s*)?noqa\s*$")),
    ("sonar", re.compile(r"\bNOSONAR\b")),
    ("codeql", re.compile(r"(?://|#)\s*(?:codeql|lgtm)\[")),
    ("slither", re.compile(r"slither-disable")),
    ("aderyn", re.compile(r"aderyn-(?:ignore|fp)")),
    ("detect-secrets", re.compile(r"pragma:\s*allowlist\s+secret")),
    ("trufflehog", re.compile(r"trufflehog:ignore")),
    ("eslint (security rule)", MarkerThen(r"eslint-disable", SECURITY_LINT, near=r"(?:-next-line|-line)?\s*(?:\*/|--|$)")),
    ("android lint (security check)", MarkerThen(r"@SuppressLint|tools:ignore", SECURITY_LINT)),
    ("swiftlint/clippy (security)", MarkerThen(r"swiftlint:disable|#\[allow\(", r"unsafe|force_|hardcoded")),
]
ANY = re.compile(r"gitleaks:allow|nosem|nosec|noqa|NOSONAR|codeql|lgtm|slither-disable|aderyn-|allowlist|trufflehog:ignore|eslint-disable|SuppressLint|tools:ignore|swiftlint:disable|allow\(")
# Markers that hide a secret: every literal and value on their lines is masked, whatever it is named
SECRET_TOOLS = {"gitleaks", "detect-secrets", "trufflehog", "semgrep", "sonar"}


# the hardcoded-password rules of the tools that also cover other things
SECRET_RULE = re.compile(r"(?i)\b[BS]10[4-7]\b|credential|secret|passw")


def hide_all(line):
    line = re.sub(LITERAL, lambda m: m.group("lq") + mask(m.group("val")), redact(line))
    line = re.sub(r"…\[redacted[^\]]*\]|[\w+/=.\-]{6,}", lambda m: m.group(0) if m.group(0)[0] == "…" or not (
        re.search(r"\d", m.group(0)) and re.search(r"[A-Za-z]", m.group(0))) else mask(m.group(0)), line)
    return re.sub(r"^(\s*[\w.\-\"']+\s*[=:]\s*)([^\s\"'][^\n]*?)(?=\s*(?:#|//)|$)", lambda m: m.group(1) + mask(m.group(2)), line)


# Ignore files and scanner configs that drop results
CONFIGS = {
    "pyproject.toml": ("bandit/ruff", r"(?:^\[tool\.bandit|^\s*(?:skips|exclude_dirs)\s*=|^\s*(?:extend-)?(?:ignore|per-file-ignores)\s*=[^\n]*[\"']S\d)"),
    ".gitleaksignore": ("gitleaks", r"^[^#\s].*$"),
    ".gitleaks.toml": ("gitleaks", r"(?:allowlist|\[\[allowlists?\]\]|paths\s*=|regexes\s*=|stopwords\s*=)"),
    "gitleaks.toml": ("gitleaks", r"(?:allowlist|\[\[allowlists?\]\]|paths\s*=|regexes\s*=|stopwords\s*=)"),
    ".semgrepignore": ("semgrep", r"^[^#\s].*$"),
    "osv-scanner.toml": ("osv-scanner", r"\[\[IgnoredVulns\]\]|\[\[PackageOverrides\]\]"),
    ".trivyignore": ("trivy", r"^[^#\s].*$"),
    ".snyk": ("snyk", r"^\s*(?:ignore|exclude):"),
    ".bandit": ("bandit", r"(?:skips|exclude_dirs)"),
    ".secrets.baseline": ("detect-secrets", r'"hashed_secret"'),
    "slither.config.json": ("slither", r'"(?:detectors_to_exclude|filter_paths|exclude_[a-z]+)"'),
    "aderyn.toml": ("aderyn", r"(?:exclude|ignore)"),
    "sonar-project.properties": ("sonar", r"sonar\.(?:exclusions|issue\.ignore)"),
    "lint.xml": ("android lint", r'severity="ignore"'),
}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("root")
    ap.add_argument("--out", default="security-audit/raw/suppressions.json")
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    inline, configs, raw, skipped = [], [], [], []
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in SKIP and not (x == "bin" and os.path.isdir(os.path.join(d, "obj")))]
        for f in files:
            path = os.path.join(d, f)
            rel = os.path.relpath(path, root)
            if f in CONFIGS:
                tool, rx = CONFIGS[f]
                try:
                    text = decode(read_project_bytes(path, root, MAX_SIZE))
                except OSError:  # SkippedFile included: a link out of the project, a device, too large
                    skipped.append(rel)
                    continue
                n = len(re.findall(rx, text, re.M))
                if n:
                    configs.append({"file": rel, "tool": tool, "entries": n})
                if f != "pyproject.toml":
                    continue
            if os.path.splitext(f)[1].lower() in BINARY_EXT or not os.path.isfile(path):
                continue
            try:
                text = decode(read_project_bytes(path, root, MAX_SIZE))
            except OSError:  # SkippedFile included
                skipped.append(rel)
                continue
            if "\0" in text[:8192] or not ANY.search(text):
                continue
            lines = text.splitlines()
            for i, line in enumerate(lines, 1):
                for tool, rx in INLINE:
                    if rx.search(line):
                        # the suppressed code is this line or the next one (next-line style markers)
                        nxt = lines[i] if i < len(lines) else ""
                        raw += [line, nxt]
                        hide = (redact_strict if is_secret_file(path) else hide_all if tool in SECRET_TOOLS or SECRET_RULE.search(line)
                                else lambda x: redact(x, f))
                        inline.append({"file": f"{rel}:{i}", "tool": tool,
                                       "text": hide(line.strip()),
                                       "next": hide(nxt.strip()) if re.search(r"next-line|disable-next|^\s*(?://|#)", line) else None})
                        break
    # these lines are where a project hides secrets from gitleaks: look at them without its markers
    hits = gitleaks_hits("\n".join(raw)) if raw else []
    if hits is None:
        print("suppressions.py: gitleaks did not run; only the built-in patterns masked the lines below", file=sys.stderr)
    for x in inline:
        for k in ("text", "next"):
            x[k] = mask_hits(x[k], hits or [])[:200] if x[k] else x[k]
    out = {"inline": inline, "configs": configs, "skipped": skipped}
    try:
        fh = open_output(a.out)
    except UnsafeOutput as e:
        sys.exit(f"{os.path.basename(__file__)}: {e}")
    with fh:
        json.dump(out, fh, indent=2, ensure_ascii=False)
    by_tool = {}
    for x in inline:
        by_tool[x["tool"]] = by_tool.get(x["tool"], 0) + 1
    print(f"{len(inline)} inline suppressions" + (": " + ", ".join(f"{t} {n}" for t, n in sorted(by_tool.items())) if inline else ""))
    for c in configs:
        print(f"  {c['tool']} ignore config {c['file']}: {c['entries']} entries")
    if skipped:
        print(f"  not searched (unreadable, or over {MAX_SIZE // 1_000_000} MB): {', '.join(skipped[:10])}" + (" ..." if len(skipped) > 10 else ""))
    for x in inline[:20]:
        print(f"  {x['file']} [{x['tool']}] {x['text'][:100]}")
    if len(inline) > 20:
        print(f"  ... {len(inline) - 20} more in {a.out}")
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
