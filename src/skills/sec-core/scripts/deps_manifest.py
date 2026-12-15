#!/usr/bin/env python3
"""Declared dependency versions where there is no lockfile, checked against OSV.

osv-scanner reads lockfiles. Without one (a Gradle project with a version catalog or a BoM, a .NET
project without packages.lock.json, a Podfile without Podfile.lock, a package.json without a lock)
it reports nothing, and outdated SDKs went unreported in field audits. This script reads the
manifests themselves, queries OSV (api.osv.dev) for each pinned version, and lists runtime and
framework versions (TargetFramework, Android SDK levels, iOS deployment target, Node engines) so
the auditor can check support status.

Usage: python3 deps_manifest.py <project root> [--out security-audit/raw/deps-manifest.json] [--offline]
"""

import argparse
import json
import os
import re
import sys
import urllib.request

SKIP = {"node_modules", ".git", "build", "dist", "out", "target", "Pods", ".gradle", "vendor", "security-audit",
        ".venv", "venv", "bin", "obj", ".dart_tool"}
LOCKS = {"package.json": ("package-lock.json", "yarn.lock", "pnpm-lock.yaml", "bun.lockb", "npm-shrinkwrap.json"),
         "pubspec.yaml": ("pubspec.lock",), "Podfile": ("Podfile.lock",), "Package.swift": ("Package.resolved",),
         "Cargo.toml": ("Cargo.lock",), "csproj": ("packages.lock.json",), "gradle": ("gradle.lockfile",)}
# "group:name:version", with an optional classifier and @type. The version may be interpolated
# ("$okhttpVersion", "${libs.x}") or a range: kept as declared, and listed as not queried
COORD = re.compile(r"""["']([\w.\-]+):([\w.\-]+):((?:\$\{[^}\n]*\}|[\w.\-+$\[\](),!])+)(?::[\w.\-${}]+)?(?:@\w+)?["']""")
# implementation("group:name") with the version from a BoM or a constraint, and the map notation
NO_VERSION = re.compile(r"""\b\w*(?:implementation|api|compileOnly|runtimeOnly|compile|kapt|ksp|annotationProcessor|classpath|platform)"""
                        r"""\s*\(?\s*["']([\w.\-]+):([\w.\-]+)["']""", re.I)
MAP_COORD = re.compile(r"""\bgroup\s*[:=]\s*["']([\w.\-]+)["']\s*,\s*name\s*[:=]\s*["']([\w.\-]+)["']"""
                       r"""(?:\s*,\s*version\s*[:=]\s*["']?([^"',)\s]+))?""")


def walk(root):
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in SKIP and not x.startswith(".")]
        for f in files:
            yield os.path.join(d, f)


# Gradle and NuGet lockfiles cover only their own project directory: an ancestor's lock does not lock a child
LOCAL_LOCKS = {"gradle", "csproj"}


def has_lock(path, kind, root):
    d = os.path.dirname(path)
    if kind in LOCAL_LOCKS:
        here = [d]
        if os.path.basename(path).endswith(".versions.toml"):  # gradle/libs.versions.toml belongs to the build root
            here.append(os.path.dirname(d))
        return any(os.path.exists(os.path.join(x, lock)) for x in here for lock in LOCKS[kind])
    # a lockfile in this directory or an ancestor up to the project root (monorepo workspaces), never above it:
    # a stray lockfile in a parent directory must not switch the OSV check off
    while True:
        if any(os.path.exists(os.path.join(d, x)) for x in LOCKS[kind]):
            return True
        if os.path.normpath(d) == os.path.normpath(root):
            return False
        parent = os.path.dirname(d)
        if parent == d or not d:
            return False
        d = parent


def read(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        return fh.read()


def lineno(text, pos):
    return text.count("\n", 0, pos) + 1


def pin(v):
    """The version to query: exact, or the lowest version a simple range allows; None when unknown."""
    v = v.strip().strip("\"'")
    if "$" in v:  # interpolated: "1.$minor" is not version 1
        return None, True
    m = re.match(r"^(?:\^|~>?|>=|=|==|v)?\s*(\d+(?:\.\d+){0,3}(?:[-+][\w.\-]+)?)", v)
    return (m.group(1), not re.match(r"^v?\d", v)) if m else (None, True)


def parse_catalog(path, text):
    out = []
    versions = dict(re.findall(r'^\s*([\w.\-]+)\s*=\s*"([^"]+)"', text.split("[libraries]")[0], re.M))
    libs = text.split("[libraries]", 1)[1].split("\n[", 1)[0] if "[libraries]" in text else ""
    base = len(text) - len(text.split("[libraries]", 1)[1]) if libs else 0
    for m in re.finditer(r'^\s*([\w.\-]+)\s*=\s*(.+)$', libs, re.M):
        body = m.group(2)
        mod = re.search(r'module\s*=\s*"([^"]+)"', body)
        grp, name = re.search(r'group\s*=\s*"([^"]+)"', body), re.search(r'name\s*=\s*"([^"]+)"', body)
        ver = re.search(r'version\.ref\s*=\s*"([^"]+)"', body)
        ver = versions.get(ver.group(1)) if ver else (re.search(r'version\s*=\s*"([^"]+)"', body) or [None, None])[1]
        coord = mod.group(1) if mod else (f"{grp.group(1)}:{name.group(1)}" if grp and name else None)
        if not coord and body.strip().startswith('"'):
            parts = body.strip().strip('"').split(":")
            if len(parts) == 3:
                coord, ver = ":".join(parts[:2]), parts[2]
        if coord:
            out.append(("Maven", coord, ver, lineno(text, base + m.start())))
    return out


def parse_gradle(path, text):
    return [("Maven", f"{m.group(1)}:{m.group(2)}", m.group(3) if rx.groups > 2 else None, lineno(text, m.start()))
            for rx in (COORD, MAP_COORD, NO_VERSION) for m in rx.finditer(text)]


def parse_package_json(path, text):
    try:
        doc = json.loads(text)
    except ValueError:
        return []
    out = []
    for sec in ("dependencies", "devDependencies", "optionalDependencies"):
        for n, v in (doc.get(sec) or {}).items():
            if isinstance(v, str) and not v.startswith(("file:", "link:", "workspace:", "git", "http")):
                out.append(("npm", n, v, lineno(text, text.find(f'"{n}"'))))
    return out


def parse_csproj(path, text):
    """PackageReference / PackageVersion elements, attributes in any order, version as an attribute
    (Version, VersionOverride) or a nested <Version> element; a package with no version is kept (not queried)."""
    out = []
    rx = re.compile(r"<(PackageReference|PackageVersion)\b([^>]*?)(?:/>|>(.*?)</\1\s*>)", re.I | re.S)
    for m in rx.finditer(text):
        attrs, body = m.group(2), m.group(3) or ""
        name = re.search(r'\b(?:Include|Update)\s*=\s*["\']([^"\']+)["\']', attrs, re.I)
        if not name:
            continue
        ver = (re.search(r'\bVersion(?:Override)?\s*=\s*["\']([^"\']+)["\']', attrs, re.I)
               or re.search(r"<Version(?:Override)?>\s*([^<\s]+)\s*</Version(?:Override)?>", body, re.I))
        out.append(("NuGet", name.group(1), ver.group(1) if ver else None, lineno(text, m.start())))
    return out


def parse_pubspec(path, text):
    """Top-level dependencies: and dev_dependencies: blocks, in any order (a substring split misread them)."""
    out = []
    for sec in re.finditer(r"^(dependencies|dev_dependencies|dependency_overrides):[ \t]*(?:#.*)?$\n((?:^[ \t]+.*\n?|^\s*\n)*)",
                           text, re.M):
        base = sec.start(2)
        for m in re.finditer(r"^  ([\w]+):[ \t]*[\"']?([\^~>=<\d][^\"'\s]*)?", sec.group(2), re.M):
            # "  name:" with no version (a path, git or sdk dependency on the following lines) is kept unqueried
            out.append(("Pub", m.group(1), m.group(2), lineno(text, base + m.start())))
    return out


def parse_podfile(path, text):
    return [("CocoaPods", m.group(1), m.group(2), lineno(text, m.start()))
            for m in re.finditer(r"""pod\s+['"]([^'"]+)['"]\s*,\s*['"]([^'"]+)['"]""", text)]


def parse_swift(path, text):
    rx = re.compile(r'\.package\(\s*url:\s*"([^"]+)"\s*,\s*(?:from:|exact:|\.upToNextMajor\(from:|\.upToNextMinor\(from:)\s*"([^"]+)"')
    # OSV names SwiftURL packages without the scheme: github.com/vapor/vapor (the full URL matches nothing)
    return [("SwiftURL", re.sub(r"^[a-z]+://|\.git$|/$", "", m.group(1)), m.group(2), lineno(text, m.start()))
            for m in rx.finditer(text)]


def parse_cargo(path, text):
    """[dependencies], [dev-dependencies], [build-dependencies], [workspace.dependencies],
    [target.'cfg(...)'.dependencies] and [dependencies.<name>] tables; a renamed dependency
    (alias = { package = "real-name", ... }) is queried under its registry name."""
    out = []
    tables = list(re.finditer(r"^[ \t]*\[\[?([^\[\]\n]+)\]\]?[ \t]*(?:#.*)?$", text, re.M))
    for i, t in enumerate(tables):
        head = t.group(1).strip()
        body_start = t.end()
        body = text[body_start:tables[i + 1].start() if i + 1 < len(tables) else len(text)]
        sub = re.fullmatch(r"(?:target\.(?:'[^']*'|\"[^\"]*\"|[\w\-]+)\.)?(?:workspace\.)?(?:dev-|build-)?dependencies(?:\.([\w\-]+))?", head)
        if not sub:
            continue
        if sub.group(1):  # [dependencies.openssl] with version = "..." in the table body
            ver = re.search(r'^\s*version\s*=\s*"([^"]+)"', body, re.M)
            pkg = re.search(r'^\s*package\s*=\s*"([^"]+)"', body, re.M)
            out.append(("crates.io", pkg.group(1) if pkg else sub.group(1), ver.group(1) if ver else None,
                        lineno(text, t.start())))
            continue
        for m in re.finditer(r'^[ \t]*([\w\-]+)[ \t]*=[ \t]*(?:"([^"]+)"|\{([^}]*)\})', body, re.M):
            name, ver, inline = m.group(1), m.group(2), m.group(3)
            if inline is not None:
                pv = re.search(r'\bversion\s*=\s*"([^"]+)"', inline)
                pk = re.search(r'\bpackage\s*=\s*"([^"]+)"', inline)
                ver, name = (pv.group(1) if pv else None), (pk.group(1) if pk else name)
            out.append(("crates.io", name, ver, lineno(text, body_start + m.start())))
    return out


RUNTIME = [
    ("csproj", re.compile(r"<TargetFrameworks?>([^<]+)</TargetFrameworks?>"), ".NET target framework"),
    ("csproj", re.compile(r'<PackageReference\s+Include="Microsoft\.Maui\.Controls"\s+Version="([^"]+)"'), ".NET MAUI"),
    ("gradle", re.compile(r"\b(compileSdk(?:Version)?|targetSdk(?:Version)?|minSdk(?:Version)?)\s*[=( ]\s*(\d+)"), "Android SDK level"),
    ("Podfile", re.compile(r"platform\s+:ios\s*,\s*['\"]([\d.]+)['\"]"), "iOS deployment target"),
    ("pbxproj", re.compile(r"IPHONEOS_DEPLOYMENT_TARGET\s*=\s*([\d.]+)"), "iOS deployment target"),
    ("package.json", re.compile(r'"node"\s*:\s*"([^"]+)"'), "Node engines"),
    ("pubspec.yaml", re.compile(r"sdk:\s*['\"]([^'\"]+)['\"]"), "Dart SDK"),
    ("go.mod", re.compile(r"^go\s+([\d.]+)", re.M), "Go"),
    ("pyproject.toml", re.compile(r'requires-python\s*=\s*"([^"]+)"'), "Python"),
]


def kind_of(name):
    if name == "libs.versions.toml" or name.endswith(".versions.toml"):
        return "catalog"
    if name.endswith((".gradle", ".gradle.kts")):
        return "gradle"
    if name.endswith(".csproj") or name in ("Directory.Packages.props", "Directory.Build.props"):
        return "csproj"
    if name.endswith(".pbxproj"):
        return "pbxproj"
    return name


PARSERS = {"catalog": (parse_catalog, "gradle"), "gradle": (parse_gradle, "gradle"),
           "package.json": (parse_package_json, "package.json"), "csproj": (parse_csproj, "csproj"),
           "pubspec.yaml": (parse_pubspec, "pubspec.yaml"), "Podfile": (parse_podfile, "Podfile"),
           "Package.swift": (parse_swift, "Package.swift"), "Cargo.toml": (parse_cargo, "Cargo.toml")}


def osv_query(deps):
    queries = [{"package": {"name": d["name"], "ecosystem": d["ecosystem"]}, "version": d["queried"]} for d in deps]
    results = []
    for i in range(0, len(queries), 500):
        req = urllib.request.Request("https://api.osv.dev/v1/querybatch", method="POST",
                                     data=json.dumps({"queries": queries[i:i + 500]}).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            results += json.load(r).get("results", [])
    return [[v["id"] for v in (r or {}).get("vulns", [])] for r in results]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("root")
    ap.add_argument("--out", default="security-audit/raw/deps-manifest.json")
    ap.add_argument("--offline", action="store_true", help="list declared versions without querying OSV")
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    deps, runtimes = [], []
    for path in walk(root):
        name = os.path.basename(path)
        kind = kind_of(name)
        rel = os.path.relpath(path, root)
        text = None
        if kind in PARSERS:
            parser, lock_kind = PARSERS[kind]
            text = read(path)
            locked = has_lock(path, lock_kind, root)
            for eco, pkg, ver, line in parser(path, text):
                q, is_range = pin(ver or "")
                deps.append({"ecosystem": eco, "name": pkg, "declared": ver, "queried": q, "range": is_range,
                             "file": f"{rel}:{line}", "lockfile": locked})
        for k, rx, label in RUNTIME:
            if k == kind:
                text = text if text is not None else read(path)
                for m in rx.finditer(text):
                    runtimes.append({"what": label + (f" ({m.group(1)})" if m.lastindex and m.lastindex > 1 else ""),
                                     "version": m.group(m.lastindex or 1), "file": f"{rel}:{lineno(text, m.start())}"})
    # one line per (what, version): build settings repeat the same value per target and configuration
    seen = {}
    for r in runtimes:
        key = (r["what"], r["version"])
        if key in seen:
            seen[key]["occurrences"] += 1
        else:
            seen[key] = {**r, "occurrences": 1}
    runtimes = list(seen.values())
    # osv-scanner already covers locked dependencies; query only the unlocked ones it cannot see
    todo = [d for d in deps if not d["lockfile"] and d["queried"] and d["ecosystem"] != "CocoaPods"]
    status = "offline" if a.offline else "ok"
    if todo and not a.offline:
        try:
            for d, ids in zip(todo, osv_query(todo)):
                d["vulns"] = ids
        except OSError as e:
            status = f"OSV unreachable: {e}"
    out = {"osv": status, "dependencies": deps, "runtimes": runtimes,
           "notQueried": [f"{d['ecosystem']} {d['name']} {d['declared']} ({d['file']})" for d in deps
                          if not d["lockfile"] and (not d["queried"] or d["ecosystem"] == "CocoaPods")]}
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w") as fh:
        json.dump(out, fh, indent=2)
    unlocked = [d for d in deps if not d["lockfile"]]
    vulnerable = [d for d in unlocked if d.get("vulns")]
    print(f"{len(deps)} declared dependencies, {len(unlocked)} without a lockfile; OSV: {status}")
    for d in vulnerable:
        print(f"  {d['ecosystem']} {d['name']} {d['declared']}{' (lowest of range)' if d['range'] else ''}: "
              f"{', '.join(d['vulns'][:6])}  {d['file']}")
    if out["notQueried"]:
        print(f"  not queried (no exact version, or no OSV data for the ecosystem): {len(out['notQueried'])}")
    for r in runtimes:
        print(f"  runtime: {r['what']} {r['version']}  {r['file']}" + (f" (+{r['occurrences'] - 1} more)" if r["occurrences"] > 1 else ""))
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
