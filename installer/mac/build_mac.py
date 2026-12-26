"""Build the macOS packages. Works on any OS, no Mac needed:  python installer/mac/build_mac.py [--system] [--full]

  Quarry-Mac-System.zip   server, tools and installer only (no question bank, papers or IB guides): safe to publish
  Quarry-Mac-Full.zip     the same plus the question bank, papers and guide: contains IB material, never publish

Output goes to installer/output. The scripts inside keep their executable bit.
"""
import argparse
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
OUT = ROOT / "installer" / "output"
SKIP_DIRS = {"__pycache__", "tag_sheets", ".claim", ".attempts", ".failed"}
SKIP_FILES = {"progress.json", "physics_hl_c1_c3_c5_20min.pdf"}
SKIP_SUFFIX = {".pyc"}
EXEC = {".command"}


def files_under(folder, prefix):
    for p in sorted(Path(folder).rglob("*")):
        if p.is_dir() or SKIP_DIRS & set(p.relative_to(folder).parts) or p.name in SKIP_FILES or p.suffix in SKIP_SUFFIX:
            continue
        yield p, f"{prefix}/{p.relative_to(folder).as_posix()}"


def build(full):
    name = "Quarry-Mac-Full" if full else "Quarry-Mac-System"
    top = "Quarry"
    items = []
    for d in ("server", "taxonomy", "pipeline"):
        items += list(files_under(ROOT / d, f"{top}/{d}"))
    items += list(files_under(ROOT / ".claude" / "commands", f"{top}/.claude/commands"))
    for f in ("requirements.txt", "LICENSE"):
        items.append((ROOT / f, f"{top}/{f}"))
    items.append((ROOT / "installer" / "register_claude.py", f"{top}/register_claude.py"))
    for p in sorted(HERE.glob("*.command")):
        items.append((p, f"{top}/{p.name}"))
    items.append((HERE / "README-Mac.txt", f"{top}/README-Mac.txt"))
    if full:
        items += list(files_under(ROOT / "data", f"{top}/data"))
        items += list(files_under(ROOT / "Test papers", f"{top}/Test papers"))
        items.append((ROOT / "Physics, 2025.pdf", f"{top}/Physics, 2025.pdf"))
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / f"{name}.zip"
    if target.exists():
        target.unlink()
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for src, arc in items:
            info = zipfile.ZipInfo.from_file(src, arc)
            mode = 0o755 if src.suffix in EXEC else 0o644
            info.external_attr = (0o100000 | mode) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            with open(src, "rb") as fh, z.open(info, "w") as out:
                while chunk := fh.read(1 << 20):
                    out.write(chunk)
    print(f"{target}  {target.stat().st_size / 1e6:.0f} MB  ({len(items)} files)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--system", action="store_true")
    ap.add_argument("--full", action="store_true")
    a = ap.parse_args()
    both = not (a.system or a.full)
    if a.system or both:
        build(False)
    if a.full or both:
        build(True)
