#!/usr/bin/env python3
"""Declared dependency versions where there is no lockfile, checked against OSV.

osv-scanner reads lockfiles. Without one (a Gradle project with a version catalog or a BoM, a .NET
project without packages.lock.json, a Podfile without Podfile.lock, a package.json without a lock)
it reports nothing, and outdated SDKs went unreported in field audits. This script reads the
manifests themselves, queries OSV (api.osv.dev) for each pinned version, and lists runtime and
framework versions (TargetFramework, Android SDK levels, iOS deployment target, Node engines) so
the auditor can check support status.

TOML, XML and JSON manifests are read with real parsers. Gradle, Podfile, Package.swift and pubspec have none
in the standard library and are matched with patterns; whatever looks like a dependency there and was not
understood, and every manifest a parser rejected, is listed under "unparsed" instead of disappearing.
Manifests of ecosystems this script does not read (pyproject.toml, composer.json, Gemfile, ...) are listed under
"unsupported" when they have no lockfile beside them.

Usage: python3 deps_manifest.py <project root> [--out security-audit/raw/deps-manifest.json] [--offline]
"""

import argparse
import json
import os
import re
import sys
import urllib.request
import xml.parsers.expat

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from redact import decode, redact  # noqa: E402
from report_common import MAX_READ, UnsafeOutput, open_output, read_project_bytes  # noqa: E402

try:
    import tomllib
except ImportError:  # Python < 3.11
    try:
        import tomli as tomllib
    except ImportError:
        try:
            from pip._vendor import tomli as tomllib
        except ImportError:
            tomllib = None

SKIP = {"node_modules", ".git", "build", "dist", "out", "target", "Pods", ".gradle", "vendor", "security-audit",
        ".venv", "venv", "bin", "obj", ".dart_tool"}
LOCKS = {"package.json": ("package-lock.json", "yarn.lock", "pnpm-lock.yaml", "bun.lockb", "bun.lock", "npm-shrinkwrap.json"),
         "pubspec.yaml": ("pubspec.lock",), "Podfile": ("Podfile.lock",), "Package.swift": ("Package.resolved",),
         "Cargo.toml": ("Cargo.lock",), "csproj": ("packages.lock.json",), "gradle": ("gradle.lockfile",)}
# "group:name:version", with an optional classifier and @type. The version may be interpolated
# ("$okhttpVersion", "${libs.x}") or a range: kept as declared, and listed as not queried
# Manifests with dependencies this script does not read, and the lockfiles osv-scanner reads instead
UNSUPPORTED = {"pyproject.toml": ("poetry.lock", "uv.lock", "pdm.lock", "pylock.toml", "requirements.txt"), "setup.py": ("requirements.txt", "poetry.lock", "uv.lock"),
               "setup.cfg": ("requirements.txt", "poetry.lock", "uv.lock"), "Pipfile": ("Pipfile.lock",), "composer.json": ("composer.lock",), "Gemfile": ("Gemfile.lock",),
               "build.sbt": (), "mix.exs": ("mix.lock",), "Cartfile": ("Cartfile.resolved",), "deno.json": ("deno.lock",), "deno.jsonc": ("deno.lock",),
               "environment.yml": ("conda-lock.yml",), "vcpkg.json": (), "conanfile.txt": ("conan.lock",), "paket.dependencies": ("paket.lock",), "MODULE.bazel": ("MODULE.bazel.lock",),
               "Scarb.toml": ("Scarb.lock",), "Move.toml": ("Move.lock",), "bower.json": (), "pnpm-workspace.yaml": ("pnpm-lock.yaml",)}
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


ROOT = None  # the scanned project root, set in main(); manifests are read only inside it


def read(path):
    return decode(read_project_bytes(path, ROOT or os.path.dirname(os.path.abspath(path)), MAX_READ))


def lineno(text, pos):
    return text.count("\n", 0, pos) + 1


def pin(v):
    """The version to query: exact, or the lowest version a simple range allows; None when unknown."""
    v = v.strip().strip("\"'")
    if len(v) > 200 or "$" in v or re.match(r"^\D*[\d.]*\.?[*+xX]", v):  # "1.$minor" is not version 1, nor is "1.+" or "1.2.x"
        return None, True
    m = re.match(r"^(?:\^|~>?|>=|==?|v)?\s*(\d[A-Za-z0-9]*(?:[.\-+_][A-Za-z0-9]+)*)(?=$|[\s,<>=|!])", v)
    return (m.group(1), not re.match(r"^v?\d", v)) if m else (None, True)


class Unparsed(Exception):
    """The manifest could not be read; the reason goes to the unparsed list."""


# Each parser returns (dependencies, leftovers): (ecosystem, name, version or None, line) and (line, text)

def load_toml(text):
    if tomllib is None:
        raise Unparsed("no TOML parser: use Python 3.11+ or install tomli")
    try:
        return tomllib.loads(text.lstrip("﻿"))
    except (ValueError, RecursionError) as e:  # TOMLDecodeError is a ValueError, and so is an oversized integer
        raise Unparsed(f"invalid TOML: {e}")


def key_line(text, name):
    """Best-effort line of a TOML key or table; 1 when it cannot be found."""
    n = re.escape(name)
    m = re.search(rf"""(?m)^[ \t]*(?:["']?{n}["']?[ \t]*[.=]|\[[^\]\n]*[."']{n}["']?[ \t]*\])""", text)
    return lineno(text, m.start()) if m else 1


def as_dict(x):
    return x if isinstance(x, dict) else {}


def toml_version(v, versions=None):
    """A version given as a string, {ref = "x"} or a Gradle rich version."""
    if isinstance(v, dict):
        if "ref" in v:
            return toml_version((versions or {}).get(str(v["ref"]))) or f"${v['ref']}"
        v = v.get("strictly") or v.get("require") or v.get("prefer")
    return v if isinstance(v, str) else None


def parse_catalog(path, text):
    doc = load_toml(text)
    versions, out, left = as_dict(doc.get("versions")), [], []
    for alias, v in as_dict(doc.get("libraries")).items():
        line, coord, ver = key_line(text, alias), None, None
        if isinstance(v, str):
            parts = v.split(":")
            if len(parts) >= 2:
                coord, ver = ":".join(parts[:2]), parts[2] if len(parts) > 2 else None
        elif isinstance(v, dict):
            coord = v.get("module") or (f"{v['group']}:{v['name']}" if "group" in v and "name" in v else None)
            ver = toml_version(v.get("version"), versions)
        if coord:
            out.append(("Maven", coord, ver, line))
        else:
            left.append((line, f"{alias} = {v}"))
    for alias, v in as_dict(doc.get("plugins")).items():
        pid, ver = (v.rsplit(":", 1) + [None])[:2] if isinstance(v, str) else (as_dict(v).get("id"), toml_version(as_dict(v).get("version"), versions))
        if pid:
            out.append(("Maven", plugin(pid), ver, key_line(text, alias)))
        else:
            left.append((key_line(text, alias), f"{alias} = {v}"))
    return out, left


def plugin(pid):
    """The marker artifact a Gradle plugin id resolves to."""
    return f"{pid}:{pid}.gradle.plugin"


def parse_cargo(path, text):
    """Every dependency table of a Cargo.toml; a renamed dependency is listed under its registry name."""
    doc = load_toml(text)
    scopes = [doc, as_dict(doc.get("workspace")), *map(as_dict, as_dict(doc.get("target")).values())]
    # [patch.<registry>] and [replace] swap the source of a package: what they name is what gets built
    scopes += [{"dependencies": as_dict(x)} for x in as_dict(doc.get("patch")).values()]
    scopes.append({"dependencies": {str(k).rsplit(":", 1)[0]: v for k, v in as_dict(doc.get("replace")).items()}})
    out, left = [], []
    for scope in scopes:
        for sec in ("dependencies", "dev-dependencies", "build-dependencies", "dev_dependencies", "build_dependencies"):
            for name, v in as_dict(scope.get(sec)).items():
                line = key_line(text, name)
                if isinstance(v, str):
                    out.append(("crates.io", name, v, line))
                elif isinstance(v, dict):
                    out.append(("crates.io", v.get("package") or name, toml_version(v.get("version")), line))
                else:
                    left.append((line, f"{name} = {v}"))
    return out, left


def blank(text, line_comment, block=True):
    """Comments replaced by spaces, so offsets and line numbers stay; markers inside strings are left alone."""
    rx = (r'"""[\s\S]*?"""|"(?:[^"\\\n]|\\.)*"|' + r"'(?:[^'\\\n]|\\.)*'|" + line_comment + r"[^\n]*"
          + (r"|/\*[\s\S]*?(?:\*/|\Z)" if block else ""))
    return re.sub(rx, lambda m: m.group(0) if m.group(0)[0] in "\"'" else re.sub(r"[^\n]", " ", m.group(0)), text)


def block_at(text, start, pair="{}"):
    """Offset just past the bracket that closes the one at text[start]; strings are skipped."""
    depth = 0
    for m in re.finditer(r'"(?:[^"\\\n]|\\.)*"|' + r"'(?:[^'\\\n]|\\.)*'|[" + re.escape(pair) + "]", text[start:]):
        c = m.group(0)
        depth += (c == pair[0]) - (c == pair[1])
        if not depth and c == pair[1]:
            return start + m.end()
    return len(text)


# Lines in a dependencies block that declare nothing to look up, or whose version is declared elsewhere:
# catalog accessors (read from the catalog itself), project modules, local files, block syntax
GRADLE_KNOWN = re.compile(r"""^(?:[{}()\s,;]*|(?:constraints|components|modules|attributes|capabilities|artifact|because|reason|"""
                          r"""exclude|transitive|force|changing|version|strictly|prefer|reject|require|isTransitive|isChanging|"""
                          r"""(?:implementation|api)\.?because)\b.*|(?:\}\s*)?(?:else\s*)?(?:(?:if|for|while)\s*\((?:[^()]|\([^()]*\))*\)\s*)?\{?)$""")
GRADLE_PLUGIN = re.compile(r"""\b(id|kotlin)\s*\(?\s*["']([\w.\-]+)["']\s*\)?\s*\.?\s*version\s*\(?\s*(?:["']([^"'\n]+)["']|([A-Za-z_][\w.]*))""")
# settings.gradle catalogs: library("alias", "group", "name").version("1.0") / .versionRef("x") / .withoutVersion()
GRADLE_LIBRARY = re.compile(r"""\blibrary\s*\(\s*["'][^"'\n]+["']\s*,\s*["']([\w.\-]+)["']\s*,\s*["']([\w.\-]+)["']\s*\)(?:\s*\.\s*(version|versionRef)\s*\(\s*["']([^"'\n]+)["'])?""")
# a coordinate in a map of dependencies, without a version or with one added to it: okhttp: "g:n:" + v
GRADLE_MAP = re.compile(r"""[:=]\s*["']([A-Za-z][\w\-]*(?:\.[\w\-]+)+):([\w.\-]+)(?::["']\s*\+\s*([\w.]+)|["'])""")
GRADLE_LOCAL = re.compile(r"\b(?:project|projects|files|fileTree|gradleApi|localGroovy|gradleTestKit|gradleKotlinDsl)\s*[(.]|\blibs\.[\w.]+")


READ = "\x00"  # stands for a coordinate that was read


def parse_gradle(path, text):
    code = blank(text, "//")
    out, left, spans = [], [], []
    for rx in (COORD, MAP_COORD, NO_VERSION):
        for m in rx.finditer(code):
            out.append(("Maven", f"{m.group(1)}:{m.group(2)}", m.group(3) if rx.groups > 2 else None, lineno(code, m.start())))
            spans.append(m.span())
    for m in GRADLE_PLUGIN.finditer(code):
        pid = ("org.jetbrains.kotlin." if m.group(1) == "kotlin" else "") + m.group(2)
        out.append(("Maven", plugin(pid), m.group(3) or f"${m.group(4)}", lineno(code, m.start())))
    for m in GRADLE_LIBRARY.finditer(code):
        ref = re.search(r"""\bversion\s*\(\s*["']""" + re.escape(m.group(4) or "") + r"""["']\s*,\s*["']([^"'\n]+)["']""", code) if m.group(3) == "versionRef" else None
        ver = ref.group(1) if ref else f"${m.group(4)}" if m.group(3) == "versionRef" else m.group(4)
        out.append(("Maven", f"{m.group(1)}:{m.group(2)}", ver, lineno(code, m.start())))
    for m in GRADLE_MAP.finditer(code):
        out.append(("Maven", f"{m.group(1)}:{m.group(2)}", f"${m.group(3)}" if m.group(3) else None, lineno(code, m.start())))
        spans.append(m.span())
    # an interpolated group or name cannot be resolved: list the line
    for m in re.finditer(r"""["'](?=[^"'\n]*\$)[\w.\-${}]+:[\w.\-${}]+:[^"'\s]+["']""", code):
        if not any(a < m.end() and m.start() < b for a, b in spans):
            left.append((lineno(code, m.start()), m.group(0)))
            spans.append(m.span())
    # What was read is replaced by a marker, so the rest of its line (a second declaration) is still looked at
    rest = list(code)
    for a, b in spans:
        rest[a:b] = [c if c == "\n" else READ for c in code[a:b]]
    rest = "".join(rest)
    for m in re.finditer(r"\bdependencies\s*\{", code):
        # statement by statement: one line may hold several, between ";" and braces
        for st in re.finditer(r'(?:"(?:[^"\\\n]|\\.)*"|' + r"'(?:[^'\\\n]|\\.)*'|[^;{}\n])+", rest[m.end():block_at(code, m.end() - 1)]):
            text_ = st.group(0).strip()
            known = READ in text_ or GRADLE_LOCAL.search(text_)
            # implementation("g:a:1.0", deps.b): an argument after the ones that were read
            args = re.sub(GRADLE_LOCAL.pattern + r"(?:[^()]*\))?", READ, text_)
            if GRADLE_KNOWN.match(text_) or known and not re.search(r",\s*[A-Za-z_][\w.]*\s*(?:\(|,|\)|$)", args):
                continue
            start = m.end() + st.start()
            whole = code[start:start + len(st.group(0))].strip()
            left.append((lineno(code, start + len(st.group(0)) - len(st.group(0).lstrip())), whole))
    return out, left


def parse_package_json(path, text):
    try:
        doc = as_dict(json.loads(text.lstrip("﻿")))
    except (ValueError, RecursionError) as e:
        raise Unparsed(f"invalid JSON: {e}")
    out, left = [], []

    def overrides(d):  # nested: {"a": {"b": "1.0", ".": "2.0"}}, "a>b": "1.0"
        for n, v in as_dict(d).items():
            # the package is the end of the path: "**/lodash", "webpack/minimist", "a>b", "@s/a/@s/b@^1"
            segs = n.split(">")[-1].split("/")
            name = re.sub(r"(?<=.)@.*$", "", "/".join(segs[-2:]) if len(segs) > 1 and segs[-2].startswith("@") else segs[-1])
            if isinstance(v, dict):
                yield from ((name if k == "." else k, x) for k, x in overrides(v))
            else:
                yield name, v

    sections = [list(as_dict(doc.get(s)).items()) for s in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies")]
    sections += [list(overrides(d)) for d in (doc.get("overrides"), doc.get("resolutions"), as_dict(doc.get("pnpm")).get("overrides"))]
    for items in sections:
        for n, v in items:
            line = lineno(text, max(0, text.find(f'"{n}"')))
            if not isinstance(v, str):
                left.append((line, f"{n}: {v}"))
                continue
            alias = re.match(r"^npm:(@?[^@]+)(?:@(.+))?$", v)  # "x": "npm:real-name@1.2.3"
            out.append(("npm", alias.group(1), alias.group(2), line) if alias else ("npm", n, v, line))
    return out, left


def parse_csproj(path, text):
    """PackageReference, PackageVersion, GlobalPackageReference (attributes or nested elements, any order) and
    the <package> entries of packages.config; a package with no version is kept, not queried."""
    if re.search(r"<!(?:DOCTYPE|ENTITY)", text, re.I):
        raise Unparsed("XML with a DTD is not parsed")
    p = xml.parsers.expat.ParserCreate()
    out, stack = [], []

    def start(tag, attrs):
        stack.append({"tag": tag.split(":")[-1].lower(), "attrs": {k.lower(): v for k, v in attrs.items()}, "text": "",
                      "line": p.CurrentLineNumber, "child": {}})

    def end(tag):
        e = stack.pop()
        if stack:
            stack[-1]["child"][e["tag"]] = e["text"].strip()
        at = {**e["child"], **e["attrs"]}
        if e["tag"] in ("packagereference", "packageversion", "globalpackagereference", "packagedownload", "dotnetclitoolreference"):
            name = at.get("include") or at.get("update")
            ver = at.get("versionoverride") or at.get("version")
        elif e["tag"] == "package" and "id" in e["attrs"]:
            name, ver = at["id"], at.get("version")
        else:
            return
        for n in (name or "").split(";"):
            if n.strip():
                out.append(("NuGet", n.strip(), ver or None, e["line"]))

    def chars(data):
        if stack:
            stack[-1]["text"] += data

    p.StartElementHandler, p.EndElementHandler, p.CharacterDataHandler = start, end, chars
    try:
        p.Parse(re.sub(r"^\s*<\?xml[^>]*\?>", lambda m: re.sub(r"[^\n]", " ", m.group(0)), text.lstrip("﻿")), True)
    except xml.parsers.expat.ExpatError as e:
        raise Unparsed(f"invalid XML: {e}")
    return out, []


PUB_SECTION = re.compile(r"""^["']?(dependencies|dev_dependencies|dependency_overrides)["']?\s*:(.*)$""")


def parse_pubspec(path, text):
    """The dependency sections, read by indentation: "name: version", "name:" followed by a nested source, or an
    inline {version: ...}. A section or entry in another form goes to the leftovers."""
    out, left = [], []
    lines = [re.sub(r"(^|\s)#.*$", "", x).rstrip() for x in text.splitlines()]
    i = 0
    while i < len(lines):
        m = PUB_SECTION.match(lines[i])
        i += 1
        if not m:
            continue
        if m.group(2).strip() not in ("", "{}", "null", "~"):
            left.append((i, lines[i - 1]))
            continue
        level, cur = None, None
        while i < len(lines) and (not lines[i].strip() or lines[i][0] in " \t"):
            line, i = lines[i], i + 1
            if not line.strip():
                continue
            ind = len(line) - len(line.lstrip())
            level = ind if level is None else level
            if ind > level and cur is not None:  # nested under the entry: hosted / git / path / sdk / version
                v = re.match(r"""^\s*["']?version["']?\s*:\s*["']?([^"']+)["']?$""", line)
                if v:
                    out[cur] = out[cur][:2] + (v.group(1).strip(),) + out[cur][3:]
                continue
            e = re.match(r"""^\s*["']?([\w]+)["']?\s*:\s*(.*)$""", line) if ind == level else None
            if not e:
                left.append((i, line.strip()))
                cur = None
                continue
            val = e.group(2).strip()
            if val.startswith("{"):
                v = re.search(r"""\bversion["']?\s*:\s*["']?([^"',}]+)""", val)
                val = v.group(1).strip() if v else ""
            cur = len(out)
            out.append(("Pub", e.group(1), val.strip("\"'") or None, i))
    return out, left


def parse_podfile(path, text):
    code = blank(text, "#", block=False)
    out, left = [], []
    for p in re.finditer(r"""(?:(?<=[\n;{|])|\bdo\b|\bthen\b|\A)[ \t]*pod\b(?!\s*=)([^\n]*)""", code):
        line = lineno(code, p.start(1))
        # the version may follow on the next line
        m = re.match(r"""[\s(]*['"]([^'"\n]+)['"][ \t]*(?:,\s*(?:['"]([^'"\n]+)['"])?)?""", code[p.start(1):p.start(1) + 500])
        if m:
            out.append(("CocoaPods", m.group(1), m.group(2), line))
        else:
            left.append((line, p.group(0).strip()))
    return out, left


def parse_swift(path, text):
    code = blank(text, "//")
    out, left = [], []
    for m in re.finditer(r"\.package\s*\(", code):
        body, line = code[m.end():block_at(code, m.end() - 1, "()") - 1], lineno(code, m.start())
        url = re.search(r'\burl:\s*"([^"]+)"', body)
        if not url:
            if not re.search(r"\bpath:", body):  # a local package has nothing to look up
                left.append((line, " ".join(body.split())))
            continue
        ver = (re.search(r'(?:\bfrom:|\bexact:|\.exact\()\s*"([^"]+)"', body)
               or re.search(r'^\s*,\s*"(\d[^"]*)"\s*\.\.[.<]', body[url.end():]))
        # OSV names SwiftURL packages without the scheme: github.com/vapor/vapor (the full URL matches nothing)
        name = re.sub(r"^(?:[a-z+]+://)?(?:[^@/]+@)?|(?:\.git)?/?$", "", url.group(1)).replace(":", "/", 1)
        out.append(("SwiftURL", name, ver.group(1) if ver else None, line))
    return out, left


RUNTIME = [
    ("csproj", re.compile(r"<TargetFrameworks?>([^<]+)</TargetFrameworks?>"), ".NET target framework"),
    ("csproj", re.compile(r'<PackageReference\s+Include="Microsoft\.Maui\.Controls"\s+Version="([^"]+)"'), ".NET MAUI"),
    ("gradle", re.compile(r"\b(compileSdk(?:Version)?|targetSdk(?:Version)?|minSdk(?:Version)?)\s*[=( ]\s*(\d+)"), "Android SDK level"),
    ("Podfile", re.compile(r"platform\s+:ios\s*,\s*['\"]([\d.]+)['\"]"), "iOS deployment target"),
    ("pbxproj", re.compile(r"IPHONEOS_DEPLOYMENT_TARGET\s*=\s*([\d.]+)"), "iOS deployment target"),
    ("package.json", re.compile(r'"engines"\s*:\s*\{[^{}]*?"node"\s*:\s*"([^"]+)"'), "Node engines"),
    ("pubspec.yaml", re.compile(r"sdk:\s*['\"]([^'\"]+)['\"]"), "Dart SDK"),
    ("go.mod", re.compile(r"^go\s+([\d.]+)", re.M), "Go"),
    ("pyproject.toml", re.compile(r'requires-python\s*=\s*"([^"]+)"'), "Python"),
]


def kind_of(name):
    if name == "libs.versions.toml" or name.endswith(".versions.toml"):
        return "catalog"
    if name.endswith((".gradle", ".gradle.kts", ".gradle.dcl")):
        return "gradle"
    if name.endswith(".csproj") or name.endswith((".fsproj", ".vbproj", ".props", ".targets")) or name == "packages.config":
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
    sys.stdout.reconfigure(errors="backslashreplace")  # names are the project's own: a lone surrogate must not stop the output
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("root")
    ap.add_argument("--out", default="security-audit/raw/deps-manifest.json")
    ap.add_argument("--offline", action="store_true", help="list declared versions without querying OSV")
    a = ap.parse_args()
    global ROOT
    root = ROOT = os.path.abspath(a.root)
    deps, runtimes, unparsed, unsupported = [], [], [], []
    for path in walk(root):
        name = os.path.basename(path)
        kind = kind_of(name)
        rel = os.path.relpath(path, root)
        if name in UNSUPPORTED and not any(os.path.exists(os.path.join(x, lock)) for x in {os.path.dirname(path), root} for lock in UNSUPPORTED[name]):
            unsupported.append(rel)
        if kind not in PARSERS and kind not in {k for k, _, _ in RUNTIME}:
            continue
        try:
            text = read(path)
        except OSError as e:  # a dangling link or an unreadable file must not end the scan
            unparsed.append({"file": rel, "text": None, "reason": f"cannot be read: {e.strerror or e}", "lockfile": False})
            continue
        if kind in PARSERS:
            parser, lock_kind = PARSERS[kind]
            locked = has_lock(path, lock_kind, root)
            try:
                found, left = parser(path, text)
            except Exception as e:  # whatever one odd manifest does, the others are still scanned and this one is listed
                found, left = [], []
                reason = str(e) if isinstance(e, Unparsed) else f"parser failed: {type(e).__name__}"
                unparsed.append({"file": rel, "text": None, "reason": redact(reason), "lockfile": locked})
            unparsed += [{"file": f"{rel}:{line}", "text": redact(str(x))[:200], "reason": "not understood", "lockfile": locked}
                         for line, x in left]
            for eco, pkg, ver, line in dict.fromkeys((e, str(p), str(v) if v is not None else None, n) for e, p, v, n in found):
                # a git or tarball source may carry credentials in its URL
                ver = redact(ver) if ver else None
                q, is_range = pin(ver or "")
                deps.append({"ecosystem": eco, "name": pkg, "declared": ver, "queried": q, "range": is_range,
                             "file": f"{rel}:{line}", "lockfile": locked})
        for k, rx, label in RUNTIME:
            if k == kind:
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
    out = {"osv": status, "dependencies": deps, "runtimes": runtimes, "unparsed": unparsed, "unsupported": unsupported,
           "notQueried": [f"{d['ecosystem']} {d['name']} {d['declared']} ({d['file']})" for d in deps
                          if not d["lockfile"] and (not d["queried"] or d["ecosystem"] == "CocoaPods")]}
    try:
        fh = open_output(a.out)
    except UnsafeOutput as e:
        sys.exit(f"{os.path.basename(__file__)}: {e}")
    with fh:
        json.dump(out, fh, indent=2)
    unlocked = [d for d in deps if not d["lockfile"]]
    vulnerable = [d for d in unlocked if d.get("vulns")]
    print(f"{len(deps)} declared dependencies, {len(unlocked)} without a lockfile; OSV: {status}")
    for d in vulnerable:
        print(f"  {d['ecosystem']} {d['name']} {d['declared']}{' (lowest of range)' if d['range'] else ''}: "
              f"{', '.join(d['vulns'][:6])}  {d['file']}")
    if out["notQueried"]:
        print(f"  not queried (no exact version, or no OSV data for the ecosystem): {len(out['notQueried'])}")
    if unsupported:
        print(f"  not read by this script and without a lockfile, check by hand: {', '.join(unsupported[:10])}"
              + (f" ... {len(unsupported) - 10} more" if len(unsupported) > 10 else ""))
    open_left = [u for u in unparsed if not u["lockfile"]]
    if open_left:
        print(f"  NOT UNDERSTOOD, check by hand: {len(open_left)} (unparsed)")
        for u in open_left[:20]:
            print(f"    {u['file']}  {u['text'] or u['reason']}")
        if len(open_left) > 20:
            print(f"    ... {len(open_left) - 20} more in {a.out}")
    for r in runtimes:
        print(f"  runtime: {r['what']} {r['version']}  {r['file']}" + (f" (+{r['occurrences'] - 1} more)" if r["occurrences"] > 1 else ""))
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
