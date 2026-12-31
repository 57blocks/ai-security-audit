#!/usr/bin/env sh
# Installs the security plugin into a project's .cursor/ directory (Cursor uses project-level rules and commands).
# Usage: sh scripts/install-cursor.sh /path/to/project
set -eu
SRC="$(cd "$(dirname "$0")/.." && pwd)/dist/cursor/.cursor"
DEST="${1:?usage: install-cursor.sh /path/to/project}/.cursor"
[ -d "$SRC" ] || { echo "$SRC not found; run npm run build first"; exit 1; }
MANIFEST="$DEST/57blocks-security/.installed"

# The project may be an untrusted clone: a symlinked .cursor directory or install file would make the copies and
# removals below act outside the project, so refuse to follow any
for d in "$DEST" "$DEST/rules" "$DEST/commands" "$DEST/57blocks-security"; do
  if [ -L "$d" ]; then
    echo "$d is a symlink; refusing to install through it. Remove it and re-run."
    exit 1
  fi
done
mkdir -p "$DEST/rules" "$DEST/commands"
for f in "$SRC"/rules/*.mdc "$SRC"/commands/*.md; do
  rel="${f#"$SRC"/}"
  if [ -L "$DEST/$rel" ]; then
    echo "$DEST/$rel is a symlink; refusing to write through it. Remove it and re-run."
    exit 1
  fi
done

# Check for collisions before changing anything: a file with the same name that the previous install did not
# record belongs to the project and must not be overwritten
for f in "$SRC"/rules/*.mdc "$SRC"/commands/*.md; do
  rel="${f#"$SRC"/}"
  if [ -e "$DEST/$rel" ] && ! { [ -f "$MANIFEST" ] && grep -qxF "$rel" "$MANIFEST"; }; then
    echo "$DEST/$rel already exists and was not installed by this plugin; rename or remove it, then re-run."
    exit 1
  fi
done

# Remove only the rule and command files the previous install recorded, so project-owned files are never touched
if [ -f "$MANIFEST" ]; then
  while IFS= read -r f; do
    # The manifest comes from the project and may be planted: accept only a file name directly under rules/ or
    # commands/ (in case patterns * also matches / and ..)
    case "$f" in rules/sec-*.mdc|commands/sec-*.md) ;; *) continue ;; esac
    case "${f#*/}" in */*) continue ;; esac
    rm -f "$DEST/$f"
  done < "$MANIFEST"
fi

rm -rf "$DEST/57blocks-security"
cp -R "$SRC/57blocks-security" "$DEST/57blocks-security"
: > "$MANIFEST"
for f in "$SRC"/rules/*.mdc "$SRC"/commands/*.md; do
  rel="${f#"$SRC"/}"
  cp "$f" "$DEST/$rel"
  echo "$rel" >> "$MANIFEST"
done
echo "Installed to $DEST (rules / commands / 57blocks-security). Run /sec-init in Cursor to finish project setup."
