#!/usr/bin/env python3
"""Render the audit report, as Markdown and HTML, and the audit trail, from data.

Usage: python3 render_report.py [security-audit-dir]

Inputs:
  <dir>/findings.json     findings, scope, tools, dismissed, threatModel, coverage
  <dir>/report-text.json  the prose the auditor writes (templates/report-text.md):
                          the summary, the reader's wording of each finding, limitations,
                          and the audit-trail appendices as text, bullet, table and code blocks
Writes <dir>/report.md and <dir>/report.html, the one report to deliver: Critical and High
findings in full, each Medium finding in one short paragraph, Low findings one line each in a
table. Writes <dir>/audit-trail/appendices.md, the audit's working records (scanner triage,
dismissed candidates, threat model, review appendices, knowledge pack gaps, per-finding
records) that check_report.py reads and the report does not show. Everything countable
(severity counts, coverage, scope, tables) comes from findings.json; the prose fields only
add words. Text is escaped for each format, so "<id>", "|" and "*" in prose survive; inline
`code` and **bold** are kept. Exits 1, writing nothing, when a Critical, High or Medium
finding has no category in words or report-text.json names an unknown finding id.
"""

import html
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from report_common import TRAIL, UnsafeOutput, check_output, open_output, outside_scope, text_parts  # noqa: E402

ORDER = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
SEC_NUM = re.compile(r"SEC-(\d+)")
L10N = {
    "en": {
        "sev": {"P0": "Critical", "P1": "High", "P2": "Medium", "P3": "Low"},
        "status": {"open": "Open", "fixed": "Fixed", "accepted-risk": "Acknowledged", "false-positive": "False positive"},
        "title": "Security Audit Report — {name}",
        "trail_title": "Audit trail — {name}",
        "trail_note": "Working records of the audit for the audit team: scanner triage, dismissed candidates, threat model and review appendices. The report to deliver is report.md, one directory up.",
        "meta": "**Prepared by** 57Blocks · **For** {client} · **Date** {date} · **Commit** `{commit}`",
        "h_summary": "1. Summary", "h_scope": "2. Scope and limitations", "h_limits": "Limitations",
        "h_overview": "3. System overview and trust model", "h_high": "4. Critical and High findings",
        "h_medium": "5. Medium findings", "h_low": "6. Low findings", "h_central": "Centralization risks",
        "h_invariants": "Invariant tests", "h_levels": "7. Severity classification", "h_disclaimer": "8. Disclaimer",
        "count_cols": ["Severity", "Found", "Fixed", "Acknowledged", "Open", "Of which unverified"],
        "proof": {"test": "Verified by test", "live": "Verified on a running instance", "trace": "Traced in code",
                  "unverified": "Needs verification"},
        "priority": "Fix first:",
        "scope_repo": "Paths in scope", "scope_commit": "Commit", "scope_out": "Out of scope",
        "scope_method": "Methodology: automated analysis ({tools}) + AI-assisted multi-perspective manual review + adversarial verification of every Critical/High finding.",
        "scope_changes": "Change reviewed: `{base}..{head}` ({n} changed files), read in full first; the rest of the scope was reviewed for its interaction with the change.",
        "scope_trail": "The audit's working records (coverage, review tables, dismissed candidates) are in `audit-trail/appendices.md`.",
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
        "lim_earlier": "Found again in this audit but closed by an earlier decision read from the project's security-audit/findings.json, which anyone with write access to the repository can edit; confirm each decision before relying on it: {items}.",
        "earlier_fp": "{id} ({sev}, {title}): false positive, reason: {why}",
        "earlier_ar": "{id} ({sev}, {title}): risk accepted by {who}, reason: {why}",
        "earlier_now": " (this audit rated it {sev}: {title})",
        "lim_none": "None.",
        "f_cols": ["Severity", "Verification", "Status", "Category", "Location"],
        "f_desc": "Description", "f_other": "Other locations", "f_impact": "Impact", "f_exploit": "Exploit scenario",
        "f_poc": "Proof", "f_rec": "Recommendation", "f_res": "Resolution", "f_why": "Why this severity",
        "f_notreval": "Carried over from the previous audit; its files were not read in full this time, so it was not re-checked.",
        "notreval_short": "carried over, not re-checked",
        "m_intro": "Each Medium finding in brief: where it is, what goes wrong, and the fix.",
        "m_fix": "Fix",
        "h_cols": ["ID", "Title", "Location", "Recommendation", "Status"],
        "c_cols": ["Role", "Power", "If compromised or malicious", "Mitigation"],
        "res_fixed": "Fixed in {commit}. {verification}", "res_accepted": "Accepted by {who}: {why}", "res_open": "Open.", "res_open_note": "Open. Last fix attempt: {note}",
        "levels": [("Critical", "Direct, irreversible loss of funds, full privilege takeover or large-scale data exposure with no special preconditions."),
                   ("High", "Loss of funds, privilege escalation or sensitive data exposure that needs some precondition (a configuration, timing or routine operation)."),
                   ("Medium", "Limited impact, or needs high privileges or several preconditions."),
                   ("Low", "Defense in depth and hardening.")],
        "level_cols": ["Severity", "Meaning"],
        "disclaimer": "This assessment was performed with AI-assisted tooling and reflects the code at the commit listed above. It is not a guarantee that the code is free of vulnerabilities and does not replace an independent professional audit.",
        "i_rows": ["Scope", "Commit", "Date", "Domains", "Verdict"],
        "i_excluded": "excluded", "i_verdict_block": "deliver after fixing the open P0/P1 findings", "i_verdict_ok": "deliverable",
        "verify_intro": "Traced in code but not yet proven; confirm these facts before relying on the severity:",
        "verify_cols": ["ID", "Title", "What to confirm"],
        "t_tools": "1. Scanner result triage", "t_dismissed": "2. Dismissed suspected issues", "t_tm": "3. Threat model",
        "t_app": "4. Audit appendices", "t_gaps": "5. Knowledge pack gaps", "t_notes": "6. Limitations and notes",
        "t_records": "7. Finding records",
        "i_meta": "Item", "i_rationale": "Severity rationale", "i_cvss": "CVSS",
        "i_conf": "confidence", "i_source": "source", "i_pockind": "PoC kind",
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
        "title": "安全审计报告 — {name}",
        "trail_title": "审计过程记录 — {name}",
        "trail_note": "审计团队使用的工作记录：扫描器分拣、已排除的疑似问题、威胁模型与审查附录。交付的报告是上一级目录的 report.md。",
        "meta": "**出具方** 57Blocks · **客户** {client} · **日期** {date} · **Commit** `{commit}`",
        "h_summary": "1. 摘要", "h_scope": "2. 范围与局限", "h_limits": "局限",
        "h_overview": "3. 系统概览与信任模型", "h_high": "4. 严重与高危问题",
        "h_medium": "5. 中危问题", "h_low": "6. 低危问题", "h_central": "中心化风险",
        "h_invariants": "不变量测试", "h_levels": "7. 级别说明", "h_disclaimer": "8. 免责声明",
        "count_cols": ["级别", "发现", "已修复", "已接受风险", "待修复", "其中待确认"],
        "proof": {"test": "已用测试验证", "live": "已在运行环境验证", "trace": "代码追踪成立", "unverified": "待确认"},
        "priority": "优先修复：",
        "scope_repo": "范围内路径", "scope_commit": "代码版本", "scope_out": "范围外",
        "scope_method": "方法：自动化分析（{tools}）+ AI 辅助的多视角人工审查 + 对每个严重 / 高危问题的对抗性复核。",
        "scope_changes": "审查的改动：`{base}..{head}`（{n} 个改动文件），先逐行通读；范围内其余代码按其与改动的交互审查。",
        "scope_trail": "审计过程记录（覆盖率、审查表格、已排除的疑似问题）在 `audit-trail/appendices.md`。",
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
        "lim_earlier": "以下问题本次审计再次发现，但因项目中 security-audit/findings.json 记录的早先决定而关闭；任何有仓库写权限的人都能修改该文件，采信前请逐条确认：{items}。",
        "earlier_fp": "{id}（{sev}，{title}）：误报，理由：{why}",
        "earlier_ar": "{id}（{sev}，{title}）：已接受风险，接受人 {who}，理由：{why}",
        "earlier_now": "（本次审计评为 {sev}：{title}）",
        "lim_none": "无。",
        "f_cols": ["级别", "验证", "状态", "类别", "位置"],
        "f_desc": "描述", "f_other": "其他位置", "f_impact": "影响", "f_exploit": "利用场景",
        "f_poc": "验证", "f_rec": "修复建议", "f_res": "处理情况", "f_why": "定级理由",
        "f_notreval": "沿用上次审计的记录；本次未逐行通读其所在文件，未重新核查。",
        "notreval_short": "沿用上次记录，未重新核查",
        "m_intro": "每个中危问题简要说明：位置、问题和修复方法。",
        "m_fix": "修复",
        "h_cols": ["ID", "标题", "位置", "建议", "状态"],
        "c_cols": ["角色", "权力", "被盗用或作恶时的后果", "缓解措施"],
        "res_fixed": "已在 {commit} 修复。{verification}", "res_accepted": "由 {who} 接受风险：{why}", "res_open": "待修复。", "res_open_note": "待修复。上次修复尝试：{note}",
        "levels": [("严重", "无特殊前提即可造成直接、不可逆的资金损失、全站越权或大规模数据泄露。"),
                   ("高危", "造成资金损失、越权或敏感数据泄露，但需要一定前提（特定配置、时序或常规操作）。"),
                   ("中危", "影响有限，或需要较高权限 / 较多前提。"),
                   ("低危", "纵深防御与加固建议。")],
        "level_cols": ["级别", "含义"],
        "disclaimer": "本评估借助 AI 辅助工具完成，结论基于上述代码版本。本报告不保证代码不存在漏洞，也不能替代独立的专业审计。",
        "i_rows": ["范围", "Commit", "日期", "领域", "结论"],
        "i_excluded": "排除", "i_verdict_block": "修复未关闭的 P0/P1 后方可交付", "i_verdict_ok": "可交付",
        "verify_intro": "以下问题已在代码中追踪但尚未证实，依赖其级别前请先确认：",
        "verify_cols": ["ID", "标题", "需要确认的事实"],
        "t_tools": "1. 扫描器结果分拣", "t_dismissed": "2. 已排除的疑似问题", "t_tm": "3. 威胁模型",
        "t_app": "4. 审计附录", "t_gaps": "5. 知识包缺口", "t_notes": "6. 局限与备注",
        "t_records": "7. 问题记录",
        "i_meta": "条目", "i_rationale": "定级理由", "i_cvss": "CVSS",
        "i_conf": "置信度", "i_source": "来源", "i_pockind": "验证方式",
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
    # Backticks and brackets are escaped too: a stray backtick next to a code span changes where CommonMark closes it
    # and lets raw HTML through, and [x][1] with a "[1]: javascript:..." line makes a link (SEC-012)
    t = t.replace("\\", "\\\\").replace("<", "&lt;").replace(">", "&gt;")
    t = t.replace("*", "\\*").replace("`", "\\`").replace("[", "\\[").replace("]", "\\]")
    # GFM ignores intraword underscores (STRIPE_SECRET_KEY); escape only the others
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


# ---------- long finding text cut into paragraphs, labelled lines and lists ----------
# A list marker opens the text or follows a sentence end, colon or semicolon: "set the fee to 1. Then …" and
# "option (a) is cheap" are prose, not lists
MARK_START = r"(?:^|(?<=[.!?:;。！？：；]\s)|(?<=[。！？：；]))"
LETTER = re.compile(MARK_START + r"[(（]([a-h])[)）]\s*")
STEP = re.compile(MARK_START + r"(\d{1,2})[.)）](?=\s)")
SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9`(\"'])|(?<=[。！？])")
LABEL = re.compile(r"^((?:[A-Z][\w/-]*)(?: [\w/-]+){0,3}|[\u4e00-\u9fff]{2,8})(\s*[(（][^)）]{0,80}[)）])?\s*(?::(?=\s)|：)\s*")
LIST_LINE = re.compile(r"^\s*(?:[-*•]|\d{1,2}[.)])\s+")
# A chunk that is code or tool output, kept as it is: a diff, indented lines, a shell prompt, test-runner lines
CODE_LINE = re.compile(r"^(?:\s{2,}\S|\t|[+@]|diff |\$ |> |\[(?:PASS|FAIL|OK|ERROR)\])")


def bold_label(t):
    """"Preconditions: …" → "**Preconditions:** …", so a labelled line reads as one."""
    m = LABEL.match(t)
    if not m or "`" in m.group(0) or "**" in t[:m.end()] or not t[m.end():].strip():
        return t
    return f"**{m.group(0).strip()}** {t[m.end():]}"


ORDINAL = re.compile(r"(?:^|(?<=\s))(First|Second|Third|Fourth|Fifth|Sixth|第一|第二|第三|第四|第五|第六)[,，:：]\s*")
ORDINALS = ["First", "Second", "Third", "Fourth", "Fifth", "Sixth"]
ORDINALS_ZH = ["第一", "第二", "第三", "第四", "第五", "第六"]


def masked(text):
    """The text with the inside of each inline `code` span blanked out (same length), so list markers, sentence ends
    and ordinals are looked for in prose only; positions found in it index the original text."""
    return re.sub(r"`[^`\n]*`", lambda m: "`" + "\x01" * (len(m.group(0)) - 2) + "`", text)


def sentences(text):
    """The sentences of a text, split outside inline code."""
    cuts = [m.end() for m in SENTENCE.finditer(masked(text))]
    return [text[a:b] for a, b in zip([0] + cuts, cuts + [len(text)])]


def fence_for(body):
    """A Markdown fence longer than any backtick run in the body."""
    return "`" * max(3, max((len(r) for r in re.findall(r"`+", body)), default=0) + 1)


def item(text, size=420):
    """One list item: a string when short; else blocks, with a First/Second/Third run as a nested list."""
    text = text.strip()
    marks, want = [], 0
    for m in ORDINAL.finditer(masked(text)):
        if want < 6 and m.group(1) in (ORDINALS[want], ORDINALS_ZH[want]):
            marks.append(m)
            want += 1
    if len(marks) >= 2:
        head = text[:marks[0].start()].strip()
        subs = [text[m.end():(marks[i + 1].start() if i + 1 < len(marks) else len(text))].strip() for i, m in enumerate(marks)]
        return (paragraphs(head, size) if head else []) + [("ol", [bold_label(x) for x in subs])]
    if len(text) <= size:
        return bold_label(text)
    return paragraphs(text, size)


def sequence(rx, text, first):
    """Matches of `rx` that number items in order from `first` (a, b, c… or 1, 2, 3…); [] below two."""
    out, want = [], first
    for m in rx.finditer(masked(text)):
        if m.group(1) == want:
            out.append(m)
            want = chr(ord(want) + 1) if want.isalpha() else str(int(want) + 1)
    return out if len(out) >= 2 else []


def paragraphs(text, size=420):
    """Sentences grouped into paragraphs of about `size` characters; a labelled sentence starts its own."""
    out, cur = [], ""
    for sent in (x.strip() for x in sentences(text) if x.strip()):
        if cur and (LABEL.match(sent) or len(cur) + len(sent) > size):
            out.append(cur)
            cur = ""
        cur = (cur + " " + sent).strip()
    if cur:
        out.append(cur)
    return [("p", bold_label(p)) for p in out]


def fold(text):
    """Whitespace runs folded to one space outside inline `code`, which keeps its spacing."""
    return "".join(p if p.startswith("`") else re.sub(r"\s+", " ", p) for p in re.split(r"(`[^`\n]*`)", str(text))).strip()


FENCE = re.compile(r"^\s*(`{3,}|~{3,})\s*([\w+-]*)\s*$")


def lines_to_blocks(lines):
    """Blocks for the lines of one blank-line-separated chunk: a chunk that is mostly code or tool output is a code
    block; otherwise list lines (with their indented continuation lines) are lists, and the other lines are
    paragraphs that keep their breaks."""
    if len(lines) > 1 and 2 * sum(bool(CODE_LINE.match(l)) for l in lines) >= len(lines):
        return [("code", "\n".join(lines), "diff" if all(re.match(r"^[-+ @]|^diff ", l) for l in lines) else "")]
    groups = []  # [kind, [entries]]; kind "list" holds item texts, "p" holds lines
    for line in lines:
        if LIST_LINE.match(line):
            if not groups or groups[-1][0] != "list":
                groups.append(["list", [], "ol" if re.match(r"^\s*\d", line) else "ul"])
            groups[-1][1].append(LIST_LINE.sub("", line).strip())
        elif line[:1].isspace() and groups and groups[-1][0] == "list":
            groups[-1][1][-1] += " " + line.strip()  # continuation of the item above
        else:
            if not groups or groups[-1][0] != "p":
                groups.append(["p", []])
            groups[-1][1].append(line.strip())
    blocks = []
    for g in groups:
        if g[0] == "list":
            blocks.append((g[2], [bold_label(x) for x in g[1]]))
        elif len(g[1]) == 1:
            blocks += paragraphs(g[1][0])
        else:
            blocks.append(("p", "\n".join(bold_label(x) for x in g[1])))
    return blocks


def structure(text):
    """Blocks for one field: fenced code kept whole, the auditor's own line breaks and list lines when the text has
    them, else lists from inline (a) (b) (c) or 1) 2) 3) sequences, and paragraphs of a few sentences with labels in
    bold."""
    text = str(text).strip()
    if "\n" in text:
        blocks, chunk, fence, code = [], [], None, []
        for line in text.splitlines() + [""]:
            m = FENCE.match(line)
            if fence is not None:
                if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not m.group(2):
                    blocks.append(("code", "\n".join(code), lang))
                    fence, code = None, []
                else:
                    code.append(line.rstrip())
                continue
            if m:
                if chunk:
                    blocks += lines_to_blocks(chunk)
                    chunk = []
                fence, lang = m.group(1), m.group(2)
            elif line.strip():
                chunk.append(line.rstrip())
            elif chunk:
                blocks += lines_to_blocks(chunk)
                chunk = []
        if fence is not None and code:  # an unclosed fence: keep what it held
            blocks.append(("code", "\n".join(code), lang))
        return blocks
    text = fold(text)
    for rx, first, kind in ((LETTER, "a", "ul"), (STEP, "1", "ol")):
        marks = sequence(rx, text, first)
        if not marks:
            continue
        blocks = paragraphs(text[:marks[0].start()]) if text[:marks[0].start()].strip() else []
        items = [text[m.end():(marks[i + 1].start() if i + 1 < len(marks) else len(text))].strip()
                 for i, m in enumerate(marks)]
        # Labelled sentences after the last item ("Result: …") are not part of it
        last = sentences(items[-1])
        tail = next((i for i, x in enumerate(last) if i and LABEL.match(x.strip())), None)
        if tail is not None:
            items[-1] = " ".join(last[:tail]).strip()
            rest = " ".join(last[tail:])
        else:
            rest = ""
        blocks.append((kind, [item(x) for x in items if x]))
        return blocks + (structure(rest) if rest else [])
    return paragraphs(text)


def md_list(part, indent=""):
    lines = []
    for i, x in enumerate(part[1], 1):
        mark = f"{i}. " if part[0] == "ol" else "- "
        pad = indent + " " * len(mark)
        if isinstance(x, str):
            lines.append(indent + mark + md_inline(x))
            continue
        first = True
        for b in x:
            if b[0] == "p":
                lines.append((indent + mark if first else "\n" + pad) + md_inline(b[1]))
            else:
                lines.append(("" if not first else indent + mark + "\n") + md_list(b, pad))
            first = False
    return "\n".join(lines)


def html_list(part):
    items = []
    for x in part[1]:
        if isinstance(x, str):
            items.append(f"<li>{html_inline(x)}</li>")
        else:
            items.append("<li>" + "".join(f"<p>{html_inline(b[1])}</p>" if b[0] == "p" else html_list(b) for b in x) + "</li>")
    return f"<{part[0]}>" + "".join(items) + f"</{part[0]}>"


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

    def section(self, label, text, code=None, lang="diff"):
        """A field of a Critical or High finding: its label as a heading over an indented body, with the text cut
        into paragraphs, labelled lines and lists (structure())."""
        parts = structure(text) if text and str(text).strip() else []
        if code and str(code).strip():
            parts.append(("code", str(code).rstrip("\n"), lang))
        if parts:
            self.blocks.append(("section", label, parts))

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
                fence = fence_for(b[1])
                out.append(f"{fence}{b[2]}\n{b[1]}\n{fence}")
            elif kind == "field":
                out.append(f"**{md_plain(b[1])}** — " + md_inline(b[2]).replace("\n", "  \n"))
            elif kind == "section":
                out.append(f"#### {md_plain(b[1])}")
                for part in b[2]:
                    if part[0] == "p":
                        out.append(md_inline(part[1]).replace("\n", "  \n"))
                    elif part[0] in ("ol", "ul"):
                        out.append(md_list(part))
                    elif part[0] == "code":
                        fence = fence_for(part[1])
                        out.append(f"{fence}{part[2]}\n{part[1]}\n{fence}")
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
            elif kind == "section":
                body = []
                for part in b[2]:
                    if part[0] == "p":
                        body.append(f"<p>{html_inline(part[1])}</p>")
                    elif part[0] in ("ol", "ul"):
                        body.append(html_list(part))
                    elif part[0] == "code":
                        lang = f' class="language-{html.escape(part[2])}"' if part[2] else ""
                        body.append(f"<pre><code{lang}>{html.escape(part[1])}</code></pre>")
                out.append(f'<div class="field"><h4>{html.escape(b[1])}</h4><div class="body">{"".join(body)}</div></div>')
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
    if str(f.get("verification") or "").strip():  # sec-fix records what still fails after an attempt
        return L["res_open_note"].format(note=str(f["verification"]).strip())
    return L["res_open"]


def auto_limitations(L, doc, findings, client, every=None):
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
    # An earlier decision that closed a finding this audit found again is shown, never applied silently: the previous
    # findings.json is read from the audited project, so its author can write such a decision
    earlier = [L["earlier_fp" if f.get("status") == "false-positive" else "earlier_ar"].format(
        id=f["id"], sev=f.get("severity", "?"), title=f.get("title", ""),
        who=f.get("acceptedBy") or "?", why=(f.get("acceptedReason") if f.get("status") == "accepted-risk"
                                            else f.get("verification")) or "?")
        + (L["earlier_now"].format(sev=f["foundAgainAs"].get("severity", "?"), title=f["foundAgainAs"].get("title", ""))
           if isinstance(f.get("foundAgainAs"), dict) else "")
        for f in (every if every is not None else findings) if f.get("foundAgain") and f.get("status") in ("false-positive", "accepted-risk")]
    if earlier:
        out.append(L["lim_earlier"].format(items="; ".join(earlier)))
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


SEV_TAGS = re.compile(r"\s*\[SEV-[a-z0-9-]+\]\s*")  # severity.md downgrade tags: for the checker, not the reader
SENT_END = re.compile(r"[.!?](?=\s+[A-Z0-9`*(\"'])|[。！？]")


def brief(text, limit=360):
    """The opening sentences of a text, at most about `limit` characters, on one line."""
    text = fold(text or "")
    if len(text) <= limit:
        return text
    cut = 0
    for m in SENT_END.finditer(text):
        if m.end() > limit:
            break
        cut = m.end()
    if cut:
        return text[:cut]
    return text[:limit].rsplit(" ", 1)[0].rstrip(",;:") + " …"


# ---------- the report ----------
def report(L, doc, rt, findings):
    proj, scope = doc.get("project") or {}, doc.get("scope") or {}
    cf = rt.get("findings") or {}
    shown = [f for f in findings if f.get("status") != "false-positive"]
    word = lambda f, k: (cf.get(f["id"]) or {}).get(k)  # noqa: E731
    d = Doc()
    d.h(1, L["title"].format(name=proj.get("name", "")))
    d.p(L["meta"].format(client=proj.get("client", ""), date=scope.get("date", ""),
                         commit=str(scope.get("commit", ""))[:12]), "meta")

    # 1. Summary
    d.h(2, L["h_summary"])
    if level_line(L, doc):
        d.p(level_line(L, doc))
    d.p(rt.get("summary", ""))
    rows = []
    for sev in ORDER:
        fs = [f for f in shown if f["severity"] == sev]
        rows.append([sev_cell(L, sev), len(fs), sum(f.get("status") == "fixed" for f in fs),
                     sum(f.get("status") == "accepted-risk" for f in fs), sum(f.get("status", "open") == "open" for f in fs),
                     sum(f.get("confidence") == "needs-verification" for f in fs)])
    d.table(L["count_cols"], rows)
    top = [f for f in shown if f["severity"] in ("P0", "P1") and f.get("status", "open") == "open"]
    if top:
        d.p(L["priority"])
        d.ul([f"**{f['id']}** {word(f, 'title') or f['title']}"
              + L["paren"].format(x=L["sev"][f["severity"]] + " · " + proof(L, f)) for f in top])

    # 2. Scope and limitations
    d.h(2, L["h_scope"])
    tools = ", ".join(t.get("name", "") for t in doc.get("tools") or []) or "—"
    c = L["colon"]
    d.ul([f"{L['scope_repo']}{c}" + ", ".join(f"`{p}`" for p in scope.get("paths") or []),
          f"{L['scope_commit']}{c}`{scope.get('commit', '')}`",
          (f"{L['scope_out']}{c}" + "; ".join(str(x) for x in scope.get("excluded") or [])) if scope.get("excluded") else "",
          L["scope_changes"].format(base=scope["changes"].get("base", "?"), head=scope["changes"].get("head", "?"),
                                    n=len(scope["changes"]["files"]) if isinstance(scope["changes"].get("files"), list) else 0)
          if isinstance(scope.get("changes"), dict) else "",
          *(rt.get("scope") or []),
          level_line(L, doc),
          coverage_line(L, doc),
          L["scope_method"].format(tools=tools),
          L["scope_trail"]])
    d.h(3, L["h_limits"])
    lim = auto_limitations(L, doc, shown, True, findings) + list(rt.get("limitations") or [])
    d.ul(lim) if lim else d.p(L["lim_none"])
    if rt.get("invariantTests"):
        d.h(3, L["h_invariants"])
        d.blocks_from(rt["invariantTests"])

    # 3. System overview
    d.h(2, L["h_overview"])
    d.p(rt.get("systemOverview", ""))

    # 4. Critical and High: in full
    d.h(2, L["h_high"])
    high = [f for f in shown if f["severity"] in ("P0", "P1")]
    nv = [f for f in high if f.get("confidence") == "needs-verification"]
    if nv:
        d.p(L["verify_intro"])
        checks = rt.get("verify") or {}
        d.table(L["verify_cols"], [[f["id"], word(f, "title") or f["title"], checks.get(f["id"], "")] for f in nv])
    for f in high:
        locs = f.get("location") or []
        d.open(f"finding {f['severity'].lower()}")
        d.h(3, f"{f['id']} — {word(f, 'title') or f['title']}", f["id"])
        d.table(L["f_cols"], [[sev_cell(L, f["severity"]), proof(L, f), L["status"].get(f.get("status", "open"), f.get("status")),
                               word(f, "category") or "", f"`{locs[0]}`" if locs else ""]])
        d.section(L["f_desc"], word(f, "description") or f.get("description"))
        if len(locs) > 1:
            d.section(L["f_other"], "\n".join(f"- `{x}`" for x in locs[1:]))
        d.section(L["f_impact"], word(f, "impact") or f.get("impact"))
        d.section(L["f_exploit"], word(f, "exploit") or f.get("exploit"))
        d.section(L["f_poc"], word(f, "poc") or f.get("poc"))
        d.section(L["f_rec"], word(f, "recommendation") or f.get("recommendation"), f.get("fixDiff"))
        d.section(L["f_why"], SEV_TAGS.sub(" ", str(word(f, "severityRationale") or f.get("severityRationale") or "")).strip())
        d.field(L["i_cvss"], f"`{f['cvss']}`" if f.get("cvss") else "")
        d.field(L["f_res"], resolution(L, f) + ((" " + L["f_notreval"]) if f.get("notRevalidated") else ""))
        d.close()
    if not high:
        d.p(L["none"])

    # 5. Medium: one short paragraph each
    d.h(2, L["h_medium"])
    medium = [f for f in shown if f["severity"] == "P2"]
    if medium:
        d.p(L["m_intro"])
    for f in medium:
        locs = f.get("location") or []
        head = " · ".join(x for x in [f"`{locs[0]}`" if locs else "", word(f, "category") or "",
                                      L["status"].get(f.get("status", "open"), f.get("status"))] if x)
        d.open("finding p2")
        d.h(3, f"{f['id']} — {word(f, 'title') or f['title']}", f["id"])
        d.p(head)
        d.p(word(f, "brief") or brief(word(f, "description") or f.get("description")))
        d.field(L["m_fix"], word(f, "recommendation") or brief(f.get("recommendation"), 240))
        if f.get("status") in ("fixed", "accepted-risk") or str(f.get("verification") or "").strip():
            d.field(L["f_res"], resolution(L, f))
        if f.get("notRevalidated"):
            d.p(L["f_notreval"])
        d.close()
    if not medium:
        d.p(L["none"])

    # 6. Low: one line each
    d.h(2, L["h_low"])
    low = [f for f in shown if f["severity"] == "P3"]
    d.table(L["h_cols"], [[f["id"], word(f, "title") or f["title"],
                           f"`{f['location'][0]}`" if f.get("location") else "",
                           word(f, "recommendation") or brief(f.get("recommendation"), 200),
                           L["status"].get(f.get("status", "open"), f.get("status"))
                           + (L["paren"].format(x=L["notreval_short"]) if f.get("notRevalidated") else "")]
                          for f in low], "hardening") if low else d.p(L["none"])
    cent = rt.get("centralization") or []
    if cent:
        d.h(3, L["h_central"])
        d.table(L["c_cols"], [[r.get("role", ""), r.get("power", ""), r.get("impact", ""), r.get("mitigation", "")]
                              for r in cent])

    d.h(2, L["h_levels"])
    d.table(L["level_cols"], [[sev_cell(L, sev), meaning] for sev, (name, meaning) in zip(ORDER, L["levels"])])
    d.h(2, L["h_disclaimer"])
    d.p(rt.get("disclaimer") or L["disclaimer"], "disclaimer")
    return d


# ---------- the audit trail ----------
def trail(L, doc, rt, tt, findings):
    proj, scope, tm = doc.get("project") or {}, doc.get("scope") or {}, doc.get("threatModel") or {}
    d = Doc()
    d.h(1, L["trail_title"].format(name=proj.get("name", "")))
    d.p(L["trail_note"], "note")
    counts = {s: sum(f["severity"] == s for f in findings if f.get("status", "open") == "open") for s in ORDER}
    verdict = rt.get("verdict") or (L["i_verdict_block"] if counts["P0"] + counts["P1"] else L["i_verdict_ok"])
    d.table(["", ""], [
        [L["i_rows"][0], ", ".join(f"`{p}`" for p in scope.get("paths") or [])
         + (L["paren"].format(x=L["i_excluded"] + L["colon"] + "; ".join(str(x) for x in scope.get("excluded")))
            if scope.get("excluded") else "")],
        [L["i_rows"][1], f"`{scope.get('commit', '')}`" + (L["paren"].format(x=scope["branch"]) if scope.get("branch") else "")],
        [L["i_rows"][2], scope.get("date", "")],
        [L["i_rows"][3], ", ".join(proj.get("domains") or []) + (" · " + ", ".join(proj["protocolTypes"]) if proj.get("protocolTypes") else "")],
        [L["i_rows"][4], " · ".join(f"{s} {counts[s]}" for s in ORDER) + " — " + verdict],
    ] + ([[L["i_level"], level_line(L, doc)]] if level_line(L, doc) else []))

    d.h(2, L["t_tools"])
    d.table(L["t_cols"], [[t.get("name", ""), t.get("version", ""), t.get("status", ""), t.get("rawResults", ""),
                           t.get("truePositives", ""), t.get("dismissedResults", ""), t.get("note", "")]
                          for t in doc.get("tools") or []])
    d.h(2, L["t_dismissed"])
    dis = doc.get("dismissed") or []
    d.table(L["d_cols"], [[x.get("summary") or x.get("claim", ""), f"`{x['location']}`" if x.get("location") else "", x.get("reason", "")]
                          for x in dis if isinstance(x, dict)]) if dis else d.p(L["none"])

    d.h(2, L["t_tm"])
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
    d.blocks_from(tt.get("threatModel"))

    d.h(2, L["t_app"])
    for i, sec in enumerate(tt.get("appendices") or [], 1):
        if not isinstance(sec, dict):
            continue
        d.h(3, f"4.{i} {sec.get('title', '')}")
        if sec.get("notApplicable"):
            d.p(L["not_applicable"].format(reason=sec["notApplicable"]))
        d.blocks_from(sec.get("blocks"))

    d.h(2, L["t_gaps"])
    gaps = [f for f in findings if f.get("category") == "NEW"]
    packs = tt.get("gaps") or {}
    d.table(L["gaps_cols"], [[f["id"], f["title"], packs.get(f["id"], "")] for f in gaps]) if gaps else d.p(L["none"])

    d.h(2, L["t_notes"])
    lim = auto_limitations(L, doc, findings, False) + list(tt.get("notes") or [])
    d.ul(lim) if lim else d.p(L["lim_none"])

    # What the report leaves out of each finding: the checklist item, how it was found and proven, why this level
    d.h(2, L["t_records"])
    for f in findings:
        meta = [f.get("category", ""), f.get("cwe", ""), f"{L['i_conf']} {f.get('confidence', '?')}",
                f"{L['i_source']} {f.get('source', '?')}"] + ([f"{L['i_pockind']} {f['pocKind']}"] if f.get("pocKind") else []) \
            + ([L["notreval_short"]] if f.get("notRevalidated") else []) \
            + ([L["status"].get(f["status"], f["status"])] if f.get("status") not in (None, "open") else [])
        d.h(3, f"{f['id']} [{f['severity']}] {f['title']}")
        d.field(L["i_meta"], " · ".join(x for x in meta if x))
        d.field(L["i_rationale"], f.get("severityRationale"))
        d.field(L["i_cvss"], f"`{f['cvss']}`" if f.get("cvss") else "")
        d.field(L["f_res"], f.get("verification") if f.get("status") == "false-positive" else "")
    return d


def page(template, lang, title, body):
    return (template.replace("{{LANG}}", lang).replace("{{TITLE}}", html.escape(title)).replace("{{BODY}}", body))


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "security-audit"
    doc = load(os.path.join(root, "findings.json"))
    text = load(os.path.join(root, "report-text.json"))
    rt, tt = text_parts(text)
    # A top-level "language" was the project-language fallback in the older shape; in the current one it sets the
    # report's language only
    legacy = isinstance(text, dict) and ("client" in text or "internal" in text)
    project_lang = (doc.get("project") or {}).get("language") or (text.get("language") if legacy else None) or "en"
    # The report may be asked for in another language (report-text "language", or "client.language" in the older
    # shape); the audit trail stays in the project language
    # Only a language with labels is used, for the labels and the HTML lang attribute alike
    project_lang = project_lang if project_lang in L10N else "en"
    lang = rt.get("language") if rt.get("language") in L10N else project_lang
    L, LT = L10N[lang], L10N[project_lang]
    findings = sorted(doc.get("findings") or [], key=sort_key)
    ids = {f.get("id") for f in findings}

    problems = []
    for where, part in (("findings", rt), ("verify", rt), ("gaps", tt)):
        key = where
        for fid in (part.get(key) or {}):
            if fid not in ids:
                problems.append(f"report-text.json {key} names {fid}, which is not a finding")
    cf = rt.get("findings") or {}
    for f in findings:
        if f.get("status") == "false-positive" or f.get("severity") not in ("P0", "P1", "P2"):
            continue
        cat = (cf.get(f["id"]) or {}).get("category") if isinstance(cf.get(f["id"]), dict) else None
        if not isinstance(cat, str) or not cat.strip():
            problems.append(f"{f['id']}: findings.{f['id']}.category is missing (the kind of issue in plain words)")
        elif re.fullmatch(r"NEW|[A-Z][A-Z0-9]{0,5}-\d{2,3}", cat.strip()):
            problems.append(f"{f['id']}: findings.{f['id']}.category is {cat.strip()!r}; give the kind of issue in plain words")
    if problems:
        for p in problems:
            print(p)
        fail(f"{len(problems)} problems; nothing written")

    tpl_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "templates", "report.html")
    with open(tpl_path) as fh:
        template = fh.read()
    name = (doc.get("project") or {}).get("name", "")
    d = report(L, doc, rt, findings)
    outputs = {"report.md": strip_tags(d.markdown()),
               "report.html": page(template, lang if lang != "zh" else "zh-CN", L["title"].format(name=name), d.html()),
               TRAIL: strip_tags(trail(LT, doc, rt, tt, findings).markdown())}
    try:
        for rel in outputs:  # check every path first, so a refusal leaves no half-written set
            check_output(os.path.join(root, rel), root)
        for rel, text in outputs.items():
            with open_output(os.path.join(root, rel), root) as fh:
                fh.write(text)
    except UnsafeOutput as e:
        fail(str(e))
    # Reports from before the single report are left as they were (a summary client report may have been chosen to
    # limit what a client sees); they are no longer updated, so say so
    old = [n for n in ("report-client.md", "report-client.html", "report-internal.md", "report-internal.html")
           if os.path.exists(os.path.join(root, n))]
    if old:
        print(f"note: {', '.join(old)} from an earlier render are left in place and are not updated; report.md holds "
              "every finding in full. Check with the user what may be shared before sending it, then remove the old files.")
    print(f"wrote {os.path.join(root, 'report.md')}, report.html and {TRAIL}")


if __name__ == "__main__":
    main()
