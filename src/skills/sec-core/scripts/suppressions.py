#!/usr/bin/env python3
"""List every place the project tells a security scanner to look away.

A scanner that honours `gitleaks:allow`, `nosemgrep`, `# nosec`, `NOSONAR`, `slither-disable`, an
osv-scanner ignore entry or a .gitleaksignore fingerprint reports nothing there, and the audit never
sees it (field audit: a backend credential kept in the code behind `gitleaks:allow`). Each line
this script lists is triaged in sec-audit Step 2 like a scanner result: the code it hides is either
a real issue (a candidate, noted as hidden by a suppression) or dismissed with a reason.

Usage: python3 suppressions.py <project root> [--out security-audit/raw/suppressions.json]
Text is passed through redact.py, so a secret on a suppressed line is not printed.
"""

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from redact import redact  # noqa: E402
from report_common import CI_HIDDEN_DIRS  # noqa: E402

SKIP = {"node_modules", ".git", "build", "dist", "out", "target", "Pods", ".gradle", "vendor", "security-audit",
        ".venv", "venv", "bin", "obj", ".dart_tool", "__pycache__", "coverage"}
TEXT_EXT = {".py", ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".vue", ".svelte", ".java", ".kt", ".kts", ".scala",
            ".groovy", ".gradle", ".go", ".rs", ".c", ".h", ".cc", ".cpp", ".cs", ".php", ".rb", ".swift", ".m",
            ".dart", ".sol", ".vy", ".move", ".fc", ".func", ".tact", ".tolk", ".sh", ".yml", ".yaml", ".toml",
            ".json", ".xml", ".env", ".properties", ".tf", ".html", ".plist", ".cfg", ".ini", ".conf"}
SECURITY_LINT = (r"TrustAllX509TrustManager|BadHostnameVerifier|SetJavaScriptEnabled|AddJavascriptInterface|"
                 r"SetWorldReadable|SetWorldWritable|ExportedReceiver|ExportedService|ExportedContentProvider|"
                 r"UnprotectedSMSBroadcastReceiver|HardcodedDebugMode|AllowBackup|SecureRandom|"
                 r"UnsafeOptInUsageError|CustomX509TrustManager|SSLCertificateSocketFactory|"
                 r"security/|no-eval|no-implied-eval|react/no-danger|no-new-func|detect-|xss|csrf|sql")
INLINE = [
    ("gitleaks", re.compile(r"gitleaks:allow")),
    ("semgrep", re.compile(r"\bnosemgrep\b")),
    ("bandit/gosec", re.compile(r"(?:#|//)\s*#?nosec\b")),
    ("ruff/flake8-bandit", re.compile(r"#\s*noqa:\s*[^\n]*\bS\d{3}")),
    ("sonar", re.compile(r"\bNOSONAR\b")),
    ("codeql", re.compile(r"(?://|#)\s*(?:codeql|lgtm)\[")),
    ("slither", re.compile(r"slither-disable")),
    ("aderyn", re.compile(r"aderyn-(?:ignore|fp)")),
    ("detect-secrets", re.compile(r"pragma:\s*allowlist\s+secret")),
    ("trufflehog", re.compile(r"trufflehog:ignore")),
    ("eslint (security rule)", re.compile(r"eslint-disable[^\n]*(?:" + SECURITY_LINT + ")")),
    ("android lint (security check)", re.compile(r"(?:@SuppressLint|tools:ignore)[^\n]*(?:" + SECURITY_LINT + ")")),
    ("swiftlint/clippy (security)", re.compile(r"(?:swiftlint:disable|#\[allow\()[^\n]*(?:unsafe|force_|hardcoded)")),
]
# Ignore files and scanner configs that drop results
CONFIGS = {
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
    inline, configs = [], []
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in SKIP and (not x.startswith(".") or x in CI_HIDDEN_DIRS)]
        for f in files:
            path = os.path.join(d, f)
            rel = os.path.relpath(path, root)
            if f in CONFIGS:
                tool, rx = CONFIGS[f]
                try:
                    text = open(path, encoding="utf-8", errors="replace").read()
                except OSError:
                    continue
                n = len(re.findall(rx, text, re.M))
                if n:
                    configs.append({"file": rel, "tool": tool, "entries": n})
                continue
            # splitext(".env") is (".env", "") and ".env.local" ends in ".local": match env files by name
            if os.path.splitext(f)[1].lower() not in TEXT_EXT and not f.startswith(".env") \
                    and f not in ("Dockerfile", "Jenkinsfile", "Podfile"):
                continue
            try:
                if os.path.getsize(path) > 2_000_000:
                    continue
                lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
            except OSError:
                continue
            for i, line in enumerate(lines, 1):
                for tool, rx in INLINE:
                    if rx.search(line):
                        # the suppressed code is this line or the next one (next-line style markers)
                        nxt = lines[i] if i < len(lines) else ""
                        inline.append({"file": f"{rel}:{i}", "tool": tool,
                                       "text": redact(line.strip())[:200],
                                       "next": redact(nxt.strip())[:200] if re.search(r"next-line|disable-next|^\s*(?://|#)", line) else None})
                        break
    out = {"inline": inline, "configs": configs}
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w") as fh:
        json.dump(out, fh, indent=2, ensure_ascii=False)
    by_tool = {}
    for x in inline:
        by_tool[x["tool"]] = by_tool.get(x["tool"], 0) + 1
    print(f"{len(inline)} inline suppressions" + (": " + ", ".join(f"{t} {n}" for t, n in sorted(by_tool.items())) if inline else ""))
    for c in configs:
        print(f"  {c['tool']} ignore config {c['file']}: {c['entries']} entries")
    for x in inline[:20]:
        print(f"  {x['file']} [{x['tool']}] {x['text'][:100]}")
    if len(inline) > 20:
        print(f"  ... {len(inline) - 20} more in {a.out}")
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
