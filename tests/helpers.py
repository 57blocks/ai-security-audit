"""Shared by the script tests. Secrets are put together at run time, so no scanner or push protection sees one here."""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "src", "skills", "sec-core", "scripts")
sys.path.insert(0, SCRIPTS)

RAND = "aB3dE5gH7jK9" + "mN1pQ3sTuV5xY7zA"           # no known prefix: only its context says it is a secret
GITHUB = "gh" + "p_" + "aB3dE5gH7jK9mN1pQ3sT" + "uV5xY7zA9bC1dE3f"
HEX64 = "a1b2c3d4e5f60718" * 4
WORDS = "legal winner thank year wave sausage worth useful legal winner thank yellow"


def run(script, *args, stdin=None, cwd=None, env=None):
    return subprocess.run([sys.executable, os.path.join(SCRIPTS, script), *args], input=stdin, capture_output=True,
                          text=True, encoding="utf-8", cwd=cwd, env=env)
