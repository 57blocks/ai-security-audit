# Knowledge pack format

All knowledge packs live in `src/skills/<name>/`; `scripts/build.mjs` generates the Claude Code / Codex / Cursor packages from them.

## Directory

```
src/skills/<name>/
├── SKILL.md          # for the AI: entry point + checklist index (required)
├── README.md         # for humans: coverage, sources, tools, limitations (required)
├── refs/items-*.md   # the checklist items, one `### ID` heading each (required)
└── refs/*.md         # optional: longer sub-pages (frameworks, protocol types, cases), linked from SKILL.md by relative path
```

## SKILL.md frontmatter

```yaml
---
name: sec-web3-evm                 # globally unique, prefix sec-
description: >-                    # decides when the AI loads it. State clearly which code/scenarios trigger it, ≤ 400 characters
  ...
globs: ["**/*.sol", "foundry.toml"]   # used by Cursor for auto-attach; optional. Brace patterns are expanded at build time.
                                      # Only use globs that identify this ecosystem; omit them when a file pattern is shared (e.g. Cargo.toml)
user-invocable: false              # false for knowledge packs; true for command skills
---
```

## SKILL.md body structure

1. **Scope**: one sentence.
2. **Read first**: other packs to load at the same time (e.g. `sec-web3-common`).
3. **Checklist**: an index in `SKILL.md` (item ID, title and default level, grouped by file); the items themselves live in `refs/items-*.md`, one `### ID` subsection each, in a fixed format:

```markdown
### EVM-07 Unprotected initializer · default P0
- **What to look for**: an upgradeable contract's `initialize` lacks the `initializer` modifier, or the implementation contract's constructor does not call `_disableInitializers()`.
- **How to confirm**: can any address call `initialize` and become owner?
- **False positives**: initialized in the same transaction in the deployment script, and initializers disabled on the implementation contract.
- **Fix**:
  ```solidity
  constructor() { _disableInitializers(); }
  function initialize(address owner) external initializer { ... }
  ```
- **Source**: pashov/skills@eacfc09b solidity-auditor; OpenZeppelin docs
```

Rules:
- ID prefixes: `WEB-` `W3-` (cross-chain) `EVM-` `SOR-` (Soroban) `SOL-` (Solana) `MOV-` `TON-` `AI-` `MOB-` `WAL-`; numbers are consecutive within a pack and never change after release.
- The **default level** follows `src/skills/sec-core/severity.md`; it may be adjusted for context during an audit, but the reason must be stated.
- Every item must have a **Fix**, with a minimal code example where possible.
- Every item must have a **Source**: `repo@short-commit file or section`, or a standard name (OWASP ASVS 5.0 V8.2, etc.).
- **Rewrite, do not copy**: restate the key points in your own words; do not paste large chunks of upstream text.
- Sources that must not be rewritten into this repo: unlicensed repos (slowmist Sui/Aptos/TON/Knowledge-Base, softstack) may only appear as "Further reading" links; CC-BY-SA sources (trailofbits/skills, OWASP MASTG), if rewritten, must go in a separate `refs/*.ccbysa.md` file whose header declares CC-BY-SA-4.0 and the attribution.
4. **Self-check flow** (optional): the check order specific to the domain.
5. **Further reading**: a list of links.

## README.md structure

```markdown
# sec-xxx
Coverage / what is not covered
## Upstream sources
| Source | commit | License | Parts used |
## Required audit tools
## Known limitations
```

Keep the SKILL.md body within ~600 lines; split anything longer into `refs/`.
