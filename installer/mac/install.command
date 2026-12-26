#!/bin/bash
# Quarry installer for macOS. Double-click this file (or run it in Terminal).
# Copies Quarry to ~/Quarry, sets up its own private Python (nothing else to install, no internet needed),
# adds Quarry to Claude, and puts "Add papers to Quarry" in your Applications.
# Everything stays on this Mac: Quarry runs locally, nothing is hosted or uploaded.

cd "$(dirname "$0")" || exit 1
SRC="$(pwd)"
DEST="$HOME/Quarry"
APPS="$HOME/Applications"
VERSION="$(cat "$SRC/VERSION" 2>/dev/null || echo unknown)"

say() { printf '\n%s\n' "$1"; }
fail() { printf '\nQuarry was not installed: %s\n\n' "$1"; read -r -p "Press Return to close this window. " _; exit 1; }

say "IB Question Quarry $VERSION: installing to $DEST"
[ -d "$SRC/server" ] && [ -d "$SRC/runtime" ] || fail "this file must stay next to the 'server' and 'runtime' folders it came with. Unzip the download fully, then open install.command from inside the unzipped folder."

# 1. which Mac is this
case "$(uname -m)" in
  arm64)  ARCH=arm64 ;;
  x86_64) ARCH=x86_64 ;;
  *) fail "unsupported processor: $(uname -m)" ;;
esac

# 2. copy Quarry (your worksheets, progress and imported papers are never overwritten)
mkdir -p "$DEST" || fail "could not create $DEST"
for d in server taxonomy pipeline .claude; do
  [ -d "$SRC/$d" ] && rsync -a --delete --exclude '__pycache__' --exclude '*.pyc' "$SRC/$d/" "$DEST/$d/"
done
for d in data "Test papers"; do
  [ -d "$SRC/$d" ] && { say "Copying $d (this can take a few minutes)..."; rsync -a --exclude '__pycache__' "$SRC/$d/" "$DEST/$d/"; }
done
for f in requirements-installer.txt LICENSE VERSION "Physics, 2025.pdf"; do
  [ -f "$SRC/$f" ] && cp "$SRC/$f" "$DEST/$f"
done
mkdir -p "$DEST/worksheets" "$DEST/logs" "$DEST/data" "$DEST/data_pending" "$DEST/imports" "$DEST/installer"
cp "$SRC/register_claude.py" "$DEST/installer/register_claude.py"
for f in "Uninstall Quarry.command" "Update Quarry.command"; do
  cp "$SRC/$f" "$DEST/$f"; chmod +x "$DEST/$f"
done

# 3. Quarry's own Python and packages, from inside this download
say "Setting up Quarry's Python (about a minute)..."
rm -rf "$DEST/python" "$DEST/venv"
tar -xzf "$SRC/runtime/python-$ARCH.tar.gz" -C "$DEST" || fail "could not unpack Python."
PYBIN="$DEST/python/bin/python3"
[ -e "$DEST/python/bin/python" ] || ln -s python3 "$DEST/python/bin/python"   # the topic-sorting step calls "python"
"$PYBIN" -m pip install --quiet --no-index --find-links "$SRC/runtime/wheels-$ARCH" --disable-pip-version-check \
  -r "$DEST/requirements-installer.txt" || fail "could not install the packages."
xattr -dr com.apple.quarantine "$DEST" 2>/dev/null

# 4. check the server starts
"$PYBIN" -c "import sys; sys.path.insert(0, '$DEST/server'); import ib_server" \
  || fail "the Quarry server did not start. Please report this at github.com/Santhosh-Stalin/Quarry_IB/issues."
N=$(ls -d "$DEST"/data/*/questions.json 2>/dev/null | wc -l | tr -d ' ')

# 5. apps in ~/Applications (they show up in Launchpad and Spotlight)
make_app() {  # name, command to run
  local app="$APPS/$1.app"
  rm -rf "$app"; mkdir -p "$app/Contents/MacOS"
  cat > "$app/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleExecutable</key><string>run</string>
<key>CFBundleName</key><string>$1</string>
<key>CFBundleIdentifier</key><string>app.quarry.$(echo "$1" | tr -c 'a-zA-Z0-9\n' '-')</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleVersion</key><string>1</string>
<key>LSUIElement</key><true/>
</dict></plist>
PLIST
  printf '#!/bin/bash\n%s\n' "$2" > "$app/Contents/MacOS/run"
  chmod +x "$app/Contents/MacOS/run"
}
mkdir -p "$APPS"
make_app "Add papers to Quarry" "cd \"$DEST\" && exec \"$PYBIN\" pipeline/quarry_import.py"
make_app "Quarry worksheets" "open \"$DEST/worksheets\""
make_app "Update Quarry" "open -a Terminal \"$DEST/Update Quarry.command\""

# 6. add Quarry to Claude
SERVER="$DEST/server/ib_server.py"
say "Adding Quarry to Claude..."
"$PYBIN" "$DEST/installer/register_claude.py" --python "$PYBIN" --server "$SERVER"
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
else echo "No papers are installed yet. Open 'Add papers to Quarry' (Launchpad or Spotlight) to add your own IB papers."; fi
echo "Worksheets are saved as PDFs in $DEST/worksheets (also the 'Quarry worksheets' app)."
echo "Then ask Claude: \"list the Physics topics in Quarry\" to check it is connected."
open "$DEST" 2>/dev/null
echo
read -r -p "Press Return to close this window. " _ || true
