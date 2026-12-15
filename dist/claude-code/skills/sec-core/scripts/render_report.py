#!/usr/bin/env python3
"""Render the client and internal audit reports, as Markdown and HTML, from data.

Usage: python3 render_report.py [security-audit-dir]

Inputs:
  <dir>/findings.json     findings, scope, tools, dismissed, threatModel, coverage
  <dir>/report-text.json  the prose the auditor writes (templates/report-text.md):
                          summaries, client wording of each finding, limitations and
                          the internal appendices as text, bullet, table and code blocks
Writes report-client.md, report-client.html, report-internal.md and
report-internal.html in <dir>. Everything countable (severity counts, coverage, scope,
the hardening table, scanner triage, dismissed items, out-of-scope findings, knowledge
pack gaps) comes from findings.json; the prose fields only add words. Text is escaped
for each format, so "<id>", "|" and "*" in prose survive; inline `code` and **bold**
are kept. Exits 1, writing nothing, when a client-facing finding has no category in
words or report-text.json names an unknown finding id.
"""

import html
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from report_common import outside_scope  # noqa: E402

ORDER = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
SEC_NUM = re.compile(r"SEC-(\d+)")
L10N = {
    "en": {
        "sev": {"P0": "Critical", "P1": "High", "P2": "Medium", "P3": "Low"},
        "status": {"open": "Open", "fixed": "Fixed", "accepted-risk": "Acknowledged", "false-positive": "False positive"},
        "client_title": "Security Assessment Report — {name}",
        "internal_title": "Security Audit Report (internal) · {name}",
        "meta": "**Prepared by** 57Blocks · **For** {client} · **Date** {date} · **Commit** `{commit}`",
        "internal_note": "For internal use by the 57blocks project team only. Contains fix code and raw scanner triage; do not send to the client.",
        "h_summary": "1. Executive Summary", "h_scope": "2. Scope", "h_limits": "Limitations",
        "h_overview": "3. System Overview & Trust Model", "h_findings": "4. Findings",
        "h_hardening": "Hardening Recommendations (Low)", "h_central": "Centralization Risks",
        "h_invariants": "Invariant Tests", "h_levels": "5. Severity Classification", "h_disclaimer": "6. Disclaimer",
        "count_cols": ["Severity", "Found", "Fixed", "Acknowledged", "Open", "Of which unverified"],
        "proof": {"test": "Verified by test", "live": "Verified on a running instance", "trace": "Traced in code",
                  "unverified": "Needs verification"},
        "priority": "Highest-priority findings:",
        "priority_count": "{n} Critical/High findings are open; they are listed in the detailed findings report.",
        "summary_note": "This report gives the overall result only. The detailed findings (locations, descriptions and fixes) are provided separately to the people responsible for fixing them, at the client's request.",
        "summary_shared": "Findings described in this report: {ids}. The remaining findings are counted above and provided separately.",
        "h_bycat": "Findings by category",
        "cat_cols": ["Category", "Critical", "High", "Medium", "Low"],
        "cat_hardening": "Hardening",
        "scope_repo": "Paths in scope", "scope_commit": "Commit", "scope_out": "Out of scope",
        "scope_method": "Methodology: automated analysis ({tools}) + AI-assisted multi-perspective manual review + adversarial verification of every Critical/High finding.",
        "coverage": "Coverage: {read} of {total} files read in full ({pct}% of in-scope lines); {ep} entry points reviewed; {shards}; {left} files not read in full.",
        "coverage_ep": "{r} of {t}", "coverage_shards": "{n} review shards", "coverage_single": "one review shard",
        "lim_uncovered": "{n} files ({lines} lines) were read only along traced call paths, not line by line: {files}.",
        "lim_backfill": "{pct}% of in-scope lines were read in full only in the coverage backfill rounds, after the main review.",
        "lim_shards": "Shards not audited (not chosen at this scan level, or over the shard cap): {ids}. No conclusion is drawn about them.",
        "lim_traced": "Focused scan: {lines} lines ({pct}% of the audited code) were reviewed only along the call paths from their entry points, not line by line.",
        "level": {"focused": "Scan level: focused. Every entry point was reviewed; the highest-risk parts of the code ({shards} of {total} review shards, {pct}% of the lines) were read line by line, the rest only along call paths from its entry points.",
                  "full": "Scan level: full. The whole scope was read line by line."},
        "i_level": "Scan level",
        "lim_tools": "Tools that did not run successfully: {tools}.",
        "lim_outside": "Found outside the stated scope (reported because they affect the system): {items}.",
        "lim_verify": "{n} findings are traced in code but depend on facts outside the repository and are marked as needing verification: {ids}.",
        "lim_none": "None.",
        "f_cols": ["Severity", "Verification", "Status", "Category", "Location"],
        "f_desc": "Description", "f_other": "Other locations", "f_impact": "Impact", "f_exploit": "Exploit Scenario",
        "f_rec": "Recommendation", "f_res": "Resolution", "f_notreval": "Carried over from the previous audit; its files were not read in full this time, so it was not re-checked.",
        "h_cols": ["ID", "Title", "Location", "Recommendation", "Status"],
        "c_cols": ["Role", "Power", "If compromised or malicious", "Mitigation"],
        "res_fixed": "Fixed in {commit}. {verification}", "res_accepted": "Accepted by {who}: {why}", "res_open": "Open.",
        "levels": [("Critical", "Direct, irreversible loss of funds, full privilege takeover or large-scale data exposure with no special preconditions."),
                   ("High", "Loss of funds, privilege escalation or sensitive data exposure that needs some precondition (a configuration, timing or routine operation)."),
                   ("Medium", "Limited impact, or needs high privileges or several preconditions."),
                   ("Low", "Defense in depth and hardening.")],
        "level_cols": ["Severity", "Meaning"],
        "disclaimer": "This assessment was performed with AI-assisted tooling and reflects the code at the commit listed above. It is not a guarantee that the code is free of vulnerabilities and does not replace an independent professional audit.",
        "i_rows": ["Scope", "Commit", "Date", "Domains", "Verdict"],
        "i_excluded": "excluded", "i_verdict_block": "deliver after fixing the open P0/P1 findings", "i_verdict_ok": "deliverable",
        "h_must": "1. Must fix (P0 / P1)", "h_should": "2. Should fix (P2 / P3)", "h_tools": "3. Scanner result triage",
        "h_dismissed": "4. Dismissed suspected issues", "h_tm": "5. Threat model summary", "h_app": "6. Audit appendices",
        "h_gaps": "7. Knowledge pack gaps", "h_ilim": "8. Limitations",
        "verify_intro": "Traced in code but not yet proven; they count toward the verdict until checked:",
        "verify_cols": ["ID", "Title", "What a person must check"],
        "i_loc": "Location", "i_meta": "Category", "i_issue": "Issue", "i_exploit": "Exploit path", "i_impact": "Impact",
        "i_poc": "PoC", "i_fix": "Fix", "i_rationale": "Severity rationale", "i_cvss": "CVSS", "i_status": "Status",
        "i_onefix": "One-step fix", "i_conf": "confidence", "i_source": "source", "i_pockind": "PoC kind",
        "t_cols": ["Tool", "Version", "Status", "Raw results", "Confirmed", "Dismissed", "Notes"],
        "d_cols": ["Suspected issue", "Location", "Reason dismissed"],
        "tm_assets": "Assets", "tm_roles": "Privileged roles", "tm_bounds": "Trust boundaries",
        "tm_entries": "Entry points: {n}, numbered E1–E{n} in findings.json threatModel.entryPoints.",
        "tm_cov": "Coverage: {read}/{total} files read, {eo} entry-only, {nr} not read; {pct}% of audited lines read (threshold {th}%, {met}); first pass {fp}%; entry points {ep}; backfill rounds {br}.",
        "met": "met", "not_met": "not met", "yes": "yes", "no": "no",
        "tm_own": "Read-group ownership recorded: {rec}; groups with no owner: {unowned}; with two owners: {shared}; lines re-read outside an owner's groups: {outside}.",
        "gaps_cols": ["ID", "Title", "Pack to add it to"],
        "none": "None.",
        "colon": ": ", "paren": " ({x})", "not_applicable": "Not applicable: {reason}",
    },
    "zh": {
        "sev": {"P0": "严重", "P1": "高危", "P2": "中危", "P3": "低危"},
        "status": {"open": "待修复", "fixed": "已修复", "accepted-risk": "已接受风险", "false-positive": "误报"},
        "client_title": "安全评估报告 — {name}",
        "internal_title": "安全审计报告（内部）· {name}",
        "meta": "**出具方** 57Blocks · **客户** {client} · **日期** {date} · **Commit** `{commit}`",
        "internal_note": "仅供 57blocks 项目组内部使用，含修复代码与扫描器原始分拣，不要直接发给客户。",
        "h_summary": "1. 摘要", "h_scope": "2. 范围", "h_limits": "局限",
        "h_overview": "3. 系统概览与信任模型", "h_findings": "4. 发现",
        "h_hardening": "加固建议（低危）", "h_central": "中心化风险",
        "h_invariants": "不变量测试", "h_levels": "5. 级别说明", "h_disclaimer": "6. 免责声明",
        "count_cols": ["级别", "发现", "已修复", "已接受风险", "待修复", "其中待确认"],
        "proof": {"test": "已用测试验证", "live": "已在运行环境验证", "trace": "代码追踪成立", "unverified": "待确认"},
        "priority": "最需要优先处理的问题：",
        "priority_count": "{n} 个严重 / 高危问题尚未修复，详见单独提供的问题明细报告。",
        "summary_note": "本报告只给出整体结论。逐条的问题明细（位置、描述与修复建议）应客户要求单独提供给负责修复的人员。",
        "summary_shared": "本报告中详细说明的问题：{ids}。其余问题只计入上方统计，明细单独提供。",
        "h_bycat": "按类别统计",
        "cat_cols": ["类别", "严重", "高危", "中危", "低危"],
        "cat_hardening": "加固",
        "scope_repo": "范围内路径", "scope_commit": "代码版本", "scope_out": "范围外",
        "scope_method": "方法：自动化分析（{tools}）+ AI 辅助的多视角人工审查 + 对每个严重 / 高危问题的对抗性复核。",
        "coverage": "覆盖：{total} 个文件中 {read} 个逐行通读（占范围内代码行的 {pct}%）；接口入口 {ep}已审查；{shards}；{left} 个文件未逐行通读。",
        "coverage_ep": "{t} 个中 {r} 个", "coverage_shards": "分 {n} 个分片审查", "coverage_single": "单一分片审查",
        "lim_uncovered": "{n} 个文件（{lines} 行）只沿接口调用路径审查，未逐行通读：{files}。",
        "lim_backfill": "范围内 {pct}% 的代码行是在主审查之后的补扫轮次中才通读的。",
        "lim_shards": "以下分片未审计（本次扫描档位未选中，或超出分片上限）：{ids}，对其不作结论。",
        "lim_traced": "重点扫描：{lines} 行代码（占审计代码的 {pct}%）只沿接口入口的调用路径审查，未逐行通读。",
        "level": {"focused": "扫描档位：重点扫描。所有接口入口都已审查；风险最高的部分（{total} 个审查分片中的 {shards} 个，占代码行的 {pct}%）逐行通读，其余只沿接口入口的调用路径审查。",
                  "full": "扫描档位：完整扫描。整个范围逐行通读。"},
        "i_level": "扫描档位",
        "lim_tools": "未成功运行的工具：{tools}。",
        "lim_outside": "以下问题位于声明范围之外，因影响本系统一并报告：{items}。",
        "lim_verify": "{n} 个问题已在代码中追踪成立，但依赖仓库之外的事实，标为待确认：{ids}。",
        "lim_none": "无。",
        "f_cols": ["级别", "验证", "状态", "类别", "位置"],
        "f_desc": "描述", "f_other": "其他位置", "f_impact": "影响", "f_exploit": "利用场景",
        "f_rec": "建议", "f_res": "处理情况", "f_notreval": "沿用上次审计的记录；本次未逐行通读其所在文件，未重新核查。",
        "h_cols": ["ID", "标题", "位置", "建议", "状态"],
        "c_cols": ["角色", "权力", "被盗用或作恶时的后果", "缓解措施"],
        "res_fixed": "已在 {commit} 修复。{verification}", "res_accepted": "由 {who} 接受风险：{why}", "res_open": "待修复。",
        "levels": [("严重", "无特殊前提即可造成直接、不可逆的资金损失、全站越权或大规模数据泄露。"),
                   ("高危", "造成资金损失、越权或敏感数据泄露，但需要一定前提（特定配置、时序或常规操作）。"),
                   ("中危", "影响有限，或需要较高权限 / 较多前提。"),
                   ("低危", "纵深防御与加固建议。")],
        "level_cols": ["级别", "含义"],
        "disclaimer": "本评估借助 AI 辅助工具完成，结论基于上述代码版本。本报告不保证代码不存在漏洞，也不能替代独立的专业审计。",
        "i_rows": ["范围", "Commit", "日期", "领域", "结论"],
        "i_excluded": "排除", "i_verdict_block": "修复未关闭的 P0/P1 后方可交付", "i_verdict_ok": "可交付",
        "h_must": "1. 必须修复（P0 / P1）", "h_should": "2. 建议修复（P2 / P3）", "h_tools": "3. 扫描器结果分拣",
        "h_dismissed": "4. 已排除的疑似问题", "h_tm": "5. 威胁模型摘要", "h_app": "6. 审计附录",
        "h_gaps": "7. 知识包缺口", "h_ilim": "8. 局限",
        "verify_intro": "以下问题已在代码中追踪但尚未证实，核实前计入结论：",
        "verify_cols": ["ID", "标题", "需要人工核实的事实"],
        "i_loc": "位置", "i_meta": "类别", "i_issue": "问题", "i_exploit": "利用路径", "i_impact": "影响",
        "i_poc": "PoC", "i_fix": "修复", "i_rationale": "定级理由", "i_cvss": "CVSS", "i_status": "状态",
        "i_onefix": "一键修复", "i_conf": "置信度", "i_source": "来源", "i_pockind": "验证方式",
        "t_cols": ["工具", "版本", "状态", "原始结果", "确认为真", "已排除", "说明"],
        "d_cols": ["疑似问题", "位置", "排除理由"],
        "tm_assets": "资产", "tm_roles": "特权角色", "tm_bounds": "信任边界",
        "tm_entries": "接口入口：{n} 个，在 findings.json threatModel.entryPoints 中编号 E1–E{n}。",
        "tm_cov": "覆盖：{total} 个文件中 {read} 个通读、{eo} 个仅入口、{nr} 个未读；已审分片代码行通读 {pct}%（门槛 {th}%，{met}）；首轮 {fp}%；接口入口 {ep}；补扫 {br} 轮。",
        "met": "达标", "not_met": "未达标", "yes": "是", "no": "否",
        "tm_own": "通读组归属已记录：{rec}；无人负责的组：{unowned}；多人负责的组：{shared}；在自己负责的组之外重读的行数：{outside}。",
        "gaps_cols": ["ID", "标题", "应补入的知识包"],
        "none": "无。",
        "colon": "：", "paren": "（{x}）", "not_applicable": "不适用：{reason}",
    },
}


def fail(msg):
    sys.exit(f"render_report: {msg}")


def load(path, required=True):
    if not os.path.exists(path):
        if required:
            fail(f"missing {path}")
        return {}
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        fail(f"cannot read {path}: {e}")


# ---------- inline text: `code` and **bold** are kept, everything else is escaped ----------
INLINE = re.compile(r"(`[^`\n]+`|\*\*[^*\n]+\*\*)")


def md_inline(text, cell=False):
    out = []
    for part in INLINE.split(str(text)):
        if not part:
            continue
        if part.startswith("`") and part.endswith("`") and len(part) > 1:
            out.append(part)
        elif part.startswith("**") and part.endswith("**") and len(part) > 4:
            out.append("**" + md_plain(part[2:-2]) + "**")
        else:
            out.append(md_plain(part))
    s = "".join(out)
    if cell:
        s = s.replace("|", "\\|").replace("\n", "<br>")
    return s


def md_plain(t):
    t = t.replace("\\", "\\\\").replace("<", "&lt;").replace(">", "&gt;")
    t = t.replace("*", "\\*").replace("](", "]\\(")
    # GFM ignores intraword underscores (CSMA_STRIPE_KEY); escape only the others
    t = re.sub(r"(?<![0-9A-Za-z])_|_(?![0-9A-Za-z])", r"\\_", t)
    return t


def html_inline(text):
    out = []
    for part in INLINE.split(str(text)):
        if not part:
            continue
        if part.startswith("`") and part.endswith("`") and len(part) > 1:
            out.append(f"<code>{html.escape(part[1:-1])}</code>")
        elif part.startswith("**") and part.endswith("**") and len(part) > 4:
            out.append(f"<strong>{html.escape(part[2:-2])}</strong>")
        else:
            out.append(html.escape(part))
    return "".join(out).replace("\n", "<br>")


# ---------- a small document model with two writers ----------
class Doc:
    def __init__(self):
        self.blocks = []

    def h(self, level, text, anchor=None):
        self.blocks.append(("h", level, text, anchor))

    def p(self, text, cls=None):
        for para in re.split(r"\n\s*\n", str(text).strip()):
            if para.strip():
                self.blocks.append(("p", para.strip(), cls))

    def ul(self, items):
        items = [i for i in items if str(i).strip()]
        if items:
            self.blocks.append(("ul", items))

    def table(self, cols, rows, cls=None):
        if rows:
            self.blocks.append(("table", cols, rows, cls))

    def code(self, text, lang=""):
        if str(text).strip():
            self.blocks.append(("code", str(text).rstrip("\n"), lang))

    def field(self, label, text):
        if text and str(text).strip():
            self.blocks.append(("field", label, str(text).strip()))

    def open(self, cls):
        self.blocks.append(("open", cls))

    def close(self):
        self.blocks.append(("close",))

    def blocks_from(self, items):
        """Blocks written by the auditor in report-text.json."""
        for b in items or []:
            if not isinstance(b, dict):
                self.p(b)
            elif "text" in b:
                self.p(b["text"])
            elif "bullets" in b:
                self.ul(b["bullets"])
            elif "table" in b:
                t = b["table"]
                self.table(t.get("columns", []), t.get("rows", []))
            elif "code" in b:
                self.code(b["code"], b.get("lang", ""))

    def markdown(self):
        out = []
        for b in self.blocks:
            kind = b[0]
            if kind == "h":
                out.append("#" * b[1] + " " + md_inline(b[2]))
            elif kind == "p":
                text = md_inline(b[1]).replace("\n", "  \n")
                out.append(f"> {text}" if b[2] == "note" else text)
            elif kind == "ul":
                out.append("\n".join("- " + md_inline(i).replace("\n", " ") for i in b[1]))
            elif kind == "table":
                cols, rows = b[1], b[2]
                lines = ["| " + " | ".join(md_inline(c, True) for c in cols) + " |",
                         "|" + "---|" * len(cols)]
                for r in rows:
                    cells = list(r) + [""] * (len(cols) - len(r))
                    lines.append("| " + " | ".join(md_inline(c, True) for c in cells[:len(cols)]) + " |")
                out.append("\n".join(lines))
            elif kind == "code":
                fence = "````" if "```" in b[1] else "```"
                out.append(f"{fence}{b[2]}\n{b[1]}\n{fence}")
            elif kind == "field":
                out.append(f"**{md_plain(b[1])}** — " + md_inline(b[2]).replace("\n", "  \n"))
        return "\n\n".join(out) + "\n"

    def html(self):
        out = []
        for b in self.blocks:
            kind = b[0]
            if kind == "h":
                anchor = f' id="{html.escape(b[3])}"' if b[3] else ""
                out.append(f"<h{b[1]}{anchor}>{html_inline(b[2])}</h{b[1]}>")
            elif kind == "p":
                cls = f' class="{b[2]}"' if b[2] else ""
                out.append(f"<p{cls}>{html_inline(b[1])}</p>")
            elif kind == "ul":
                out.append("<ul>" + "".join(f"<li>{html_inline(i)}</li>" for i in b[1]) + "</ul>")
            elif kind == "table":
                cols, rows, cls = b[1], b[2], b[3]
                c = f' class="{cls}"' if cls else ""
                head = "".join(f"<th>{html_inline(x)}</th>" for x in cols)
                body = "".join("<tr>" + "".join(f"<td>{cell_html(x)}</td>" for x in (list(r) + [""] * len(cols))[:len(cols)])
                               + "</tr>" for r in rows)
                out.append(f"<table{c}><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>")
            elif kind == "code":
                lang = f' class="language-{html.escape(b[2])}"' if b[2] else ""
                out.append(f"<pre><code{lang}>{html.escape(b[1])}</code></pre>")
            elif kind == "field":
                out.append(f"<p><strong>{html.escape(b[1])}</strong> — {html_inline(b[2])}</p>")
            elif kind == "open":
                out.append(f'<section class="{b[1]}">')
            elif kind == "close":
                out.append("</section>")
        return "\n".join(out)


SEV_TAG = re.compile(r"^@sev:(P[0-3]):(.*)$", re.S)


def cell_html(x):
    m = SEV_TAG.match(str(x))
    if m:
        return f'<span class="sev {m.group(1).lower()}">{html.escape(m.group(2))}</span>'
    return html_inline(x)


def sev_cell(L, sev):
    """A severity cell: a coloured badge in HTML, plain text in Markdown."""
    return f"@sev:{sev}:{L['sev'][sev]}" + L["paren"].format(x=sev)


def strip_tags(doc_md):
    return re.sub(r"@sev:P[0-3]:", "", doc_md)


# ---------- helpers on findings ----------
def sort_key(f):
    m = SEC_NUM.search(f.get("id", ""))
    return (ORDER.get(f.get("severity"), 9), int(m.group(1)) if m else 0)


def has_section(f):
    """P0–P2, and P3 with an exploit path, get their own section; other P3 go in the table."""
    return f["severity"] != "P3" or bool(str(f.get("exploit") or "").strip())


def proof(L, f):
    """How far a finding was proven, as the client sees it. Only a passing PoC or live check
    counts as verified; a P0/P1 without one never shows as verified."""
    if f.get("confidence") == "needs-verification":
        return L["proof"]["unverified"]
    if f.get("confidence") == "confirmed" and f.get("pocKind") in ("unit-test", "live"):
        return L["proof"]["test" if f["pocKind"] == "unit-test" else "live"]
    return L["proof"]["trace"]


def resolution(L, f):
    st = f.get("status", "open")
    if st == "fixed":
        return L["res_fixed"].format(commit=f.get("fixCommit", "?"), verification=f.get("verification", "")).strip()
    if st == "accepted-risk":
        return L["res_accepted"].format(who=f.get("acceptedBy", "?"), why=f.get("acceptedReason", ""))
    return L["res_open"]


def auto_limitations(L, doc, findings, client):
    cov = doc.get("coverage") or {}
    files = cov.get("files") or {}
    out = []
    # traced files (focused level) are reported by the traced-lines line below, not here
    unc = [u for u in cov.get("uncovered") or [] if u.get("status") != "not-selected" and not u.get("traced")]
    if unc:
        lines = sum(u.get("unreadLines", u.get("lines", 0)) for u in unc)
        names = ", ".join(f"`{u['path']}`" for u in unc[:8]) + (" …" if len(unc) > 8 else "")
        out.append(L["lim_uncovered"].format(n=len(unc), lines=lines, files=names))
    if files.get("tracedOnlyLines"):
        traced = files["tracedOnlyLines"]
        out.append(L["lim_traced"].format(lines=traced, pct=round(100 * traced / max(traced + files.get("auditedLines", 0), 1))))
    if files.get("backfillOnlyLines") and files.get("auditedLines"):
        out.append(L["lim_backfill"].format(pct=round(100 * files["backfillOnlyLines"] / files["auditedLines"], 1)))
    skipped = [s["id"] for s in cov.get("shards") or [] if not s.get("selected", True)]
    if skipped:
        out.append(L["lim_shards"].format(ids=", ".join(skipped)))
    bad = [t.get("name", "?") for t in doc.get("tools") or [] if t.get("status") not in (None, "ran")]
    if bad:
        out.append(L["lim_tools"].format(tools=", ".join(bad)))
    outside = list(outside_scope(findings, doc.get("scope")))
    if outside:
        out.append(L["lim_outside"].format(items=", ".join(outside)))
    nv = [f["id"] for f in findings if f.get("confidence") == "needs-verification"]
    if nv and client:
        out.append(L["lim_verify"].format(n=len(nv), ids=", ".join(nv[:20]) + (" …" if len(nv) > 20 else "")))
    return out


def level_line(L, doc):
    cov = doc.get("coverage") or {}
    level = cov.get("level") or (doc.get("scope") or {}).get("level")
    if level not in ("focused", "full"):
        return ""
    files, shards = cov.get("files") or {}, cov.get("shards") or []
    if level == "focused":
        audited = [x for x in shards if x.get("selected", True)]
        key = [x for x in audited if x.get("key")]
        lines = sum(x.get("lines", 0) for x in audited) or 1
        return L["level"]["focused"].format(shards=len(key), total=len(audited),
                                            pct=round(100 * sum(x.get("lines", 0) for x in key) / lines))
    return L["level"]["full"]


def coverage_line(L, doc):
    cov = doc.get("coverage") or {}
    files, ep = cov.get("files") or {}, cov.get("entryPoints") or {}
    if not files:
        return ""
    shards = len(cov.get("shards") or [])
    return L["coverage"].format(
        read=files.get("read", 0), total=files.get("total", 0), pct=files.get("lineWeightedPct", files.get("auditedPct", 0)),
        ep=L["coverage_ep"].format(r=ep.get("reviewed", 0), t=ep.get("total", 0)),
        shards=L["coverage_shards"].format(n=shards) if shards > 1 else L["coverage_single"],
        left=files.get("total", 0) - files.get("read", 0))


# ---------- client report ----------
def client_detail(ct):
    """summary (default): counts and categories only, plus the findings listed in client.share;
    full: every finding with its location, description and fix."""
    return "full" if str(ct.get("detail") or "").lower() == "full" else "summary"


def detailed_in_client(ct, f):
    return client_detail(ct) == "full" or f.get("id") in set(ct.get("share") or [])


def client_report(L, doc, text, findings):
    proj, scope = doc.get("project") or {}, doc.get("scope") or {}
    ct = text.get("client") or {}
    cf = ct.get("findings") or {}
    shown = [f for f in findings if f.get("status") != "false-positive"]
    full = client_detail(ct) == "full"
    detailed = [f for f in shown if detailed_in_client(ct, f)]
    d = Doc()
    d.h(1, L["client_title"].format(name=proj.get("name", "")))
    d.p(L["meta"].format(client=proj.get("client", ""), date=scope.get("date", ""),
                         commit=str(scope.get("commit", ""))[:12]), "meta")

    d.h(2, L["h_summary"])
    if level_line(L, doc):
        d.p(level_line(L, doc))
    d.p(ct.get("summary", ""))
    rows = []
    for sev in ORDER:
        fs = [f for f in shown if f["severity"] == sev]
        rows.append([sev_cell(L, sev), len(fs), sum(f.get("status") == "fixed" for f in fs),
                     sum(f.get("status") == "accepted-risk" for f in fs), sum(f.get("status", "open") == "open" for f in fs),
                     sum(f.get("confidence") == "needs-verification" for f in fs)])
    d.table(L["count_cols"], rows)
    top = [f for f in shown if f["severity"] in ("P0", "P1") and f.get("status", "open") == "open"]
    top_shown = [f for f in top if f in detailed]
    if top_shown:
        d.p(L["priority"])
        d.ul([f"**{f['id']}** {cf.get(f['id'], {}).get('title') or f['title']}"
          + L["paren"].format(x=L["sev"][f["severity"]] + " · " + proof(L, f)) for f in top_shown])
    if len(top_shown) < len(top):
        d.p(L["priority_count"].format(n=len(top) - len(top_shown)))
    if not full:
        # Summary client report (the default): counts by category instead of per-finding details,
        # so nothing goes to the client that a person has not chosen to share
        cats = {}
        for f in shown:
            c = str(cf.get(f["id"], {}).get("category") or "").strip() or L["cat_hardening"]
            cats.setdefault(c, {k: 0 for k in ORDER})[f["severity"]] += 1
        d.h(3, L["h_bycat"])
        d.table(L["cat_cols"], [[c, *[n[k] for k in ORDER]] for c, n in
                                sorted(cats.items(), key=lambda kv: [-kv[1][k] for k in ORDER])])
        if detailed:
            d.p(L["summary_shared"].format(ids=", ".join(f["id"] for f in detailed)))

    d.h(2, L["h_scope"])
    tools = ", ".join(t.get("name", "") for t in doc.get("tools") or []) or "—"
    c = L["colon"]
    d.ul([f"{L['scope_repo']}{c}" + ", ".join(f"`{p}`" for p in scope.get("paths") or []),
          f"{L['scope_commit']}{c}`{scope.get('commit', '')}`",
          (f"{L['scope_out']}{c}" + "; ".join(str(x) for x in scope.get("excluded") or [])) if scope.get("excluded") else "",
          *(ct.get("scope") or []),
          level_line(L, doc),
          coverage_line(L, doc),
          L["scope_method"].format(tools=tools)])
    d.h(3, L["h_limits"])
    lim = auto_limitations(L, doc, shown, True) + list(ct.get("limitations") or [])
    d.ul(lim) if lim else d.p(L["lim_none"])

    d.h(2, L["h_overview"])
    d.p(ct.get("systemOverview", ""))

    d.h(2, L["h_findings"])
    if not full:
        d.p(L["summary_note"])
    for f in [f for f in detailed if has_section(f)]:
        c = cf.get(f["id"], {})
        locs = f.get("location") or []
        d.open(f"finding {f['severity'].lower()}")
        d.h(3, f"{f['id']} — {c.get('title') or f['title']}", f["id"])
        d.table(L["f_cols"], [[sev_cell(L, f["severity"]), proof(L, f), L["status"].get(f.get("status", "open"), f.get("status")),
                               c.get("category", ""), f"`{locs[0]}`" if locs else ""]])
        d.field(L["f_desc"], c.get("description") or f.get("description"))
        if len(locs) > 1:
            d.field(L["f_other"], ", ".join(f"`{x}`" for x in locs[1:]))
        d.field(L["f_impact"], c.get("impact") or f.get("impact"))
        d.field(L["f_exploit"], c.get("exploit") or f.get("exploit"))
        d.field(L["f_rec"], c.get("recommendation") or f.get("recommendation"))
        d.field(L["f_res"], resolution(L, f) + ((" " + L["f_notreval"]) if f.get("notRevalidated") else ""))
        d.close()
    hard = [f for f in detailed if not has_section(f)]
    if hard:
        d.h(3, L["h_hardening"])
        d.table(L["h_cols"], [[f["id"], cf.get(f["id"], {}).get("title") or f["title"],
                               f"`{f['location'][0]}`" if f.get("location") else "",
                               cf.get(f["id"], {}).get("recommendation") or f.get("recommendation", ""),
                               L["status"].get(f.get("status", "open"), f.get("status"))] for f in hard], "hardening")
    cent = ct.get("centralization") or []
    if full:  # privileged powers are details too: only in the full client report
        d.h(3, L["h_central"])
        if cent:
            d.table(L["c_cols"], [[r.get("role", ""), r.get("power", ""), r.get("impact", ""), r.get("mitigation", "")]
                                  for r in cent])
        else:
            d.p(L["none"])
    if ct.get("invariantTests"):
        d.h(3, L["h_invariants"])
        d.blocks_from(ct["invariantTests"])

    d.h(2, L["h_levels"])
    d.table(L["level_cols"], [[sev_cell(L, sev), meaning] for sev, (name, meaning) in zip(ORDER, L["levels"])])
    d.h(2, L["h_disclaimer"])
    d.p(ct.get("disclaimer") or L["disclaimer"], "disclaimer")
    return d


# ---------- internal report ----------
def internal_report(L, doc, text, findings):
    proj, scope, tm = doc.get("project") or {}, doc.get("scope") or {}, doc.get("threatModel") or {}
    it = text.get("internal") or {}
    d = Doc()
    d.h(1, L["internal_title"].format(name=proj.get("name", "")))
    d.p(L["internal_note"], "note")
    counts = {s: sum(f["severity"] == s for f in findings if f.get("status", "open") == "open") for s in ORDER}
    blocking = counts["P0"] + counts["P1"]
    verdict = it.get("verdict") or (L["i_verdict_block"] if blocking else L["i_verdict_ok"])
    d.table(["", ""], [
        [L["i_rows"][0], ", ".join(f"`{p}`" for p in scope.get("paths") or [])
         + (L["paren"].format(x=L["i_excluded"] + L["colon"] + "; ".join(str(x) for x in scope.get("excluded")))
            if scope.get("excluded") else "")],
        [L["i_rows"][1], f"`{scope.get('commit', '')}`" + (L["paren"].format(x=scope["branch"]) if scope.get("branch") else "")],
        [L["i_rows"][2], scope.get("date", "")],
        [L["i_rows"][3], ", ".join(proj.get("domains") or []) + (" · " + ", ".join(proj["protocolTypes"]) if proj.get("protocolTypes") else "")],
        [L["i_rows"][4], " · ".join(f"{s} {counts[s]}" for s in ORDER) + " — " + verdict],
    ] + ([[L["i_level"], level_line(L, doc)]] if level_line(L, doc) else []))

    def finding(f):
        loc = f.get("location") or []
        d.open(f"finding {f['severity'].lower()}")
        d.h(3, f"{f['id']} [{f['severity']}] {f['title']}", f["id"])
        d.field(L["i_loc"], ", ".join(f"`{x}`" for x in loc))
        meta = [f.get("category", ""), f.get("cwe", ""), f"{L['i_conf']} {f.get('confidence', '?')}",
                f"{L['i_source']} {f.get('source', '?')}"] + ([f"{L['i_pockind']} {f['pocKind']}"] if f.get("pocKind") else [])
        d.field(L["i_meta"], " · ".join(x for x in meta if x))
        d.field(L["i_issue"], f.get("description"))
        d.field(L["i_exploit"], f.get("exploit"))
        d.field(L["i_impact"], f.get("impact"))
        d.field(L["i_poc"], f.get("poc"))
        d.field(L["i_fix"], f.get("recommendation"))
        d.code(f.get("fixDiff", ""), "diff")
        d.field(L["i_rationale"], f.get("severityRationale"))
        d.field(L["i_cvss"], f"`{f['cvss']}`" if f.get("cvss") else "")
        st = L["status"].get(f.get("status", "open"), f.get("status"))
        d.field(L["i_status"], " ".join(x for x in [st, f"`{f['fixCommit']}`" if f.get("fixCommit") else "",
                                                     f.get("verification", "")] if x))
        if f.get("status", "open") == "open":
            d.field(L["i_onefix"], f"`sec-fix {f['id']}`")
        d.close()

    d.h(2, L["h_must"])
    nv = [f for f in findings if f["severity"] in ("P0", "P1") and f.get("confidence") == "needs-verification"]
    if nv:
        d.p(L["verify_intro"])
        checks = it.get("verify") or {}
        d.table(L["verify_cols"], [[f["id"], f["title"], checks.get(f["id"], "")] for f in nv])
    must = [f for f in findings if f["severity"] in ("P0", "P1")]
    for f in must:
        finding(f)
    if not must:
        d.p(L["none"])
    d.h(2, L["h_should"])
    for f in [f for f in findings if f["severity"] in ("P2", "P3")]:
        finding(f)

    d.h(2, L["h_tools"])
    d.table(L["t_cols"], [[t.get("name", ""), t.get("version", ""), t.get("status", ""), t.get("rawResults", ""),
                           t.get("truePositives", ""), t.get("dismissedResults", ""), t.get("note", "")]
                          for t in doc.get("tools") or []])
    d.h(2, L["h_dismissed"])
    dis = doc.get("dismissed") or []
    d.table(L["d_cols"], [[x.get("summary", ""), f"`{x['location']}`" if x.get("location") else "", x.get("reason", "")]
                          for x in dis]) if dis else d.p(L["none"])

    d.h(2, L["h_tm"])
    for key, label in (("assets", "tm_assets"), ("privilegedRoles", "tm_roles"), ("trustBoundaries", "tm_bounds")):
        if tm.get(key):
            d.h(3, L[label])
            d.ul(tm[key])
    if tm.get("entryPoints"):
        d.p(L["tm_entries"].format(n=len(tm["entryPoints"])))
    cov = doc.get("coverage") or {}
    if cov.get("files"):
        fl, ep = cov["files"], cov.get("entryPoints") or {}
        d.p(L["tm_cov"].format(read=fl.get("read", 0), total=fl.get("total", 0), eo=fl.get("entryOnly", 0),
                               nr=fl.get("notRead", 0), pct=fl.get("auditedPct", 0), th=cov.get("threshold", 95),
                               met=L["met"] if cov.get("met") else L["not_met"], fp=fl.get("firstPassPct", "—"),
                               ep=f"{ep.get('reviewed', 0)}/{ep.get('total', 0)}", br=cov.get("backfillRounds", 0)))
        own = cov.get("ownership") or {}
        if own:
            d.p(L["tm_own"].format(
                rec=L["yes"] if own.get("recorded") else L["no"],
                unowned=", ".join(own.get("unowned") or []) or "—",
                shared=", ".join(own.get("shared") or {}) or "—",
                outside=sum((own.get("outsideOwnedLines") or {}).values())))
    d.blocks_from(it.get("threatModel"))

    d.h(2, L["h_app"])
    for i, sec in enumerate(it.get("appendices") or [], 1):
        d.h(3, f"6.{i} {sec.get('title', '')}")
        if sec.get("notApplicable"):
            d.p(L["not_applicable"].format(reason=sec["notApplicable"]))
        d.blocks_from(sec.get("blocks"))

    d.h(2, L["h_gaps"])
    gaps = [f for f in findings if f.get("category") == "NEW"]
    packs = it.get("gaps") or {}
    d.table(L["gaps_cols"], [[f["id"], f["title"], packs.get(f["id"], "")] for f in gaps]) if gaps else d.p(L["none"])

    d.h(2, L["h_ilim"])
    lim = auto_limitations(L, doc, findings, False) + list(it.get("limitations") or [])
    d.ul(lim) if lim else d.p(L["lim_none"])
    return d


def page(template, lang, title, body):
    return (template.replace("{{LANG}}", lang).replace("{{TITLE}}", html.escape(title)).replace("{{BODY}}", body))


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "security-audit"
    doc = load(os.path.join(root, "findings.json"))
    text = load(os.path.join(root, "report-text.json"))
    lang = (doc.get("project") or {}).get("language") or text.get("language") or "en"
    L = L10N.get(lang, L10N["en"])
    client_lang = (text.get("client") or {}).get("language") or lang
    LC = L10N.get(client_lang, L10N["en"])
    findings = sorted(doc.get("findings") or [], key=sort_key)
    ids = {f.get("id") for f in findings}

    problems = []
    for part in ("client", "internal"):
        for key in ("findings", "verify", "gaps"):
            for fid in ((text.get(part) or {}).get(key) or {}):
                if fid not in ids:
                    problems.append(f"report-text.json {part}.{key} names {fid}, which is not a finding")
    cf = (text.get("client") or {}).get("findings") or {}
    for f in findings:
        if f.get("status") != "false-positive" and has_section(f) and not str(cf.get(f["id"], {}).get("category", "")).strip():
            problems.append(f"{f['id']}: client.findings.{f['id']}.category is missing (the kind of issue in plain words)")
    if problems:
        for p in problems:
            print(p)
        fail(f"{len(problems)} problems; nothing written")

    tpl_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "templates", "report.html")
    with open(tpl_path) as fh:
        template = fh.read()
    proj = doc.get("project") or {}
    for name, d, title, lg in (("report-client", client_report(LC, doc, text, findings), LC["client_title"], client_lang),
                               ("report-internal", internal_report(L, doc, text, findings), L["internal_title"], lang)):
        title = title.format(name=proj.get("name", ""))
        with open(os.path.join(root, name + ".md"), "w") as fh:
            fh.write(strip_tags(d.markdown()))
        with open(os.path.join(root, name + ".html"), "w") as fh:
            fh.write(page(template, lg if lg != "zh" else "zh-CN", title, d.html()))
        print(f"wrote {os.path.join(root, name)}.md and .html")


if __name__ == "__main__":
    main()
