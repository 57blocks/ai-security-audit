"""bench scan must not run scanners that execute target code without BENCH_SCAN_BUILD=1 (SEC-010 regression)."""
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from helpers import ROOT

sys.path.insert(0, os.path.join(ROOT, "bench"))
import measure  # noqa: E402

CODE_RUNNERS = {"slither", "cargo-scout-audit", "cargo-clippy", "sui-lint", "aptos-lint", "android-lint"}


class ScanGate(unittest.TestCase):
    def test_code_running_scanners_are_marked(self):
        marked = {t["name"] for tools in measure.SCANNERS.values() for t in tools if t.get("runs_code")}
        self.assertEqual(marked, CODE_RUNNERS)

    def scan(self, opt_in):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            root, out, bin_ = d / "target", d / "out", d / "bin"
            root.mkdir(); bin_.mkdir()
            (root / "Cargo.toml").write_text("[package]\nname = 'x'\n")
            marker = d / "ran"
            # a stand-in for cargo: running it at all means target code (build.rs) would have run
            cargo = bin_ / "cargo"
            cargo.write_text(f"#!/bin/sh\n[ \"$1\" = --version ] || [ \"$2\" = --version ] || touch '{marker}'\necho cargo 1\n")
            cargo.chmod(cargo.stat().st_mode | stat.S_IEXEC)
            env = dict(os.environ, PATH=f"{bin_}:/usr/bin:/bin")
            t = {"id": "t", "commit": "abc", "domain": "web3-solana", "build": "none"}
            clippy = [x for x in measure.SCANNERS["web3-solana"] if x["name"] == "cargo-clippy"]
            only = {"all": [], "web3-solana": clippy}  # no other scanner, so nothing real runs in the test
            with mock.patch.dict(measure.SCANNERS, only, clear=True), \
                    mock.patch.dict(os.environ, {"PATH": env["PATH"]}):
                os.environ.pop("BENCH_SCAN_BUILD", None)
                if opt_in:
                    os.environ["BENCH_SCAN_BUILD"] = "1"
                rec = measure.run_scanners(t, root, out, env, timeout=30)
            return marker.exists(), rec["skipped"]

    def test_target_code_not_run_without_opt_in(self):
        ran, skipped = self.scan(False)
        self.assertFalse(ran)
        self.assertIn("BENCH_SCAN_BUILD", str(skipped))

    def test_target_code_runs_with_opt_in(self):
        ran, _ = self.scan(True)
        self.assertTrue(ran)


if __name__ == "__main__":
    unittest.main()
