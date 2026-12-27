import fnmatch
import unittest

import helpers  # noqa: F401  (puts the scripts on the path)

import coverage as C


class ConfigKinds(unittest.TestCase):
    def test_both_yaml_extensions(self):
        for p in (".azuredevops/release", ".circleci/config", ".buildkite/pipeline", ".gitlab-ci", ".travis", "appveyor", ".drone", "bitbucket-pipelines", "x/bitrise",
                  "aws/buildspec-prod", ".github/workflows/a", "helm/values", "charts/x/values", "render", "app", "deploy/a"):
            kinds = {C.config_kind(p + e, (p + e).split("/")[-1]) for e in (".yml", ".yaml")}
            self.assertEqual(len(kinds), 1, p)
            self.assertNotIn(None, kinds, p)
        self.assertIsNone(C.config_kind("src/messages.yaml", "messages.yaml"))

    def test_every_listed_pattern_matches_itself(self):
        for p in (*C.PIPELINE_FILES, *C.DEPLOY_FILES, *C.BUILD_FILES):
            name = p.replace("*", "x")
            self.assertTrue(fnmatch.fnmatch(name, p))
            self.assertIsNotNone(C.config_kind(name, name.split("/")[-1]), p)


class SecondReading(unittest.TestCase):
    """A perspective that reads a high-risk group in full on purpose names it in secondRead: it is recorded as
    the group's second reader, not counted as an owner re-reading outside its own group."""

    def test_second_reader_is_not_outside_reading(self):
        import json, os, tempfile
        from helpers import run
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "src"))
            for i in (1, 2, 3):
                with open(os.path.join(d, "src", f"m{i}.rs"), "w") as f:
                    f.write("\n".join(f"fn f{n}() {{ let x = {n}; }}" for n in range(400)) + "\n")
            cov = os.path.join(d, "security-audit", "coverage")
            r = run("coverage.py", "inventory", d, "--out", cov, "--read-max", "500", "--level", "full")
            self.assertEqual(r.returncode, 0, r.stderr)
            os.makedirs(os.path.join(cov, "returns"))
            rets = {
                "S1-funds": {"owns": ["S1-R1"], "files": {"src/m1.rs": "read"}},
                "S1-state": {"owns": ["S1-R2"], "secondRead": ["S1-R1"], "files": {"src/m2.rs": "read", "src/m1.rs": "read"}},
                "S1-access": {"owns": ["S1-R3"], "files": {"src/m3.rs": "read", "src/m2.rs": "read"}},
            }
            for name, body in rets.items():
                with open(os.path.join(cov, "returns", f"{name}.json"), "w") as f:
                    json.dump({"agent": name, "shard": "S1", "entryPoints": {}, "items": {}, "candidates": {}, **body}, f)
            r = run("coverage.py", "report", os.path.join(d, "security-audit"), "--round", "0")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            with open(os.path.join(cov, "summary.json")) as f:
                own = json.load(f)["ownership"]
        self.assertEqual(own["secondRead"], {"S1-R1": ["S1-state"]})
        self.assertEqual(own["outsideOwnedLines"], {"S1-access": 400})
        self.assertIn("second reading: S1-R1 (S1-state)", r.stdout)


if __name__ == "__main__":
    unittest.main()
