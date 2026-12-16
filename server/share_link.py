"""Make a download link for a file, served by the hosted server (run the server with --http first).

  python server\share_link.py PATH\TO\FILE

Copies the file into downloads\\ and prints the link. Anyone with the link can download it, so share it only
with people you trust. Changing MCP_API_KEY in .env stops every old link working.
"""
import os
import shutil
import sys
from pathlib import Path
from urllib.parse import quote

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import links  # noqa: E402

if len(sys.argv) != 2 or not Path(sys.argv[1]).is_file():
    sys.exit(__doc__)
host = os.environ.get("MCP_PUBLIC_HOST", "")
if not host or not os.environ.get("MCP_API_KEY"):
    sys.exit("MCP_API_KEY and MCP_PUBLIC_HOST must be set in .env")
src = Path(sys.argv[1])
dest = ROOT / "downloads" / src.name
dest.parent.mkdir(exist_ok=True)
if dest.exists():
    dest.unlink()
try:
    os.link(src, dest)   # no second copy of a big file when both are on the same drive
except OSError:
    shutil.copy2(src, dest)
print(f"https://{host}/get/{links.sig('get', src.name)}/{quote(src.name)}")
