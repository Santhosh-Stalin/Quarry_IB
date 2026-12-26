"""Add (or remove) the "quarry" MCP server in Claude Desktop's config file(s). Used by the Quarry installer.

  register_claude.py --python PYTHON.EXE --server IB_SERVER.PY      add / update the entry
  register_claude.py --remove                                       remove the entry

Claude Desktop reads a different file depending on how it was installed (Microsoft Store build,
normal installer), so every config file that exists is updated. Other servers and settings in the
file are kept, and the old file is saved next to it as claude_desktop_config.json.quarry-backup.
Exit code 0 = at least one file updated, 2 = no Claude Desktop config folder found, 1 = error.
"""
import argparse
import glob
import json
import os
import shutil
import sys

NAME = "quarry"


def candidates():
    if sys.platform == "darwin":
        return [os.path.join(os.path.expanduser("~"), "Library", "Application Support", "Claude",
                             "claude_desktop_config.json")]
    local = os.environ.get("LOCALAPPDATA", "")
    roaming = os.environ.get("APPDATA", "")
    found = []
    if local:
        found += glob.glob(os.path.join(local, "Claude-Data", "*", "claude_desktop_config.json"))
        found += glob.glob(os.path.join(local, "Packages", "Claude_*", "LocalCache", "Roaming", "Claude",
                                        "claude_desktop_config.json"))
    if roaming:
        found.append(os.path.join(roaming, "Claude", "claude_desktop_config.json"))
    return found


def targets():
    existing = [p for p in candidates() if os.path.exists(p)]
    if existing:
        return existing
    # no config yet: create one where Claude Desktop will look, but only if its folder exists
    for p in candidates():
        if os.path.isdir(os.path.dirname(p)):
            return [p]
    return []


def update(path, python, server, remove):
    cfg = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8-sig") as f:
            text = f.read().strip()
        if text:
            cfg = json.loads(text)  # a broken file raises: better to stop than to overwrite it
        shutil.copy2(path, path + ".quarry-backup")
    servers = cfg.setdefault("mcpServers", {})
    if remove:
        servers.pop(NAME, None)
    else:
        servers[NAME] = {"command": python, "args": [server]}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--python")
    ap.add_argument("--server")
    ap.add_argument("--remove", action="store_true")
    a = ap.parse_args()
    if not a.remove and not (a.python and a.server):
        ap.error("--python and --server are required unless --remove")

    paths = targets()
    if not paths:
        print("no Claude Desktop config folder found")
        return 2
    done = 0
    for p in paths:
        try:
            update(p, a.python, a.server, a.remove)
            print(("removed from " if a.remove else "updated ") + p)
            done += 1
        except Exception as e:  # noqa: BLE001 - report and carry on with the other files
            print(f"could not update {p}: {e}")
    return 0 if done else 1


if __name__ == "__main__":
    sys.exit(main())
