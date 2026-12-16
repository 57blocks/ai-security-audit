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


if __name__ == "__main__":
    unittest.main()
