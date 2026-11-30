#!/usr/bin/env python3
"""Check the Source lines of sec-harden items against public machine-readable datasets.

Dev tool; not part of the plugin. Usage:
  python3 -I scripts/verify_harden_sources.py <dataset dir> [--json out.json]

<dataset dir> holds shallow clones / downloads (see FETCH below). For every source reference that carries an
identifier, the script looks the identifier up and prints the dataset's title next to the item title, so a
person can confirm that the control is the one meant. Results:
  found          identifier exists; dataset title shown for review
  not-found      identifier does not exist in that version
  no-dataset     no machine-readable dataset for that standard/version
  name-only      reference has no identifier (document or incident name); checked only for chapters/files
FETCH (into <dataset dir>):
  prowler           git clone --depth 1 --filter=blob:none --sparse https://github.com/prowler-cloud/prowler; sparse-checkout set prowler/compliance
  kube-bench        git clone --depth 1 https://github.com/aquasecurity/kube-bench
  docker-bench      git clone --depth 1 https://github.com/docker/docker-bench-security   (CIS Docker v1.6.0)
  cheatsheets       git clone --depth 1 https://github.com/OWASP/CheatSheetSeries
  seal              git clone --depth 1 https://github.com/security-alliance/frameworks
  stellar-protocol  sparse clone of https://github.com/stellar/stellar-protocol (ecosystem/)
  scorecard         sparse clone of https://github.com/ossf/scorecard (docs/)
  wa-ids.json       IDs and titles from the security-pillar and reliability-pillar toc-contents.json at docs.aws.amazon.com/wellarchitected/latest/<pillar>/
  nist-800-53r5.json  https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REFS = ROOT / "src" / "skills" / "sec-harden" / "refs"

CICD = {1: "Insufficient Flow Control Mechanisms", 2: "Inadequate Identity and Access Management", 3: "Dependency Chain Abuse",
        4: "Poisoned Pipeline Execution (PPE)", 5: "Insufficient PBAC (Pipeline-Based Access Controls)", 6: "Insufficient Credential Hygiene",
        7: "Insecure System Configuration", 8: "Ungoverned Usage of 3rd Party Services", 9: "Improper Artifact Integrity Validation",
        10: "Insufficient Logging and Visibility"}


def load_items():
    items, cur = [], None
    for f in sorted(REFS.glob("items-*.md")):
        for line in f.read_text(encoding="utf-8").splitlines():
            m = re.match(r"### (H[A-Z0-9]+-\d+) (.*?) · default", line)
            if m:
                cur = {"id": m.group(1), "title": m.group(2), "file": f.name, "sources": []}
                items.append(cur)
            elif line.startswith("- **Source**:") and cur:
                cur["sources"] = [s.strip() for s in line.split(":", 1)[1].split(";") if s.strip()]
    return items


class Data:
    def __init__(self, d):
        self.d = Path(d)
        self.cache = {}

    def prowler(self, rel):
        if rel not in self.cache:
            p = self.d / "prowler" / "prowler" / "compliance" / rel
            self.cache[rel] = {r["Id"]: r.get("Description", "") for r in json.loads(p.read_text())["Requirements"]} if p.exists() else None
        return self.cache[rel]

    def kube(self, folder):
        key = "kb:" + folder
        if key not in self.cache:
            out = {}
            base = self.d / "kube-bench" / "cfg" / folder
            if base.exists():
                for y in base.glob("*.yaml"):
                    for m in re.finditer(r'-\s+id:\s*"?([\d.]+)"?\s*\n\s+text:\s*"?(.*?)"?\s*$', y.read_text(), re.M):
                        out[m.group(1)] = m.group(2)
            self.cache[key] = out or None
        return self.cache[key]

    def docker(self):
        if "docker" not in self.cache:
            out = {}
            if not (self.d / "docker-bench" / "tests").is_dir():
                self.cache["docker"] = None
                return None
            for f in (self.d / "docker-bench" / "tests").glob("*.sh"):
                for m in re.finditer(r'local id="([\d.]+)"\s*\n\s*local desc="(.*?)"', f.read_text()):
                    out[m.group(1)] = m.group(2)
            self.cache["docker"] = out
        return self.cache["docker"]

    def nist(self):
        if "nist" not in self.cache:
            out = {}
            def walk(ctrls):
                for c in ctrls:
                    out[c["id"]] = c.get("title", "")
                    walk(c.get("controls", []))
            p = self.d / "nist-800-53r5.json"
            if not p.exists():
                self.cache["nist"] = None
                return None
            cat = json.loads(p.read_text())["catalog"]
            for g in cat["groups"]:
                walk(g.get("controls", []))
            self.cache["nist"] = out
        return self.cache["nist"]

    def cheatsheet(self, name):
        if not (self.d / "cheatsheets" / "cheatsheets").is_dir():
            return "missing"
        files = {re.sub(r"\s+", " ", p.stem.lower().replace("_", " ")): p for p in (self.d / "cheatsheets" / "cheatsheets").glob("*.md")}
        key = re.sub(r"\s+", " ", name.lower().replace("/", " ").replace("cheat sheet", "").replace("owasp", "").strip())
        for stem, p in files.items():
            if stem.replace(" cheat sheet", "").strip() == key:
                return p
        return None

    def wa(self):
        """AWS Well-Architected IDs from the framework's official toc-contents.json (see build_wa_ids)."""
        if "wa" not in self.cache:
            p = self.d / "wa-ids.json"
            self.cache["wa"] = json.loads(p.read_text()) if p.exists() else {}
        return self.cache["wa"]

    def seal(self):
        if "seal" not in self.cache:
            base = self.d / "seal" / "docs" / "pages"
            names = {}
            if not base.is_dir():
                self.cache["seal"] = None
                return None
            for p in base.rglob("*.mdx"):
                names.setdefault(p.stem.replace("-", " ").lower(), str(p.relative_to(base)))
                text = p.read_text(errors="replace")
                m = re.search(r"^#\s+(.+)$", text, re.M) or re.search(r'^title:\s*"?(.+?)"?$', text, re.M)
                if m:
                    names[m.group(1).strip().lower()] = str(p.relative_to(base))
            for p in base.iterdir():
                if p.is_dir():
                    names.setdefault(p.name.replace("-", " ").lower(), p.name)
            self.cache["seal"] = names
        return self.cache["seal"]


def check(ref, data):
    """Return (kind, status, detail)."""
    s = ref
    m = re.search(r"CIS (?:Amazon Web Services|AWS) Foundations(?: Benchmark)? v(\d+\.\d+)(?:\.\d+)?\s+([\d.]+)$", s)
    if m:
        table = data.prowler(f"aws/cis_{m.group(1)}_aws.json")
        return ("cis-aws", "no-dataset", f"no prowler file for v{m.group(1)}") if table is None else \
               ("cis-aws", "found", table[m.group(2)]) if m.group(2) in table else ("cis-aws", "not-found", "")
    m = re.search(r"CIS (?:Google Cloud Platform|GCP) Foundations?(?: Benchmark)? v(\d+)\.\d+(?:\.\d+)?\s+([\d.]+)$", s)
    if m:
        table = data.prowler(f"gcp/cis_{m.group(1)}.0_gcp.json")
        return ("cis-gcp", "no-dataset", "") if table is None else \
               ("cis-gcp", "found", table[m.group(2)]) if m.group(2) in table else ("cis-gcp", "not-found", "")
    m = re.search(r"CIS Alibaba Cloud Foundations?(?: Benchmark)? v(\d+)\.\d+(?:\.\d+)?\s+([\d.]+)$", s)
    if m:
        table = data.prowler(f"alibabacloud/cis_{m.group(1)}.0_alibabacloud.json")
        return ("cis-ali", "no-dataset", "") if table is None else \
               ("cis-ali", "found", table[m.group(2)]) if m.group(2) in table else ("cis-ali", "not-found", "")
    m = re.search(r"CIS (Kubernetes|Amazon EKS|EKS|Google Kubernetes Engine \(GKE\)|GKE)(?: Benchmark)? v([\d.]+?)(?:\.0)?\s+([\d.]+)$", s)
    if m:
        kind = m.group(1)
        ver = m.group(2)
        folder = {"Kubernetes": f"cis-{ver}"}.get(kind) or (f"eks-{m.group(2)}.0" if "EKS" in kind else f"gke-{m.group(2)}.0")
        table = data.kube(folder) or data.kube(folder.replace(".0.0", ".0"))
        return ("cis-k8s", "no-dataset", f"kube-bench has no {folder}") if not table else \
               ("cis-k8s", "found", table[m.group(3)]) if m.group(3) in table else ("cis-k8s", "not-found", folder)
    m = re.search(r"CIS Docker(?: Benchmark)? v([\d.]+)\s+([\d.]+)$", s)
    if m:
        table = data.docker()
        if table is None:
            return ("cis-docker", "no-dataset", "docker-bench not fetched")
        note = "" if m.group(1).startswith("1.6") else f" (title from CIS Docker v1.6.0; cited v{m.group(1)})"
        return ("cis-docker", "found", table[m.group(2)] + note) if m.group(2) in table else ("cis-docker", "not-found", "v1.6.0 dataset" + note)
    m = re.search(r"800-53(?: Rev\.? ?5)?\s+([A-Z]{2})-(\d+)(?:\((\d+)\))?", s)
    if m:
        cid = f"{m.group(1).lower()}-{int(m.group(2))}" + (f".{int(m.group(3))}" if m.group(3) else "")
        table = data.nist()
        if table is None:
            return ("nist-53", "no-dataset", "OSCAL catalog not fetched")
        return ("nist-53", "found", table[cid]) if cid in table else ("nist-53", "not-found", cid)
    m = re.search(r"CICD-SEC-(\d+)", s)
    if m:
        n = int(m.group(1))
        return ("owasp-cicd", "found", CICD[n]) if n in CICD else ("owasp-cicd", "not-found", "")
    m = re.search(r"\b((?:SEC|REL|OPS)\d{2}(?:-BP\d{2})?)\b", s)
    if m and ("Well-Architected" in s or "-BP" in m.group(1)):
        table = data.wa()
        if not table:
            return ("aws-wa", "no-dataset", "wa-ids.json not built")
        return ("aws-wa", "found", table[m.group(1)]) if m.group(1) in table else ("aws-wa", "not-found", "")
    m = re.search(r"OWASP (.+? Cheat ?Sheet)(?:[:,]?\s*(?:Rule\s*#?(\d+)|(.+)))?$", s)
    if m:
        p = data.cheatsheet(m.group(1).replace("Cheatsheet", "Cheat Sheet"))
        if p == "missing":
            return ("owasp-cs", "no-dataset", "CheatSheetSeries not fetched")
        if not p:
            return ("owasp-cs", "not-found", "no such cheat sheet file")
        if m.group(2):
            ok = re.search(rf"^#+\s*RULE\s*\\?#?{m.group(2)}\b.*$", p.read_text(), re.M | re.I)
            return ("owasp-cs", "found" if ok else "not-found", ok.group(0).strip("# ") if ok else f"no RULE #{m.group(2)} in {p.name}")
        return ("owasp-cs", "found", p.name)
    m = re.search(r"SEAL Frameworks[:,]?\s*(.+)$", s)  # "SEAL 911" etc. are services, not chapters
    if m:
        names = data.seal()
        if names is None:
            return ("seal", "no-dataset", "frameworks repo not fetched")
        key = m.group(1).strip().lower().rstrip(".")
        key = re.split(r"\s+[(–-]\s*", key)[0]
        slug = re.sub(r"[^a-z0-9]+", "-", key).strip("-")
        hit = names.get(key) or names.get(slug.replace("-", " "))  # exact page heading or chapter directory only
        return ("seal", "found" if hit else "not-found", hit or "")
    m = re.search(r"\bSEP-?0*(\d+)\b", s)
    if m:
        p = data.d / "stellar-protocol" / "ecosystem" / f"sep-{int(m.group(1)):04d}.md"
        if not p.parent.is_dir():
            return ("sep", "no-dataset", "stellar-protocol not fetched")
        if p.exists():
            t = re.search(r"^Title:\s*(.+)$", p.read_text(), re.M)
            return ("sep", "found", t.group(1) if t else p.name)
        return ("sep", "not-found", p.name)
    m = re.search(r"Scorecard[:,]?\s*(?:check\s*)?([A-Z][A-Za-z-]+)", s)
    if m and "Scorecard" in s:
        doc = (data.d / "scorecard" / "docs" / "checks.md")
        if not doc.exists():
            return ("scorecard", "no-dataset", "scorecard docs not fetched")
        ok = re.search(rf"^##\s+{re.escape(m.group(1))}\s*$", doc.read_text(), re.M)
        return ("scorecard", "found" if ok else "not-found", m.group(1))
    if re.search(r"^CIS ", s):
        return ("cis-other", "no-dataset" if re.search(r"\d+\.\d+(\.\d+)?$", s) else "name-only", "")
    return ("other", "name-only", "")


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    data = Data(argv[0])
    rows = []
    for it in load_items():
        for ref in it["sources"]:
            kind, status, detail = check(ref, data)
            rows.append({"item": it["id"], "itemTitle": it["title"], "file": it["file"], "ref": ref, "kind": kind, "status": status, "detail": detail})
    from collections import Counter
    c = Counter((r["kind"], r["status"]) for r in rows)
    for (k, st), n in sorted(c.items()):
        print(f"{k:12} {st:11} {n}")
    if "--json" in argv:
        Path(argv[argv.index("--json") + 1]).write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
