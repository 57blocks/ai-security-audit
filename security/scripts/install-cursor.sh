#!/usr/bin/env sh
# Installs the security plugin into a project's .cursor/ directory (Cursor uses project-level rules and commands).
# Usage: sh security/scripts/install-cursor.sh /path/to/project
set -eu
SRC="$(cd "$(dirname "$0")/.." && pwd)/dist/cursor/.cursor"
DEST="${1:?usage: install-cursor.sh /path/to/project}/.cursor"
[ -d "$SRC" ] || { echo "$SRC not found; run npm run build in security/ first"; exit 1; }
MANIFEST="$DEST/57blocks-security/.installed"
mkdir -p "$DEST/rules" "$DEST/commands"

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
    case "$f" in rules/sec-*.mdc|commands/sec-*.md) rm -f "$DEST/$f" ;; esac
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
