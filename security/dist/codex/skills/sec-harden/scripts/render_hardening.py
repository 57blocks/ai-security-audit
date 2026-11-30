#!/usr/bin/env python3
"""Render sec-harden reports from hardening.json.

Usage: python3 -I render_hardening.py <dir containing hardening.json> [--lang en|zh] [--check-only]

Validates hardening.json first and exits 1 without writing anything when it is invalid.
Writes report-internal.md and report-client.md next to it. Standard library only.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

PRIORITIES = ["Must", "Should", "Nice"]
STATUSES = ["not-met", "needs-confirmation", "met", "not-applicable"]
TRIGGERS = {"untrusted-code", "build-service", "custody", "signer", "onchain-admin", "bridge", "external-audit"}
LEVEL_MIN = {"must": 0, "should": 1, "all": 2}

TEXT = {
    "en": {
        "internal": "Hardening checklist — internal report",
        "client": "Security hardening recommendations",
        "project": "Project", "date": "Date", "scope": "Scope", "commit": "Commit",
        "summary": "Summary", "profile": "Project profile", "triggers": "Risk triggers",
        "clouds": "Clouds", "tags": "Detected tags", "answers": "Answers",
        "chain_open": "Open chain-breakers",
        "chain_open_note": "Each of these alone stops an attacker who already has a foothold from reaching keys, funds, cloud credentials or other tenants.",
        "chains": "Audit findings and the layers that would have contained them",
        "must_open": "Must — not met", "must_confirm": "Must — needs confirmation",
        "should_open": "Should", "nice_open": "Nice", "met": "Met", "na": "Not applicable",
        "excluded": "Domains not applicable", "limitations": "Limitations",
        "confirm_client": "What we need you to confirm",
        "first": "Do first", "next": "Next",
        "col_id": "ID", "col_item": "Item", "col_prio": "Priority", "col_status": "Status",
        "gap": "Gap", "action": "Action", "verify": "Verify", "evidence": "Evidence",
        "why": "Priority reason", "blocks": "Contains findings", "reason": "Reason", "sources": "Sources",
        "status": {"met": "met", "not-met": "not met", "needs-confirmation": "needs confirmation", "not-applicable": "not applicable"},
        "none": "None.",
        "client_intro": "These recommendations cover the infrastructure and operations around the code: how far an attacker gets once any single bug is found. Items marked Must should be completed before go-live.",
        "total": "Total",
    },
    "zh": {
        "internal": "安全加固清单 — 内部报告",
        "client": "安全加固建议",
        "project": "项目", "date": "日期", "scope": "范围", "commit": "提交",
        "summary": "概览", "profile": "项目画像", "triggers": "风险触发项",
        "clouds": "云平台", "tags": "识别到的标签", "answers": "问答记录",
        "chain_open": "尚未落实的断链项",
        "chain_open_note": "这些条目中任意一条落实，就能阻止已经拿到立足点的攻击者继续拿到密钥、资金、云凭证或其他租户的数据。",
        "chains": "审计发现与本可拦住它的防线",
        "must_open": "Must — 未满足", "must_confirm": "Must — 待确认",
        "should_open": "Should", "nice_open": "Nice", "met": "已满足", "na": "不适用",
        "excluded": "不适用的领域", "limitations": "局限",
        "confirm_client": "需要贵方确认的事项",
        "first": "优先完成", "next": "随后完成",
        "col_id": "编号", "col_item": "条目", "col_prio": "优先级", "col_status": "状态",
        "gap": "差距", "action": "做法", "verify": "验证", "evidence": "证据",
        "why": "优先级理由", "blocks": "可拦截的发现", "reason": "理由", "sources": "来源",
        "status": {"met": "已满足", "not-met": "未满足", "needs-confirmation": "待确认", "not-applicable": "不适用"},
        "none": "无。",
        "client_intro": "本建议覆盖代码之外的基础设施与运维：一旦某个漏洞被利用，攻击者还能走多远。标记为 Must 的条目建议在上线前完成。",
        "total": "合计",
    },
}


def validate(doc):
    errors = []
    for key in ("project", "generatedAt", "language", "scope", "profile", "items"):
        if key not in doc:
            errors.append(f"missing top-level field: {key}")
    if errors:
        return errors
    prof = doc["profile"]
    for t in prof.get("riskTriggers", []):
        if t not in TRIGGERS:
            errors.append(f"profile.riskTriggers: unknown trigger {t}")
    seen = set()
    for i, it in enumerate(doc["items"]):
        where = it.get("id", f"items[{i}]")
        for key in ("id", "domain", "title", "defaultPriority", "priority", "status", "gap", "action", "verify"):
            if key not in it:
                errors.append(f"{where}: missing {key}")
        if not re.fullmatch(r"H[A-Z0-9]+-\d{2,}", it.get("id", "")):
            errors.append(f"{where}: id must look like HIAM-04")
        if it.get("id") in seen:
            errors.append(f"{where}: duplicate id")
        seen.add(it.get("id"))
        for key in ("defaultPriority", "priority"):
            if it.get(key) not in PRIORITIES:
                errors.append(f"{where}: {key} must be one of {PRIORITIES}")
        if it.get("priority") in PRIORITIES and it.get("defaultPriority") in PRIORITIES:
            raised = PRIORITIES.index(it["defaultPriority"]) - PRIORITIES.index(it["priority"])
            if raised < 0:
                errors.append(f"{where}: priority is lower than the default; levels are only raised")
            if raised > 1:
                errors.append(f"{where}: priority raised more than one level")
            if raised and not it.get("priorityReason"):
                errors.append(f"{where}: priority changed without priorityReason")
        st = it.get("status")
        if st not in STATUSES:
            errors.append(f"{where}: status must be one of {STATUSES}")
        if st == "met" and not it.get("evidence"):
            errors.append(f"{where}: met without evidence")
        if st == "not-met" and not (it.get("gap") or "").strip():
            errors.append(f"{where}: not-met without a gap")
        if st == "not-applicable" and not (it.get("reason") or "").strip():
            errors.append(f"{where}: not-applicable without a reason")
        if st in ("not-met", "needs-confirmation") and not (it.get("verify") or "").strip():
            errors.append(f"{where}: {st} without a verify step")
        if st in ("not-met", "needs-confirmation") and not (it.get("action") or "").strip():
            errors.append(f"{where}: {st} without an action")
        for b in it.get("blocks", []) or []:
            if not re.fullmatch(r"SEC-\d{3,}", b):
                errors.append(f"{where}: blocks entry {b} is not a finding id")
    for c in doc.get("chains", []) or []:
        for s in c.get("stages", []):
            for ref in s.get("items", []):
                if ref not in seen:
                    errors.append(f"chains {c.get('finding')}: stage cites {ref}, which is not in items")
    return errors


def esc(s):
    return str(s or "").replace("|", "\\|").replace("\n", " ")


def order_key(it):
    return (PRIORITIES.index(it["priority"]), STATUSES.index(it["status"]), it["domain"], it["id"])


def header(doc, t, title):
    scope = doc["scope"]
    out = [f"# {title}", "", f"- **{t['project']}**: {doc['project']}", f"- **{t['date']}**: {doc['generatedAt']}",
           f"- **{t['scope']}**: {', '.join(scope.get('paths', [])) or '.'}"]
    if scope.get("commit"):
        out.append(f"- **{t['commit']}**: `{scope['commit']}`")
    return out + [""]


def summary(items, t):
    c = Counter((it["priority"], it["status"]) for it in items)
    out = [f"## {t['summary']}", "", f"| | " + " | ".join(t["status"][s] for s in STATUSES) + f" | {t['total']} |",
           "|---|" + "---:|" * (len(STATUSES) + 1)]
    for p in PRIORITIES:
        row = [c[(p, s)] for s in STATUSES]
        out.append(f"| {p} | " + " | ".join(str(n) for n in row) + f" | {sum(row)} |")
    return out + [""]


def item_block(it, t, internal):
    flag = " ⛓" if it.get("chainBreaker") else ""
    out = [f"### {it['id']} {it['title']}{flag}", "",
           f"- **{t['col_prio']}**: {it['priority']}" + (f" ({t['why']}: {it['priorityReason']})" if it.get("priorityReason") and internal else ""),
           f"- **{t['col_status']}**: {t['status'][it['status']]}"]
    if it.get("gap"):
        out.append(f"- **{t['gap']}**: {it['gap']}")
    if it.get("action") and it["status"] != "met":
        out.append(f"- **{t['action']}**: {it['action']}")
    if internal:
        if it.get("evidence"):
            out.append(f"- **{t['evidence']}**: " + "; ".join(f"`{e['ref']}`" + (f" {e['note']}" if e.get("note") else "") for e in it["evidence"]))
        if it.get("verify"):
            out.append(f"- **{t['verify']}**: `{esc(it['verify'])}`")
        if it.get("blocks"):
            out.append(f"- **{t['blocks']}**: {', '.join(it['blocks'])}")
        if it.get("sources"):
            out.append(f"- **{t['sources']}**: {'; '.join(it['sources'])}")
    return out + [""]


def table(items, t):
    out = [f"| {t['col_id']} | {t['col_item']} | {t['col_prio']} | {t['col_status']} |", "|---|---|---|---|"]
    out += [f"| {it['id']} | {esc(it['title'])} | {it['priority']} | {t['status'][it['status']]} |" for it in items]
    return out + [""]


def render_internal(doc, t, items):
    out = header(doc, t, t["internal"]) + summary(items, t)
    prof = doc["profile"]
    out += [f"## {t['profile']}", "", f"- **{t['clouds']}**: {', '.join(prof.get('clouds', [])) or '-'}",
            f"- **{t['triggers']}**: {', '.join(prof.get('riskTriggers', [])) or '-'}",
            f"- **{t['tags']}**: " + ", ".join(f"`{x['tag']}` ({x['evidence']})" for x in prof.get("tags", []))]
    if prof.get("answers"):
        out += ["", f"**{t['answers']}**", ""] + [f"- {a['question']}: {a['answer']} ({a['source']})" for a in prof["answers"]]
    out.append("")
    open_cb = [it for it in items if it.get("chainBreaker") and it["status"] in ("not-met", "needs-confirmation")]
    out += [f"## {t['chain_open']}", "", t["chain_open_note"], ""] + (table(open_cb, t) if open_cb else [t["none"], ""])
    if doc.get("chains"):
        out += [f"## {t['chains']}", ""]
        by_id = {it["id"]: it for it in doc["items"]}
        for c in doc["chains"]:
            out += [f"### {c['finding']} {c['title']}", ""]
            for s in c["stages"]:
                refs = ", ".join(f"{r} ({t['status'][by_id[r]['status']]})" for r in s["items"])
                out.append(f"1. {s['stage']} — {refs}")
            out.append("")
    for p in PRIORITIES:
        group = sorted([it for it in items if it["priority"] == p and it["status"] in ("not-met", "needs-confirmation")], key=order_key)
        if group:
            out += [f"## {p}", ""]
            for it in group:
                out += item_block(it, t, True)
    met = sorted([it for it in items if it["status"] == "met"], key=lambda x: (x["domain"], x["id"]))
    if met:
        out += [f"## {t['met']}", ""]
        for it in met:
            out += item_block(it, t, True)
    na = [it for it in doc["items"] if it["status"] == "not-applicable"]
    if na:
        out += [f"## {t['na']}", ""] + [f"- {it['id']} {it['title']}: {it.get('reason', '')}" for it in na] + [""]
    if doc.get("excludedDomains"):
        out += [f"## {t['excluded']}", ""] + [f"- {d['domain']}: {d['reason']}" for d in doc["excludedDomains"]] + [""]
    if doc.get("limitations"):
        out += [f"## {t['limitations']}", ""] + [f"- {x}" for x in doc["limitations"]] + [""]
    return "\n".join(out)


def render_client(doc, t, items):
    out = header(doc, t, t["client"]) + [t["client_intro"], ""] + summary(items, t)
    first = sorted([it for it in items if it["status"] == "not-met" and (it["priority"] == "Must" or it.get("chainBreaker"))], key=order_key)
    out += [f"## {t['first']}", ""]
    if first:
        for it in first:
            out += item_block(it, t, False)
    else:
        out += [t["none"], ""]
    confirm = sorted([it for it in items if it["status"] == "needs-confirmation"], key=order_key)
    out += [f"## {t['confirm_client']}", ""]
    out += ([f"- **{it['id']}** {it['title']} ({it['priority']}): {it.get('gap') or it.get('action')}" for it in confirm] or [t["none"]]) + [""]
    nxt = sorted([it for it in items if it["status"] == "not-met" and it not in first], key=order_key)
    if nxt:
        out += [f"## {t['next']}", ""] + table(nxt, t)
    if doc.get("limitations"):
        out += [f"## {t['limitations']}", ""] + [f"- {x}" for x in doc["limitations"]] + [""]
    return "\n".join(out)


def main(argv):
    if not argv or argv[0].startswith("-"):
        print(__doc__)
        return 2
    folder = Path(argv[0])
    lang = "en"
    if "--lang" in argv:
        lang = argv[argv.index("--lang") + 1]
    if lang not in TEXT:
        print("--lang must be en or zh")
        return 2
    doc = json.loads((folder / "hardening.json").read_text(encoding="utf-8"))
    errors = validate(doc)
    if errors:
        print("hardening.json is invalid:\n  " + "\n  ".join(errors))
        return 1
    if "--check-only" in argv:
        print(f"hardening.json is valid: {len(doc['items'])} items")
        return 0
    t = TEXT[lang]
    level = LEVEL_MIN.get(doc["scope"].get("level", "all"), 2)
    items = [it for it in doc["items"] if it["status"] != "not-applicable"
             and (PRIORITIES.index(it["priority"]) <= level or it.get("chainBreaker"))]
    (folder / "report-internal.md").write_text(render_internal(doc, t, items), encoding="utf-8")
    (folder / "report-client.md").write_text(render_client(doc, t, items), encoding="utf-8")
    c = Counter(it["status"] for it in items)
    print(f"rendered {len(items)} items ({', '.join(f'{k} {v}' for k, v in sorted(c.items()))}) → {folder}/report-internal.md, report-client.md")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
