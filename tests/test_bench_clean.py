"""bench/clean.py must not run git config a cloned target planted below its checkout (SEC-011 regression)."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from helpers import ROOT

sys.path.insert(0, os.path.join(ROOT, "bench"))
import clean  # noqa: E402


def git(*args, cwd):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True,
                   env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
                        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"})


class CleanGit(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        base = Path(t.name)
        self.marker = base / "fsmonitor-ran"
        origin = base / "origin"
        (origin / "evil" / "objects").mkdir(parents=True)
        (origin / "evil" / "refs").mkdir()
        (origin / "evil" / "objects" / ".keep").write_text("")
        (origin / "evil" / "refs" / ".keep").write_text("")
        (origin / "evil" / "HEAD").write_text("ref: refs/heads/main\n")
        (origin / "evil" / "config").write_text(
            "[core]\n\trepositoryformatversion = 0\n\tbare = false\n\tworktree = .\n"
            f"\tfsmonitor = \"touch '{self.marker}'; false\"\n")
        (origin / "evil" / "target").mkdir()
        (origin / "evil" / "target" / "x.txt").write_text("x")
        (origin / "src" / "target").mkdir(parents=True)
        (origin / "src" / "target" / "lib.rs").write_text("// tracked source in a build-named dir\n")
        git("init", "-q", "-b", "main", cwd=origin)
        git("add", "-A", cwd=origin)
        git("commit", "-q", "-m", "x", cwd=origin)
        self.clone = base / "clone"
        git("clone", "-q", str(origin), str(self.clone), cwd=base)
        (self.clone / "build" / "target").mkdir(parents=True)

    def test_planted_git_dir_is_not_used(self):
        clean.untracked(self.clone / "evil" / "target")
        self.assertFalse(self.marker.exists())

    def test_tracked_and_untracked_build_dirs(self):
        self.assertFalse(clean.untracked(self.clone / "src" / "target"))  # tracked sources are kept
        self.assertTrue(clean.untracked(self.clone / "build" / "target"))

    def test_outside_a_checkout_is_untracked(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "target").mkdir()
            self.assertTrue(clean.untracked(Path(d) / "target"))


if __name__ == "__main__":
    unittest.main()
