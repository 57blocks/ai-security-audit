<!-- engineering-guide:start -->
## Engineering guide
- Before writing or changing code, read the surrounding module and follow its naming, file layout and error style.
- Keep functions short and single-purpose; extract a helper when the same logic appears twice.
- Name things after what they mean in the domain, not after their type; avoid abbreviations except well-known ones.
- Prefer early returns over deep nesting; keep the happy path at the left margin.
- Write tests for new behaviour next to the existing tests, using the project's runner and helpers.
- Keep commits focused: one logical change per commit, with a message that says why.
- Do not leave commented-out code, debug prints or TODOs without an owner.
- Before ending each task, re-read the diff for naming, dead code and missing tests, and tidy what you find.
- Document public functions and non-obvious decisions in a short comment; do not narrate what the code does.
- Keep dependencies minimal; prefer the standard library and what the project already uses.
<!-- engineering-guide:end -->
