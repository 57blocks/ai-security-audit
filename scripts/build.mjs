#!/usr/bin/env node
// Builds install packages for three platforms from src/skills: dist/claude-code, dist/codex, dist/cursor.
// Usage: node scripts/build.mjs   (from the repository root)
// Validates first: every skill has SKILL.md + README.md, name matches the directory, all relative links resolve.

import { readFileSync, writeFileSync, mkdirSync, rmSync, readdirSync, statSync, existsSync, cpSync } from "node:fs";
import { join, dirname, relative, resolve, posix } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const SRC = join(ROOT, "src", "skills");
const DIST = join(ROOT, "dist");
const pkg = JSON.parse(readFileSync(join(ROOT, "package.json"), "utf8"));

const PLUGIN = {
  name: "security",
  version: pkg.version,
  description: "57blocks security plugin: security baseline and self-check while coding, pre-delivery full-project audit with P0–P3 reports (web2 / web3 / AI / mobile)",
  author: { name: "57Blocks" },
  homepage: "https://github.com/57blocks/ai-security-audit",
  repository: "https://github.com/57blocks/ai-security-audit",
  license: "Apache-2.0",
  keywords: ["security", "audit", "web3", "smart-contract", "owasp", "ai-security", "claude-code", "codex", "cursor"],
};

// ---------- frontmatter ----------

function parseFrontmatter(text, file) {
  text = text.replace(/\r\n/g, "\n");
  const m = text.match(/^---\n([\s\S]*?)\n---\n?/);
  if (!m) throw new Error(`${file}: missing frontmatter`);
  const data = {};
  const lines = m[1].split("\n");
  for (let i = 0; i < lines.length; i++) {
    const kv = lines[i].match(/^([A-Za-z][\w-]*):\s*(.*)$/);
    if (!kv) continue;
    const [, key, raw] = kv;
    if (raw === ">-" || raw === ">" || raw === "|") {
      // A block scalar runs until the next unindented line; blank lines inside it are kept
      const block = [];
      while (i + 1 < lines.length && (/^\s+\S/.test(lines[i + 1]) || lines[i + 1].trim() === "")) block.push(lines[++i].trim());
      while (block.length && block[block.length - 1] === "") block.pop();
      data[key] = raw === "|"
        ? block.join("\n")
        : block.join("\n").split(/\n{2,}/).map((p) => p.replace(/\n/g, " ")).join("\n");
    } else if (raw.startsWith("[")) {
      data[key] = JSON.parse(raw.replace(/'/g, '"'));
    } else if (raw === "true" || raw === "false") {
      data[key] = raw === "true";
    } else {
      data[key] = raw.replace(/^["']|["']$/g, "");
    }
  }
  return { data, body: text.slice(m[0].length) };
}

function frontmatter(obj) {
  const out = ["---"];
  for (const [k, v] of Object.entries(obj)) {
    if (v === undefined) continue;
    out.push(`${k}: ${typeof v === "string" ? JSON.stringify(v) : JSON.stringify(v)}`);
  }
  out.push("---", "");
  return out.join("\n");
}

// ---------- load & validate ----------

function walk(dir) {
  return readdirSync(dir).flatMap((n) => {
    const p = join(dir, n);
    return statSync(p).isDirectory() ? walk(p) : [p];
  });
}

const errors = [];
const skills = readdirSync(SRC)
  .filter((n) => statSync(join(SRC, n)).isDirectory())
  .sort()
  .map((dirName) => {
    const dir = join(SRC, dirName);
    const skillPath = join(dir, "SKILL.md");
    if (!existsSync(skillPath)) { errors.push(`${dirName}: missing SKILL.md`); return null; }
    if (!existsSync(join(dir, "README.md"))) errors.push(`${dirName}: missing README.md`);
    const { data, body } = parseFrontmatter(readFileSync(skillPath, "utf8"), skillPath);
    if (data.name !== dirName) errors.push(`${dirName}: frontmatter name "${data.name}" does not match the directory name`);
    if (!data.description) errors.push(`${dirName}: missing description`);
    else if (data.description.length > 1024) errors.push(`${dirName}: description exceeds 1024 characters`);
    return { dirName, dir, data, body };
  })
  .filter(Boolean);

// Relative link check: markdown links and ../sec-*/ style paths must all resolve
const LINK_RE = /\]\((?!https?:|mailto:|#)([^)\s#]+)(#[^)]*)?\)/g;
for (const s of skills) {
  for (const file of walk(s.dir).filter((f) => f.endsWith(".md"))) {
    const text = readFileSync(file, "utf8");
    for (const [, target] of text.matchAll(LINK_RE)) {
      if (target.includes("<") || target.includes("{")) continue;
      if (!existsSync(resolve(dirname(file), target))) {
        errors.push(`${relative(ROOT, file)}: link target does not exist → ${target}`);
      }
    }
  }
}

// sec-code cards cite knowledge-pack item IDs (WEB-02, NODE-05, W3-22…); every cited ID must exist as a `### ID`
// heading in a pack, so the coding cards cannot drift from the review checklists. Packs are only read here.
{
  const headingIds = new Set();
  for (const s of skills.filter((x) => x.dirName !== "sec-code")) {
    for (const file of walk(s.dir).filter((f) => f.endsWith(".md"))) {
      for (const [, id] of readFileSync(file, "utf8").matchAll(/^### ([A-Z][A-Z0-9]*-\d+)\b/gm)) headingIds.add(id);
    }
  }
  const prefixes = new Set([...headingIds].map((id) => id.replace(/-\d+$/, "")));
  for (const p of ["EIP", "ERC", "SEP"]) prefixes.delete(p); // standards, not checklist items
  const code = skills.find((x) => x.dirName === "sec-code");
  const init = skills.find((x) => x.dirName === "sec-init");
  const ruleFiles = init ? walk(join(init.dir, "rules")).filter((f) => f.endsWith(".md")) : [];
  for (const file of [...(code ? walk(code.dir).filter((f) => f.endsWith(".md")) : []), ...ruleFiles]) {
    for (const [id, prefix] of readFileSync(file, "utf8").matchAll(/\b([A-Z][A-Z0-9]*)-\d+\b/g)) {
      if (prefixes.has(prefix) && !headingIds.has(id)) {
        errors.push(`${relative(ROOT, file)}: cites ${id}, which no knowledge pack defines`);
      }
    }
  }
  // Trigger tables (sec-init/rules) point to card requirements as `web3/accounting#7`; the card must exist and have a
  // numbered requirement 7. Each table stays short (≈1,000 tokens at 4 characters per token), since Codex loads every
  // detected domain's table into AGENTS.md on every turn.
  // Only the card's `## Requirements` list counts: other numbered lists (negative tests, templates) are not requirements
  const requirementsOf = (cardFile) =>
    readFileSync(cardFile, "utf8").match(/^## Requirements\n([\s\S]*?)(?=^## |(?![\s\S]))/m)?.[1] ?? "";
  for (const file of ruleFiles) {
    const text = readFileSync(file, "utf8");
    for (const [ref, card, n] of text.matchAll(/\b((?:web|web3|evm)\/[a-z0-9-]+)#(\d+)\b/g)) {
      const cardFile = code && join(code.dir, "refs", `${card}.md`);
      if (!cardFile || !existsSync(cardFile)) {
        errors.push(`${relative(ROOT, file)}: ${ref} points to a card that does not exist`);
      } else if (!new RegExp(`^${n}\\. `, "m").test(requirementsOf(cardFile))) {
        errors.push(`${relative(ROOT, file)}: ${ref} points to requirement ${n}, which the Requirements list of ${card}.md does not have`);
      }
    }
    const body = text.replace(/^---\n[\s\S]*?\n---\n/, "");
    if (body.length / 4 > 1000) {
      errors.push(`${relative(ROOT, file)}: about ${Math.round(body.length / 4)} tokens; keep a trigger table under 1,000`);
    }
  }
}

// Platform blocks: text that holds on one platform only sits between `<!-- platform:codex -->` (or a comma list such as
// `platform:claude-code,cursor`) and `<!-- /platform -->`, each marker on its own line. The build keeps the block's lines
// for the listed platforms and drops them for the others; the marker lines never reach dist. Blocks do not nest.
const PLATFORMS = ["claude-code", "codex", "cursor"];
const OPEN_RE = /^<!-- platform:([a-z,-]+) -->$/;
const CLOSE_RE = /^<!-- \/platform -->$/;
function forPlatform(text, platform, file = "") {
  const out = [];
  let keep = true, open = null;
  text.split("\n").forEach((line, i) => {
    const o = line.trim().match(OPEN_RE);
    if (o) {
      if (open) throw new Error(`${file}:${i + 1}: platform block opened inside another (line ${open})`);
      const names = o[1].split(",");
      const bad = names.filter((n) => !PLATFORMS.includes(n));
      if (bad.length) throw new Error(`${file}:${i + 1}: unknown platform ${bad.join(", ")}`);
      open = i + 1; keep = names.includes(platform);
      return;
    }
    if (CLOSE_RE.test(line.trim())) {
      if (!open) throw new Error(`${file}:${i + 1}: platform block closed without an opening marker`);
      open = null; keep = true;
      return;
    }
    if (keep) out.push(line);
  });
  if (open) throw new Error(`${file}:${open}: platform block is not closed`);
  return out.join("\n");
}
for (const s of skills) {
  for (const file of walk(s.dir).filter((f) => f.endsWith(".md"))) {
    try { forPlatform(readFileSync(file, "utf8"), "codex", relative(ROOT, file)); } catch (e) { errors.push(e.message); }
  }
}

if (errors.length) {
  console.error("Build failed:\n  " + errors.join("\n  "));
  process.exit(1);
}

// ---------- emit ----------

rmSync(DIST, { recursive: true, force: true });

function writeFile(path, content) {
  mkdirSync(dirname(path), { recursive: true });
  writeFileSync(path, content);
}

// Copies a skill and resolves platform blocks in every Markdown file of the copy
function applyPlatformTree(destDir, platform) {
  for (const f of walk(destDir).filter((x) => x.endsWith(".md"))) {
    const text = readFileSync(f, "utf8");
    const out = forPlatform(text, platform, f);
    if (out !== text) writeFileSync(f, out);
  }
}

function copySkillTree(s, destDir, skillMd, platform) {
  cpSync(s.dir, destDir, { recursive: true });
  writeFile(join(destDir, "SKILL.md"), forPlatform(skillMd, platform));
  applyPlatformTree(destDir, platform);
}

// Claude Code: plugin = .claude-plugin/plugin.json + skills/<name>/SKILL.md
// Command skills (user-invocable: true) are invoked as /security:<name>
{
  const out = join(DIST, "claude-code");
  writeFile(join(out, ".claude-plugin", "plugin.json"),
    JSON.stringify({ ...PLUGIN, skills: "./skills" }, null, 2) + "\n");
  for (const s of skills) {
    const fm = { name: s.data.name, description: s.data.description };
    if (s.data["user-invocable"] === false) fm["user-invocable"] = false;
    copySkillTree(s, join(out, "skills", s.dirName), frontmatter(fm) + s.body, "claude-code");
  }
}

// Codex: plugin = .codex-plugin/plugin.json + skills/<name>/SKILL.md (keeps only name/description)
{
  const out = join(DIST, "codex");
  writeFile(join(out, ".codex-plugin", "plugin.json"), JSON.stringify({
    ...PLUGIN,
    skills: "./skills/",
    interface: {
      displayName: "57blocks Security",
      shortDescription: "Secure coding baseline + pre-delivery audit",
      longDescription: PLUGIN.description,
      developerName: "57Blocks",
      category: "Coding",
      capabilities: ["Read", "Write"],
      websiteURL: PLUGIN.homepage,
    },
  }, null, 2) + "\n");
  for (const s of skills) {
    copySkillTree(s, join(out, "skills", s.dirName),
      frontmatter({ name: s.data.name, description: s.data.description }) + s.body, "codex");
  }
}

// Cursor's globs field is a comma-separated list, so brace patterns ("*.{ts,tsx}") must be expanded first
function expandBraces(glob) {
  const m = glob.match(/\{([^{}]*)\}/);
  if (!m) return [glob];
  return m[1].split(",").flatMap((alt) => expandBraces(glob.slice(0, m.index) + alt + glob.slice(m.index + m[0].length)));
}

// Cursor: copied into the project's .cursor/ directory (scripts/install-cursor.sh)
//   .cursor/57blocks-security/<name>/   full skill directory (refs, templates, etc.)
//   .cursor/rules/<name>.mdc            knowledge skill → rule (auto-attached via globs, sec-core always on)
//   .cursor/commands/<name>.md          command skill → slash command
{
  const out = join(DIST, "cursor", ".cursor");
  const CURSOR_DIR = ".cursor/57blocks-security";
  const toCursorPaths = (s, body) =>
    body
      .replace(/\]\((?!https?:|mailto:|#|\.\.\/)([^)\s]+)\)/g, (_, p) => `](${CURSOR_DIR}/${posix.join(s.dirName, p)})`)
      .replace(/\.\.\/(sec-[^/\s)`]+)\//g, `${CURSOR_DIR}/$1/`);
  for (const s of skills) {
    cpSync(s.dir, join(out, "57blocks-security", s.dirName), { recursive: true });
    applyPlatformTree(join(out, "57blocks-security", s.dirName), "cursor");
    const body = toCursorPaths(s, forPlatform(s.body, "cursor"));
    if (s.data["user-invocable"]) {
      writeFile(join(out, "commands", `${s.dirName}.md`), body);
    } else {
      writeFile(join(out, "rules", `${s.dirName}.mdc`), frontmatter({
        description: s.data.description,
        globs: s.data.globs ? s.data.globs.flatMap(expandBraces).join(",") : undefined,
        alwaysApply: s.data.alwaysApply === true,
      }) + body);
    }
  }
}

const counts = skills.reduce((a, s) => (a[s.data["user-invocable"] ? "commands" : "knowledge"]++, a), { commands: 0, knowledge: 0 });
console.log(`security@${PLUGIN.version}: ${counts.knowledge} knowledge packs, ${counts.commands} commands → dist/{claude-code,codex,cursor}`);
