"""Scripts that read the audited project must not follow committed symlinks to devices or outside files (SEC-008)."""
import json
import os
import resource
import subprocess
import sys
import tempfile
import unittest

from helpers import SCRIPTS

LIMIT = 20


def limited():
    # 2 GB, so a read of /dev/zero fails instead of swapping; macOS refuses some limits, then the timeout still holds
    for name in ("RLIMIT_AS", "RLIMIT_DATA"):
        try:
            resource.setrlimit(getattr(resource, name), (1 << 31, 1 << 31))
        except (ValueError, OSError, AttributeError):
            pass


class ProjectReads(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.repo = os.path.join(t.name, "repo")
        os.makedirs(os.path.join(self.repo, "src"))
        with open(os.path.join(self.repo, "src", "ok.py"), "w") as f:
            f.write("x = 1  # nosec\n")
        self.outside = os.path.join(t.name, "host-secret.py")
        with open(self.outside, "w") as f:
            f.write("HOST_SECRET = 'outside-the-project'  # nosec\n")
        self.out = os.path.join(t.name, "out")

    def link(self, name, target):
        os.symlink(target, os.path.join(self.repo, name))

    def script(self, *args):
        return subprocess.run([sys.executable, *args], capture_output=True, text=True, timeout=LIMIT,
                              preexec_fn=limited if sys.platform != "win32" else None)

    def test_device_links_are_not_read(self):
        for name in ("zero.py", ".gitleaksignore", "package.json", "pom.xml"):
            self.link(name, "/dev/zero")
        for args in (["coverage.py", "inventory", self.repo, "--out", os.path.join(self.out, "a", "coverage")],
                     ["suppressions.py", self.repo, "--out", os.path.join(self.out, "b", "raw", "s.json")],
                     ["deps_manifest.py", self.repo, "--offline", "--out", os.path.join(self.out, "c", "raw", "d.json")]):
            with self.subTest(args[0]):
                r = self.script(os.path.join(SCRIPTS, args[0]), *args[1:])
                self.assertEqual(r.returncode, 0, r.stderr[-500:])

    def test_links_out_of_the_project_are_not_read(self):
        self.link("src/host.py", self.outside)
        self.link("package.json", self.outside)
        inv = os.path.join(self.out, "a", "coverage")
        r = self.script(os.path.join(SCRIPTS, "coverage.py"), "inventory", self.repo, "--out", inv)
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(os.path.join(inv, "inventory.json")) as f:
            paths = [x["path"] for x in json.load(f)["files"]]
        self.assertIn("src/ok.py", paths)
        self.assertNotIn("src/host.py", paths)
        out = os.path.join(self.out, "b", "raw", "s.json")
        self.script(os.path.join(SCRIPTS, "suppressions.py"), self.repo, "--out", out)
        with open(out) as f:
            self.assertNotIn("outside-the-project", f.read())
        out = os.path.join(self.out, "c", "raw", "d.json")
        self.script(os.path.join(SCRIPTS, "deps_manifest.py"), self.repo, "--offline", "--out", out)
        with open(out) as f:
            self.assertNotIn("outside-the-project", f.read())

    def test_links_inside_the_project_still_work(self):
        self.link("src/alias.py", os.path.join(self.repo, "src", "ok.py"))
        inv = os.path.join(self.out, "a", "coverage")
        r = self.script(os.path.join(SCRIPTS, "coverage.py"), "inventory", self.repo, "--out", inv)
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(os.path.join(inv, "inventory.json")) as f:
            self.assertIn("src/alias.py", [x["path"] for x in json.load(f)["files"]])


if __name__ == "__main__":
    unittest.main()
