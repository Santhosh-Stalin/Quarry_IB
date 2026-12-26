#!/bin/bash
# Quarry installer for macOS. Double-click this file (or run it in Terminal).
# Copies Quarry to ~/Quarry, builds a private Python environment, and adds Quarry to Claude.
# Everything stays on this Mac: Quarry runs locally, nothing is hosted or uploaded.

cd "$(dirname "$0")" || exit 1
SRC="$(pwd)"
DEST="$HOME/Quarry"

say() { printf '\n%s\n' "$1"; }
fail() { printf '\nQuarry was not installed: %s\n\n' "$1"; read -r -p "Press Return to close this window. " _; exit 1; }

say "IB Question Quarry: installing to $DEST"

[ -d "$SRC/server" ] || fail "this file must stay next to the 'server' folder it came with. Unzip the download fully, then open install.command from inside the unzipped folder."

# 1. find a Python 3.10 or newer (not /usr/bin/python3: that one is a stub that opens an installer prompt)
PY=""
for c in /opt/homebrew/bin/python3 /usr/local/bin/python3 \
         /Library/Frameworks/Python.framework/Versions/3.13/bin/python3 \
         /Library/Frameworks/Python.framework/Versions/3.12/bin/python3 \
         /Library/Frameworks/Python.framework/Versions/3.11/bin/python3 \
         /Library/Frameworks/Python.framework/Versions/3.10/bin/python3 \
         "$(command -v python3.13)" "$(command -v python3.12)" "$(command -v python3.11)" "$(command -v python3.10)"; do
  [ -n "$c" ] && [ -x "$c" ] || continue
  if "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then PY="$c"; break; fi
done
if [ -z "$PY" ]; then
  open "https://www.python.org/downloads/macos/" 2>/dev/null
  fail "Quarry needs Python 3.10 or newer, and none was found. A download page just opened: install the macOS installer from it, then open install.command again."
fi
say "Using Python: $("$PY" --version) at $PY"

# 2. copy Quarry (your worksheets, progress and imported papers are never overwritten)
mkdir -p "$DEST" || fail "could not create $DEST"
for d in server taxonomy pipeline .claude; do
  [ -d "$SRC/$d" ] && rsync -a --delete --exclude '__pycache__' --exclude '*.pyc' "$SRC/$d/" "$DEST/$d/"
done
for d in data "Test papers"; do
  [ -d "$SRC/$d" ] && { say "Copying $d (this can take a few minutes)..."; rsync -a --exclude '__pycache__' "$SRC/$d/" "$DEST/$d/"; }
done
for f in requirements.txt LICENSE "Physics, 2025.pdf"; do
  [ -f "$SRC/$f" ] && cp "$SRC/$f" "$DEST/$f"
done
mkdir -p "$DEST/worksheets" "$DEST/logs" "$DEST/data" "$DEST/data_pending" "$DEST/imports"
cp "$SRC/register_claude.py" "$DEST/register_claude.py"
cp "$SRC/uninstall.command" "$DEST/Uninstall Quarry.command"
cp "$SRC/Add papers to Quarry.command" "$DEST/Add papers to Quarry.command"
chmod +x "$DEST/Uninstall Quarry.command" "$DEST/Add papers to Quarry.command"
xattr -dr com.apple.quarantine "$DEST" 2>/dev/null

# 3. private Python environment with the packages (needs internet once)
say "Setting up Quarry's Python packages (needs internet, about a minute)..."
"$PY" -m venv "$DEST/venv" || fail "could not create the Python environment."
"$DEST/venv/bin/python" -m pip install --quiet --disable-pip-version-check -r "$DEST/requirements.txt" \
  || fail "could not download the packages. Check your internet connection and open install.command again."

# 4. check the server starts
"$DEST/venv/bin/python" -c "import sys; sys.path.insert(0, '$DEST/server'); import ib_server" \
  || fail "the Quarry server did not start. Please report this at github.com/Santhosh-Stalin/Quarry_IB/issues."
N=$(ls -d "$DEST"/data/*/questions.json 2>/dev/null | wc -l | tr -d ' ')

# 5. add Quarry to Claude
PYBIN="$DEST/venv/bin/python"
SERVER="$DEST/server/ib_server.py"
say "Adding Quarry to Claude..."
"$PYBIN" "$DEST/register_claude.py" --python "$PYBIN" --server "$SERVER"
RC=$?
if [ $RC -eq 0 ]; then
  DESKTOP="Quarry was added to Claude Desktop. Fully quit Claude (Cmd+Q, not just closing the window) and open it again."
elif [ $RC -eq 2 ]; then
  DESKTOP="Claude Desktop was not found, so nothing was added to it. Install Claude Desktop, then open install.command again."
else
  DESKTOP="Quarry could not be added to Claude Desktop. Close Claude Desktop and open install.command again."
fi
CODE=""
if command -v claude >/dev/null 2>&1; then
  claude mcp remove quarry --scope user >/dev/null 2>&1
  claude mcp add --scope user quarry -- "$PYBIN" "$SERVER" >/dev/null 2>&1 && CODE="Quarry was also added to Claude Code."
fi

say "Done."
echo "$DESKTOP"
[ -n "$CODE" ] && echo "$CODE"
if [ "$N" -gt 0 ]; then echo "$N papers are installed."
else echo "No papers are installed yet. Run 'Add papers to Quarry' in $DEST to add your own IB papers."; fi
echo "Worksheets are saved as PDFs in $DEST/worksheets"
echo "Then ask Claude: \"list the Physics topics in Quarry\" to check it is connected."
open "$DEST" 2>/dev/null
echo
read -r -p "Press Return to close this window. " _
