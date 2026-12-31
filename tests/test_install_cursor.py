"""install-cursor.sh must not delete or write outside the project it installs into (SEC-003 regression)."""
import os
import subprocess
import tempfile
import unittest

from helpers import ROOT

SCRIPT = os.path.join(ROOT, "scripts", "install-cursor.sh")


class InstallCursor(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.base = t.name
        self.victim = os.path.join(self.base, "victim", "notes.md")
        os.makedirs(os.path.dirname(self.victim))
        with open(self.victim, "w") as f:
            f.write("ORIGINAL\n")
        self.project = os.path.join(self.base, "project")
        os.makedirs(os.path.join(self.project, ".cursor", "57blocks-security"))
        self.manifest = os.path.join(self.project, ".cursor", "57blocks-security", ".installed")

    def install(self):
        return subprocess.run(["sh", SCRIPT, self.project], capture_output=True, text=True)

    def test_traversal_lines_in_a_planted_manifest_delete_nothing_outside(self):
        os.makedirs(os.path.join(self.project, ".cursor", "commands", "sec-a"))
        os.makedirs(os.path.join(self.project, ".cursor", "rules", "sec-b"))
        rel = os.path.relpath(self.victim, os.path.join(self.project, ".cursor", "commands", "sec-a"))
        with open(self.manifest, "w") as f:
            f.write(f"commands/sec-a/{rel}\n")
            f.write("rules/sec-b/../../../victim/notes.mdc\n")
            f.write("commands/sec-../../../victim/notes.md\n")
        r = self.install()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(os.path.exists(self.victim))

    def test_symlinked_cursor_directories_are_refused(self):
        elsewhere = os.path.join(self.base, "elsewhere")
        os.makedirs(elsewhere)
        for sub in ("rules", "commands"):
            link = os.path.join(self.project, ".cursor", sub)
            os.symlink(elsewhere, link)
            r = self.install()
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("symlink", r.stdout)
            self.assertEqual(os.listdir(elsewhere), [])
            os.remove(link)

    def test_symlinked_install_file_is_refused(self):
        os.makedirs(os.path.join(self.project, ".cursor", "rules"))
        name = sorted(os.listdir(os.path.join(ROOT, "dist", "cursor", ".cursor", "rules")))[0]
        os.symlink(self.victim, os.path.join(self.project, ".cursor", "rules", name))
        with open(self.manifest, "w") as f:
            f.write(f"rules/{name}\n")  # recorded, so the collision check would let it through
        r = self.install()
        self.assertNotEqual(r.returncode, 0)
        with open(self.victim) as f:
            self.assertEqual(f.read(), "ORIGINAL\n")

    def test_reinstall_replaces_recorded_files(self):
        r = self.install()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(self.manifest) as f:
            recorded = f.read().split()
        self.assertTrue(recorded)
        r = self.install()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for rel in recorded:
            self.assertTrue(os.path.isfile(os.path.join(self.project, ".cursor", rel)), rel)


if __name__ == "__main__":
    unittest.main()
