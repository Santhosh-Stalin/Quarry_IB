IB Question Quarry for Mac
==========================

1. Unzip the download (or, with the .dmg, open it and use the Quarry folder inside).
2. Open the unzipped folder and double-click  install.command
   If macOS says it cannot be opened: right-click install.command, choose Open, then Open again.
   (Or in Terminal:  xattr -dr com.apple.quarantine <the unzipped folder>)
3. When it finishes, fully quit Claude (Cmd+Q) and open it again.
4. Ask Claude: "list the Physics topics in Quarry".

Nothing else to install: Quarry brings its own Python and works offline. Apple Silicon and Intel Macs are both supported.
Quarry installs to ~/Quarry and runs on this Mac only. Nothing is hosted or uploaded.

Apps added to ~/Applications (find them in Launchpad or Spotlight):
  Add papers to Quarry   drop in your own IB papers
  Quarry worksheets      opens the folder your worksheets are saved in
  Update Quarry          checks GitHub for a newer version and installs it

Sorting newly added papers by topic needs Claude Code (claude.com/claude-code).
To remove Quarry: open "Uninstall Quarry.command" in ~/Quarry.
