#!/usr/bin/env sh
# Installs the security plugin into a project's .cursor/ directory (Cursor uses project-level rules and commands).
# Usage: sh security/scripts/install-cursor.sh /path/to/project
set -eu
SRC="$(cd "$(dirname "$0")/.." && pwd)/dist/cursor/.cursor"
DEST="${1:?usage: install-cursor.sh /path/to/project}/.cursor"
[ -d "$SRC" ] || { echo "$SRC not found; run npm run build in security/ first"; exit 1; }
mkdir -p "$DEST/rules" "$DEST/commands"
# Remove only what this plugin installed before, so rules of renamed or removed skills do not linger
rm -rf "$DEST/57blocks-security"
rm -f "$DEST"/rules/sec-*.mdc "$DEST"/commands/sec-*.md
cp -R "$SRC/57blocks-security" "$DEST/57blocks-security"
cp "$SRC"/rules/sec-*.mdc "$DEST/rules/"
cp "$SRC"/commands/sec-*.md "$DEST/commands/"
echo "Installed to $DEST (rules / commands / 57blocks-security). Run /sec-init in Cursor to finish project setup."
