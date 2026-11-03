# 57blocks Skills

Internal collection of AI coding skills and plugins at 57blocks. This repository is also the plugin marketplace for Claude Code and Codex; Cursor uses an install script.

## Plugins

| Plugin | Description | Docs |
|---|---|---|
| `security` | Security baseline and self-check while coding; full-project audit with P0–P3 reports before delivery (web, web3, AI, mobile) | [security/README.md](security/README.md) |

## Installation

This repository is private. You need read access to `57blocks/skills` on GitHub (SSH key or `gh auth login`).

### Claude Code
```bash
claude plugin marketplace add 57blocks/skills
```
```bash
claude plugin install security@57blocks
```
Update with `claude plugin marketplace update 57blocks`.

### Codex
```bash
git clone git@github.com:57blocks/skills.git ~/57blocks-skills
```
Add to `~/.codex/config.toml`:
```toml
[marketplaces.57blocks]
source_type = "local"
source = "/Users/<you>/57blocks-skills"
```
```bash
codex plugin add security@57blocks
```
Update with `git -C ~/57blocks-skills pull`.

### Cursor
```bash
git clone git@github.com:57blocks/skills.git ~/57blocks-skills
```
```bash
sh ~/57blocks-skills/security/scripts/install-cursor.sh /path/to/your/project
```
Update with `git pull`, then run the install script again.

## Repository layout
```text
skills/
├── .claude-plugin/marketplace.json   # Claude Code marketplace
├── .agents/plugins/marketplace.json  # Codex marketplace
└── <plugin>/                         # one directory per plugin, each with its own README
```

## Adding a plugin
1. Create `<plugin>/` with `README.md`, `src/`, a build script and `dist/`.
2. Every skill directory needs `SKILL.md` (for the AI) and `README.md` (for people).
3. Register the plugin in both marketplace.json files and in the table above.
4. Everything in this repository is written in English (code, comments, skills, docs). A plugin README may add translated copies such as `README.zh-CN.md`.
