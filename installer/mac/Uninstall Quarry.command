#!/bin/bash
# Removes Quarry from Claude and deletes ~/Quarry (including your worksheets and any papers you added).
DEST="$HOME/Quarry"
echo "This removes Quarry from Claude and deletes $DEST, including your worksheets."
read -r -p "Type yes to continue: " ans
[ "$ans" = "yes" ] || { echo "Nothing was changed."; exit 0; }
[ -x "$DEST/python/bin/python3" ] && "$DEST/python/bin/python3" "$DEST/installer/register_claude.py" --remove
command -v claude >/dev/null 2>&1 && claude mcp remove quarry --scope user >/dev/null 2>&1
rm -rf "$HOME/Applications/Add papers to Quarry.app" "$HOME/Applications/Quarry worksheets.app" "$HOME/Applications/Update Quarry.app"
cd "$HOME" && rm -rf "$DEST"
echo "Quarry was removed. Restart Claude Desktop."
read -r -p "Press Return to close this window. " _ || true
