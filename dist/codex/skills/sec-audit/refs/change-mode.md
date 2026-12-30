# Change audit (`--changes <base>..<head>` or `--changes <file.patch>`)

Used when the audit is about a change: a pull request, a branch, a commit range or a release diff, and not only the code as a whole. Turn it on when the user gives `--changes`, names a PR, branch or range, or the brief or scope document says the review covers a change. A change audit still covers the scope like any audit; what changes is the order and the depth: the changed code is read first and in full, and the unchanged code is read for what the change does to it.

Why: in a benchmark of a 12,000-line program where the reviewed change touched 37 files, two runs reviewed the whole program evenly and both missed the High finding, which sat in a function the change had rewritten.

## 1. Map the change
Map the change right after the inventory, before the scan level is chosen (sec-audit Step 0.5): at focused level every shard that holds a changed file is a key shard. Rerun `coverage.py inventory --level focused --focus <the risk-ranked key shards> <every shard with a changed file>` (`--focus` replaces the risk ranking, so name both), so no changed file is left to tracing.

1. `git diff --stat <base>..<head> -- <scope paths>` and `git diff -U0 <base>..<head>`: the changed files and hunks. When the checkout has no history (a shallow or exported copy), take them from a patch file (`--changes pr.patch`, as `git diff` or `git format-patch` writes it); the code at the head is the checkout. A range that is not in the checkout and no patch is a stop: ask, or say in Limitations that the change could not be mapped and continue as an ordinary audit.
2. For each hunk, write one line in the change map: file and line range, the function or handler it sits in, what it changes in one phrase (new instruction, new account type, new optional account, changed check, changed formula, new state field, removed code).
3. List what the change adds to the system's vocabulary: new account or record types, new enum variants or versions, new optional inputs, new roles, new external calls. Each one is a question for unchanged code: does every old reader, loader, match and check handle it?
4. Record `scope.changes` in findings.json: `{"base": "<sha>", "head": "<sha>", "files": [...]}` (for a patch file, its name as `base` and the checkout commit as `head`).

## 2. Read the changed code first
- Give every changed function to the perspective that owns its read group, marked **read in full first**, with its hunks. A changed file is never covered by tracing alone.
- For each changed function, the owning perspective also reads every caller and every callee one level out, and states for each: what the caller assumed before the change and whether it still holds.
- For each new type, variant, version or optional input from §1.3, search the unchanged code for every place that reads, loads, matches or branches on that family (`grep` the type name, the discriminator, the version constant, the optional account's name) and check each one handles the new case. Version loaders that fall through to the newest type, `else` branches, catch-all match arms and code keyed on whether an optional input is present are where a change breaks old code.
- Removed code: what protected the removed check or state, and does anything still rely on it?

## 3. Then the rest of the scope
The unchanged code gets the ordinary review, with its entry points traced; at focused level it may be read only along those traces. Its findings are reported like any other; say in `description` when a finding predates the change.

## 4. Record it
- Audit-trail appendix `change-map` (required when `scope.changes` is set): one row per hunk: file and lines, function, what changed, perspective that read it, callers and callees checked, new-case readers checked (from §2), outcome (finding SEC-xxx, held, or why not checked).
- The report's Scope names the range and the number of changed files; render_report.py writes that line from `scope.changes`.
