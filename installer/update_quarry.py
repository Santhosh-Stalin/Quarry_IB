"""Checks GitHub for a newer Quarry and, if you agree, downloads and starts its installer.
Your papers, worksheets and progress are kept: the new installer installs over the old one.
Start menu: "Update Quarry". Run it with Quarry's own Python:  python update_quarry.py
"""
import json
import os
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

REPO = "Santhosh-Stalin/Quarry_IB"
ROOT = Path(__file__).resolve().parent.parent


def version_tuple(v):
    return tuple(int(x) for x in v.strip().lstrip("v").split(".") if x.isdigit())


def main():
    have = (ROOT / "VERSION").read_text(encoding="utf-8").strip() if (ROOT / "VERSION").exists() else "0"
    print(f"Installed version: {have}")
    try:
        req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/releases/latest",
                                     headers={"User-Agent": "quarry-updater"})
        latest = json.load(urllib.request.urlopen(req, timeout=20))["tag_name"].lstrip("v")
    except Exception as e:  # noqa: BLE001 - say it plainly, no stack trace for a student
        print(f"Could not reach GitHub ({type(e).__name__}). Check your internet connection.")
        return 1
    print(f"Latest version:    {latest}")
    if version_tuple(latest) <= version_tuple(have):
        print("You already have the latest version.")
        return 0
    if input(f"Download and install {latest} now? (y/n) ").strip().lower() != "y":
        return 0
    url = f"https://github.com/{REPO}/releases/latest/download/QuarrySetup-System.exe"
    target = Path(tempfile.mkdtemp()) / "QuarrySetup-System.exe"
    print("Downloading...")
    try:
        urllib.request.urlretrieve(url, target)
    except Exception as e:  # noqa: BLE001
        print(f"Download failed ({type(e).__name__}).")
        return 1
    print("Starting the installer. Quarry's data is kept.")
    subprocess.Popen([str(target)])
    return 0


if __name__ == "__main__":
    code = main()
    if os.name == "nt":
        input("Press Return to close. ")
    sys.exit(code)
