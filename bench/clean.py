#!/usr/bin/env python3
"""Free disk space taken by benchmark runs.

Usage (from the skills repo root):
  python3 bench/clean.py                 # show what would be removed (nothing is deleted)
  python3 bench/clean.py --yes           # remove build output only (keeps reports and findings)
  python3 bench/clean.py --runs --yes    # also remove raw run outputs (results/runs*)
  python3 bench/clean.py --work --yes    # also remove the target checkouts in BENCH_WORK
  python3 bench/clean.py --all --yes     # all of the above

What each level removes:
  default  Build directories inside run outputs and checkouts (target/, node_modules/, .anchor/,
           test-ledger/, .venv/). Reports, findings.json, finding files and PoC sources stay, so
           runs can still be graded. PoCs are rebuilt on demand.
  --runs   results/runs/ and results/runs-*/ (gitignored raw outputs). Grade first: the committed
           grades in results/compare-*/ and results/README.md are never touched.
  --work   Every target checkout under BENCH_WORK (default ~/57blocks-bench). run.py re-clones a
           target on every run, but graders read these checkouts to verify findings in code.

Refuses to delete while a benchmark run is in progress.
"""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

BENCH = Path(__file__).resolve().parent
RESULTS_ROOT = BENCH / "results"
WORK = Path(os.path.expanduser(os.environ.get("BENCH_WORK", Path.home() / "57blocks-bench"))).resolve()
BUILD_DIRS = {"target", "node_modules", ".anchor", "test-ledger", ".venv"}


def size(path):
    total = 0
    for root, _, files in os.walk(path, onerror=lambda e: None):
        for f in files:
            try:
                total += os.lstat(os.path.join(root, f)).st_size
            except OSError:
                pass
    return total


def human(n):
    for unit in ("B", "K", "M", "G", "T"):
        if n < 1024 or unit == "T":
            return f"{n:.1f}{unit}" if unit != "B" else f"{n}B"
        n /= 1024


def build_dirs(root):
    """Top-level build directories under root (does not descend into them)."""
    found = []
    if not root.exists():
        return found
    for dirpath, dirnames, _ in os.walk(root):
        keep = []
        for d in dirnames:
            p = Path(dirpath) / d
            if d in BUILD_DIRS and not p.is_symlink():
                found.append(p)
            elif not p.is_symlink():
                keep.append(d)
        dirnames[:] = keep
    return found


def checkout_root(p):
    """The nearest ancestor holding .git. A repository cannot commit a path named .git, so this is the checkout git
    made (or a submodule it made), never a directory laid out as a git dir by the target's own files."""
    for d in [p.parent, *p.parent.parents]:
        if (d / ".git").exists():
            return d
    return None


def untracked(p):
    """In a git checkout, a directory named like a build directory can hold tracked sources: keep those.

    git runs against the checkout's own .git, named explicitly, so it never discovers a git directory the target
    committed below it, and with fsmonitor and hooks off: a discovered config could run commands (SEC-011)."""
    root = checkout_root(p)
    if root is None:
        return True
    try:
        out = subprocess.run(["git", f"--git-dir={root / '.git'}", f"--work-tree={root}", "-c", "core.fsmonitor=false",
                              "-c", "core.hooksPath=/dev/null", "ls-files", "--", str(p.relative_to(root))],
                             capture_output=True, text=True, timeout=60, cwd=root,
                             env={**os.environ, "GIT_CEILING_DIRECTORIES": str(root.parent)})
    except (OSError, subprocess.TimeoutExpired):
        return False
    return out.returncode == 0 and not out.stdout.strip()


def run_dirs():
    return sorted(p for p in RESULTS_ROOT.glob("runs*") if p.is_dir() and (p.name == "runs" or p.name.startswith("runs-")))


def bench_running():
    try:
        out = subprocess.run(["pgrep", "-fl", "bench/run.py (run|prepare)"], capture_output=True, text=True).stdout
    except FileNotFoundError:
        return False
    return any("pgrep" not in line for line in out.splitlines() if line.strip())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs", action="store_true", help="also remove raw run outputs (results/runs*)")
    ap.add_argument("--work", action="store_true", help="also remove target checkouts in BENCH_WORK")
    ap.add_argument("--all", action="store_true", help="--runs and --work")
    ap.add_argument("--yes", action="store_true", help="actually delete (default is a dry run)")
    a = ap.parse_args()
    if a.all:
        a.runs = a.work = True

    targets = []  # (path, reason)
    if a.runs:
        targets += [(p, "raw run outputs") for p in run_dirs()]
    else:
        for r in run_dirs():
            targets += [(p, "build output") for p in build_dirs(r)]
    if a.work:
        if WORK.exists():
            targets += [(p, "target checkout") for p in sorted(WORK.iterdir()) if p.is_dir()]
    else:
        targets += [(p, "build output") for p in build_dirs(WORK) if untracked(p)]

    # never touch committed grades
    targets = [(p, why) for p, why in targets if not str(p).startswith(str(RESULTS_ROOT / "compare-"))]
    if not targets:
        print("Nothing to clean.")
        return 0

    total = small = 0
    for p, why in targets:
        n = size(p)
        total += n
        if n >= 1024 * 1024:
            print(f"{human(n):>8}  {why:<16} {p}")
        else:
            small += 1
    if small:
        print(f"{'':>8}  ({small} smaller directories not listed)")
    print(f"{human(total):>8}  total")

    if not a.yes:
        print("\nDry run: nothing deleted. Add --yes to delete.")
        return 0
    if bench_running():
        print("\nA benchmark run is in progress (bench/run.py); not deleting anything.", file=sys.stderr)
        return 1
    for p, _ in targets:
        shutil.rmtree(p, ignore_errors=True)
    print(f"\nDeleted {len(targets)} directories, freed about {human(total)}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
