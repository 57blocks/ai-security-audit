import json
import os
import tempfile
import unittest

from helpers import run

import deps_manifest as D


def names(found):
    return {n: v for _, n, v, _ in found}


class Parsers(unittest.TestCase):
    def test_cargo(self):
        found, left = D.parse_cargo("", '''[package]
name = "x"
  [dependencies] # runtime crates
openssl = "0.10"
tls = { package = "rustls", version = "0.21" }
local = { path = "../l" }
dotted.version = "2.0"
multi = { version = "3.0", features = [
  "a", # ]
] }
[[bin]]
name = "tool"
[dev-dependencies]	# t
rand = "0.8"
[dependencies.serde] # s
version = "1.0"
[target.'cfg(unix)'.dependencies]
nix = "0.27"
[workspace.dependencies]
tokio = "1.2"
''')
        self.assertEqual(names(found), {"openssl": "0.10", "rustls": "0.21", "local": None, "dotted": "2.0", "multi": "3.0",
                                        "rand": "0.8", "serde": "1.0", "nix": "0.27", "tokio": "1.2"})
        self.assertEqual(left, [])
        self.assertEqual([x[3] for x in found if x[1] == "openssl"], [4])

    def test_catalog(self):
        found, left = D.parse_catalog("", '''[libraries] # before the versions
a = { module = "g:a", version.ref = "v" }
b = { group = "g", name = "b", version = { strictly = "2.0" } }
c = "g:c:3.0"
d = { module = "g:d" }
e = { module = "g:e", version.ref = "missing" }
[versions]
v = "1.0"
''')
        self.assertEqual(names(found), {"g:a": "1.0", "g:b": "2.0", "g:c": "3.0", "g:d": None, "g:e": "$missing"})
        self.assertEqual(left, [])

    def test_gradle(self):
        found, left = D.parse_gradle("", '''dependencies {
    // implementation("old:gone:1.0")
    implementation("a:interp:$v")
    implementation "a:brace:${rootProject.ext.v}"
    api 'a:exact:1.2.3'
    implementation("a:range:[1.0,2.0)")
    implementation 'a:classifier:1.0:linux@aar'
    implementation(platform("a:bom:32.0.0"))
    implementation("a:managed") { exclude group: "z" }
    compile group: 'a', name: 'map', version: '1.4'
    implementation(libs.okhttp)
    implementation project(":core")
    implementation(deps.custom)
    addOurLibraries()
}
repositories { maven { url "https://x//y" } }
''')
        self.assertEqual(names(found), {"a:interp": "$v", "a:brace": "${rootProject.ext.v}", "a:exact": "1.2.3", "a:range": "[1.0,2.0)",
                                        "a:classifier": "1.0", "a:bom": "32.0.0", "a:managed": None, "a:map": "1.4"})
        self.assertEqual(left, [(13, "implementation(deps.custom)"), (14, "addOurLibraries()")])

    def test_nuget(self):
        found, _ = D.parse_csproj("", '''<?xml version="1.0" encoding="utf-8"?>
<Project><ItemGroup>
<!-- <PackageReference Include="Gone" Version="1" /> -->
<PackageReference Version="1.0" Include="Reordered" />
<PackageReference Include="Nested"><PrivateAssets>all</PrivateAssets><Version>2.0</Version></PackageReference>
<PackageReference Include="Spread"
   Condition="'$(X)' &gt; '1'" Version="3.0"/>
<PackageReference Include="Central" /><PackageReference Include="Prop" Version="$(V)" />
</ItemGroup></Project>''')
        self.assertEqual(names(found), {"Reordered": "1.0", "Nested": "2.0", "Spread": "3.0", "Central": None, "Prop": "$(V)"})
        self.assertEqual(names(D.parse_csproj("", '<packages><package id="Old" version="4.0"/></packages>')[0]), {"Old": "4.0"})

    def test_pubspec(self):
        found, left = D.parse_pubspec("", '''name: x
dev_dependencies:
    lints: ^2.0.0
dependencies: # runtime packages
  http: ^1.0.0   # c
  "quoted": '>=2.0.0 <3.0.0'
  flutter:
    sdk: flutter
  hosted:
    hosted: https://h
    version: ^4.0.0
  inline: {version: ^5.0.0, hosted: h}

  ? odd
flutter:
  assets: 1
dependency_overrides: {a: 1.0.0}
''')
        self.assertEqual(names(found), {"lints": "^2.0.0", "http": "^1.0.0", "quoted": ">=2.0.0 <3.0.0", "flutter": None,
                                        "hosted": "^4.0.0", "inline": "^5.0.0"})
        self.assertEqual([x[0] for x in left], [14, 17])

    def test_podfile(self):
        found, left = D.parse_podfile("", '''# pod 'Gone', '1.0'
pod 'A', '~> 1.0'
pod 'B'
pod 'C', :git => 'https://x'
pod("D", "2.0")
pod name, version
''')
        self.assertEqual(names(found), {"A": "~> 1.0", "B": None, "C": None, "D": "2.0"})
        self.assertEqual(left, [(6, "pod name, version")])

    def test_swift(self):
        found, left = D.parse_swift("", '''dependencies: [
 .package(url: "https://github.com/a/from.git", from: "1.0.0"),
 .package(name: "N", url: "https://github.com/a/named", .upToNextMajor(from: "2.0.0")),
 .package(url: "git@github.com:a/ssh.git", .exact("3.0.0")),
 .package(url: "https://github.com/a/range", "4.0.0"..<"5.0.0"),
 .package(url: "https://github.com/a/branch", branch: "main"),
 // .package(url: "https://github.com/a/gone", from: "1.0.0"),
 .package(path: "../local"),
 .package(id: "reg.pkg", from: "1.0.0"),
]''')
        self.assertEqual(names(found), {"github.com/a/from": "1.0.0", "github.com/a/named": "2.0.0", "github.com/a/ssh": "3.0.0",
                                        "github.com/a/range": "4.0.0", "github.com/a/branch": None})
        self.assertEqual([x[0] for x in left], [9])

    def test_npm(self):
        found, left = D.parse_package_json("", json.dumps({"dependencies": {"a": "^1.0.0", "b": "npm:@s/real@2.0.0", "c": "file:../c",
                                                                           "d": {"x": 1}}}))
        self.assertEqual(names(found), {"a": "^1.0.0", "@s/real": "2.0.0", "c": "file:../c"})
        self.assertEqual(len(left), 1)

    def test_gradle_forms_outside_a_plain_block(self):
        found, left = D.parse_gradle("", '''plugins { id("org.x.boot") version "2.5.0" }
ext.deps = [ok: "com.sq.ok:http:" + v, fire: 'com.goo.fire:msg']
dependencies {
  if (a) { implementation "b:c:1.0" }
  if (b) implementation(deps.foo)
  else implementation("$grp:name:1.0")
}
versionCatalogs { libs { version("ok", "4.0"); library("http", "com.sq", "http").versionRef("ok"); library("z", "com.sq", "z").version("5.0") } }
''')
        self.assertEqual(names(found), {"org.x.boot:org.x.boot.gradle.plugin": "2.5.0", "com.sq.ok:http": "$v", "com.goo.fire:msg": None, "b:c": "1.0",
                                        "com.sq:http": "4.0", "com.sq:z": "5.0"})
        self.assertEqual(sorted(x[0] for x in left), [5, 6])

    def test_more_tables(self):
        self.assertEqual(names(D.parse_cargo("", '[patch.crates-io]\na = { git = "x", version = "1.0" }\n[replace]\n"b:0.2.0" = { path = "b" }\n')[0]), {"a": "1.0", "b": None})
        self.assertEqual(names(D.parse_catalog("", '[versions]\nv = "1.0"\n[plugins]\na = { id = "p.q", version.ref = "v" }\nb = "r.s:2.0"\n')[0]),
                         {"p.q:p.q.gradle.plugin": "1.0", "r.s:r.s.gradle.plugin": "2.0"})
        self.assertEqual(names(D.parse_podfile("", "target 'x' do pod 'E', '1.0' end\nif t; pod 'I',\n  '2.0'; end\n")[0]), {"E": "1.0", "I": "2.0"})
        self.assertEqual(names(D.parse_package_json("", json.dumps({"peerDependencies": {"p": "1.0"}, "overrides": {"a": {"b": "2.0", ".": "3.0"}},
                                                                    "resolutions": {"c@^1": "4.0", "@s/d": "5.0"}, "pnpm": {"overrides": {"x>e": "6.0"}}}))[0]),
                         {"p": "1.0", "b": "2.0", "a": "3.0", "c": "4.0", "@s/d": "5.0", "e": "6.0"})
        for rev in ('revision: "1234567abcdef0"', '.revision("99aa")', 'branch: "5.0-dev"'):
            self.assertEqual(D.parse_swift("", f'.package(url: "https://github.com/a/b", {rev})')[0][0][2], None, rev)

    def test_gradle_plugins(self):
        found, _ = D.parse_gradle("", 'plugins {\n kotlin("jvm") version "1.4.0"\n id("a.b").version("2.5.0")\n id("c.d") version springVersion\n id("e.f") version libs.versions.x.get()\n}')
        self.assertEqual({n.split(":")[0]: v for _, n, v, _ in found}, {"org.jetbrains.kotlin.jvm": "1.4.0", "a.b": "2.5.0", "c.d": "$springVersion", "e.f": "$libs.versions.x.get"})

    def test_gradle_declarations_sharing_a_line(self):
        for line, read, lost in (
                ('implementation("g:known:1.0"); implementation(deps.custom)', ["g:known"], ["implementation(deps.custom)"]),
                ('implementation(libs.okhttp); implementation(deps.custom)', [], ["implementation(deps.custom)"]),
                ('implementation project(":core"); api deps.custom', [], ["api deps.custom"]),
                ('if (a) { implementation("g:known:1.0") } else { implementation(deps.custom) }', ["g:known"], ["implementation(deps.custom)"]),
                ('implementation("g:known:1.0"); implementation("$grp:x:1.0")', ["g:known"], ['"$grp:x:1.0"']),
                ('implementation "g:known:1.0", deps.custom', ["g:known"], ['implementation "g:known:1.0", deps.custom']),
                ('implementation libs.a, deps.custom', [], ["implementation libs.a, deps.custom"]),
                ('implementation("g:a:1.0"); api("g:b:2.0") { exclude group: "z", module: "y" }', ["g:a", "g:b"], []),
                ('implementation files("a.jar", "b.jar"); implementation(platform(libs.bom))', [], [])):
            found, left = D.parse_gradle("", "dependencies {\n    " + line + "\n}\n")
            self.assertEqual(sorted(names(found)), read, line)
            self.assertEqual(left, [(2, x) for x in lost], line)

    def test_yarn_resolution_paths(self):
        doc = {"resolutions": {"**/lodash": "1.0", "webpack/minimist": "2.0", "@babel/core/semver": "3.0", "x/@s/y@^1": "4.0"}}
        self.assertEqual(names(D.parse_package_json("", json.dumps(doc))[0]), {"lodash": "1.0", "minimist": "2.0", "semver": "3.0", "@s/y": "4.0"})

    def test_pin_is_fast(self):
        self.assertIsNone(D.pin("1" + "a" * 5000 + "/b")[0])

    def test_pin(self):
        for v, want in (("^1.2", "1.2"), ("~> 2.0", "2.0"), ("=1.0", "1.0"), ("1.$minor", None), ("$(V)", None), ("[1.0,2.0)", None),
                        ("file:../c", None), ("", None), ("9.4.43.v20210629", "9.4.43.v20210629"), ("2.0.M1", "2.0.M1"),
                        ("1.0b3", "1.0b3"), ("1.2.3.4.5", "1.2.3.4.5"), ("1.+", None), ("1.2.x", None), ("1.2.*", None), (">=1.0 <2.0", "1.0"), ("1.2.3-rc.1+b", "1.2.3-rc.1+b")):
            self.assertEqual(D.pin(v)[0], want, v)


class CommandLine(unittest.TestCase):
    def scan(self, files):
        with tempfile.TemporaryDirectory() as d:
            for name, text in files.items():
                os.makedirs(os.path.dirname(os.path.join(d, name)) or d, exist_ok=True)
                with open(os.path.join(d, name), "w") as f:
                    f.write(text)
            r = run("deps_manifest.py", d, "--offline", "--out", os.path.join(d, "o.json"))
            self.assertEqual(r.returncode, 0, r.stderr)
            with open(os.path.join(d, "o.json")) as f:
                return json.load(f), r.stdout

    def test_broken_manifests_are_listed(self):
        bad = {"package.json": "{", "Cargo.toml": "[dependencies\n", "a.csproj": "<Project>", "b.csproj": '<!DOCTYPE x [<!ENTITY a "b">]><x/>'}
        doc, out = self.scan(bad)
        self.assertEqual({u["file"] for u in doc["unparsed"]}, set(bad))
        self.assertIn("NOT UNDERSTOOD", out)

    def test_odd_files_do_not_stop_the_scan(self):
        with tempfile.TemporaryDirectory() as d:
            os.symlink("nowhere", os.path.join(d, "go.mod"))
            for n, t in {"a/package.json": '{"dependencies":{"\\ud800":1,"\\ud801":"1.0"}}', "Cargo.toml": "a=" + "1" * 5000, "libs.versions.toml": '[libraries]\na={module="g:a",version={ref=["v"]}}',
                         "b/Package.swift": ".package(url:" * 50, "c/build.gradle": "dependencies {" * 50, "pyproject.toml": "", "e/package.json": '{"dependencies":{"node":"16.0.0"}}'}.items():
                os.makedirs(os.path.dirname(os.path.join(d, n)), exist_ok=True)
                with open(os.path.join(d, n), "w") as f:
                    f.write(t)
            with open(os.path.join(d, "Podfile"), "wb") as f:
                f.write("pod 'U', '1.0'\n".encode("utf-16"))
            r = run("deps_manifest.py", d, "--offline", "--out", os.path.join(d, "o.json"))
            self.assertEqual(r.returncode, 0, r.stderr)
            with open(os.path.join(d, "o.json")) as f:
                doc = json.load(f)
        self.assertIn("U", [x["name"] for x in doc["dependencies"]])
        self.assertEqual(doc["unsupported"], ["pyproject.toml"])
        self.assertEqual(doc["runtimes"], [])
        self.assertIn("go.mod", {u["file"] for u in doc["unparsed"]})

    def test_locks(self):
        doc, _ = self.scan({"gradle.lockfile": "", "app/build.gradle": 'dependencies { api "g:a:1.0" }',
                            "package-lock.json": "{}", "w/package.json": '{"dependencies":{"x":"1.0.0"}}'})
        self.assertEqual({d["name"]: d["lockfile"] for d in doc["dependencies"]}, {"g:a": False, "x": True})

    def test_credentials_in_sources_are_masked(self):
        doc, out = self.scan({"package.json": '{"dependencies":{"x":"git+https://bob:s3cr3tpw@h/r.git","y":"git+https://s3cr3tpw0123@h/r.git"}}',
                              "Podfile": "pod 'P', :git => x\npod name, 'https://s3cr3tpw9@h'\n"})
        self.assertNotIn("s3cr3tpw", json.dumps(doc) + out)


if __name__ == "__main__":
    unittest.main()
