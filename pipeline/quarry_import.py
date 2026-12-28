"""Add your own IB papers to Quarry without touching a terminal.

Run it (the Start menu entry "Add papers to Quarry" does this):  python quarry_import.py
A page opens in your browser. Drop in your PDFs (question papers and their mark schemes, any file names),
check the list of papers it recognised, and press "Add to my question bank". Optionally tag them by topic.

Command line, no browser:  python quarry_import.py --folder "C:\\path\\to\\my pdfs" [--tag]
"""
import argparse
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import identify  # noqa: E402

DATA = Path(os.environ.get("QUARRY_DATA") or ROOT / "data")
WORK = Path(os.environ.get("QUARRY_WORK") or ROOT / "imports")
INBOX = WORK / "inbox"
STAGE = WORK / "staged"
PAPER_NAMES = {"1": "Paper 1", "1A": "Paper 1A", "1B": "Paper 1B", "2": "Paper 2", "3": "Paper 3"}


def label(info, tz):
    zone = "" if tz == "0" else f", time zone {tz}"
    return f'{info["subject"]} {info["level"]} {PAPER_NAMES[info["paper"]]}, {info["session"]} {info["year"]}{zone}'


def scan(files):
    """Identify and pair the PDFs. Returns what a person needs to see: papers that are ready and files that are not usable."""
    infos = [identify.identify(f) for f in files]
    jobs, problems = identify.pair(infos)
    ready = [{"index": k, "label": label(j["paper"], j["tz"]), "paper": j["paper"]["file"].name,
              "markscheme": j["markscheme"]["file"].name, "tz": j["tz"], "tz_guessed": bool(j.get("tz_guessed"))}
             for k, j in enumerate(jobs)]
    ready.sort(key=lambda r: r["label"])
    notes = sorted({(Path(f).name, why) for f, why in problems})
    return jobs, ready, [{"file": f, "why": why} for f, why in notes]


def ingest(jobs, log):
    """Copy the matched papers into the layout the splicer reads and run it. Returns a plain-language summary."""
    if STAGE.exists():
        shutil.rmtree(STAGE)
    identify.stage(jobs, STAGE)
    DATA.mkdir(exist_ok=True)
    cmd = [sys.executable, "-I", "-X", "utf8", str(HERE / "bulk_ingest.py"), str(STAGE), "--data", str(DATA)]
    # Paper 3 of the old syllabus is only taken when asked for; ask for it only if the person added one
    paper3 = any(j["paper"]["paper"] == "3" and j["paper"]["subject_code"] != "MAA" for j in jobs)
    runs = [cmd] + ([cmd + ["--paper", "3"]] if paper3 else [])
    for c in runs:
        proc = subprocess.Popen(c, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        for line in proc.stdout:
            log(line.rstrip())
        proc.wait()
    report = DATA / "_ingest_report.json"
    results = json.loads(report.read_text(encoding="utf-8")) if report.exists() else {}
    added = [r for r in results.get("results", []) if "error" not in r]
    failed = [r for r in results.get("results", []) if "error" in r]
    return {
        "added": [{"id": r["paper_id"], "questions": r["questions"], "marks": r["marks"],
                   "check": bool(r["paper_flags"] or r["problems"] or r["linked"] != r["questions"]),
                   "unlinked": r["questions"] - r["linked"],
                   "details": [str(x) for x in (list(r["paper_flags"]) + list(r["problems"]))[:6]],
                   "more": max(0, len(r["paper_flags"]) + len(r["problems"]) - 6)} for r in added],
        "already": results.get("already_in_data", []),
        "failed": [{"id": r["paper_id"], "why": r["error"]} for r in failed],
    }


def untagged():
    return sorted(d.name for d in DATA.glob("???-*-*-*-*-*") if (d / "questions.json").exists() and not (d / "topics.json").exists())


def claude_found():
    return shutil.which("claude") is not None


class State:
    def __init__(self):
        self.lock = threading.Lock()
        self.busy = ""          # "" | "adding" | "tagging"
        self.jobs = []
        self.lines = []
        self.result = None
        self.tag_proc = None

    def log(self, line):
        with self.lock:
            self.lines.append(line)
            del self.lines[:-400]


ST = State()


def run_add():
    try:
        ST.result = ingest(ST.jobs, ST.log)
    except Exception as e:  # shown to the person, never a stack trace in their face
        ST.result = {"added": [], "already": [], "failed": [{"id": "import", "why": f"{type(e).__name__}: {e}"}]}
    ST.busy = ""
    ST.jobs = []


def run_tag():
    try:
        cmd = [sys.executable, "-I", "-X", "utf8", str(HERE / "tag_worker.py"), "--id", "1", "--model", "sonnet"]
        ST.tag_proc = subprocess.Popen(
            cmd,
            cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        for line in ST.tag_proc.stdout:
            ST.log(line.rstrip())
        ST.tag_proc.wait()
    finally:
        ST.busy = ""


def inbox_files():
    return sorted(INBOX.glob("*.pdf")) if INBOX.exists() else []


def status():
    pdfs = inbox_files()
    return {"busy": ST.busy, "inbox": len(pdfs), "log": ST.lines[-12:], "result": ST.result,
            "untagged": len(untagged()), "can_tag": claude_found()}


class Handler(BaseHTTPRequestHandler):
    token = ""

    def log_message(self, *a):
        pass

    def send(self, code, body, kind="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", kind + ("; charset=utf-8" if kind.startswith("text") else ""))
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def allowed(self):
        q = parse_qs(urlparse(self.path).query)
        return q.get("t", [""])[0] == self.token and self.headers.get("Host", "").startswith(("127.0.0.1", "localhost"))

    def do_GET(self):
        path = urlparse(self.path).path
        if not self.allowed():
            return self.send(403, b"This page can only be opened from the Quarry shortcut.", "text/plain")
        if path == "/":
            return self.send(200, (HERE / "import_ui.html").read_bytes(), "text/html")
        if path == "/status":
            return self.send(200, status())
        self.send(404, b"not found", "text/plain")

    def do_POST(self):
        if not self.allowed():
            return self.send(403, {"error": "not allowed"})
        url = urlparse(self.path)
        n = int(self.headers.get("Content-Length") or 0)
        if url.path == "/upload":
            name = re.sub(r"[^\w.\- ()]", "_", Path(parse_qs(url.query).get("name", ["file.pdf"])[0]).name)
            if not name.lower().endswith(".pdf"):
                self.rfile.read(n)
                return self.send(200, {"skipped": name})
            INBOX.mkdir(parents=True, exist_ok=True)
            with open(INBOX / name, "wb") as f:
                left = n
                while left:
                    chunk = self.rfile.read(min(left, 1 << 20))
                    if not chunk:
                        break
                    f.write(chunk)
                    left -= len(chunk)
            return self.send(200, {"saved": name})
        self.rfile.read(n)
        if ST.busy and url.path != "/stop":
            return self.send(409, {"error": "Quarry is busy, wait for it to finish."})
        if url.path == "/scan":
            ST.result = None
            jobs, ready, notes = scan(inbox_files())
            ST.jobs = jobs
            return self.send(200, {"ready": ready, "notes": notes})
        if url.path == "/add":
            if not ST.jobs:
                return self.send(400, {"error": "Nothing to add yet."})
            # the person can correct a time zone Quarry had to guess: ?tz=0:3,1:1 means paper 0 is TZ3, paper 1 is TZ1
            for pair in parse_qs(url.query).get("tz", [""])[0].split(","):
                k, _, z = pair.partition(":")
                if k.isdigit() and int(k) < len(ST.jobs) and z in ("1", "2", "3"):
                    ST.jobs[int(k)]["tz"] = z
            ST.busy, ST.lines = "adding", []
            threading.Thread(target=run_add, daemon=True).start()
            return self.send(200, {"ok": True})
        if url.path == "/tag":
            ST.busy, ST.lines = "tagging", []
            threading.Thread(target=run_tag, daemon=True).start()
            return self.send(200, {"ok": True})
        if url.path == "/clear":
            shutil.rmtree(INBOX, ignore_errors=True)
            ST.jobs, ST.result = [], None
            return self.send(200, {"ok": True})
        self.send(404, {"error": "not found"})


def serve():
    Handler.token = secrets.token_urlsafe(16)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    url = f"http://127.0.0.1:{srv.server_address[1]}/?t={Handler.token}"
    print("Quarry import page:", url, flush=True)
    print("Keep this window open while you add papers. Close it when you are done.", flush=True)
    webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


def cli(folder, tag):
    files = sorted(Path(folder).rglob("*.pdf"))
    jobs, ready, notes = scan(files)
    print(f"Found {len(files)} PDFs: {len(ready)} papers with their mark schemes.")
    for n in notes:
        print(f"  not used: {n['file']} - {n['why']}")
    if jobs:
        res = ingest(jobs, print)
        print(f"\nAdded {len(res['added'])} papers, {len(res['already'])} were already in your bank, {len(res['failed'])} failed.")
    if tag:
        ST.busy = "tagging"
        run_tag()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--folder", help="add every PDF in this folder without opening the page")
    ap.add_argument("--tag", action="store_true", help="with --folder: tag the new papers by topic afterwards")
    a = ap.parse_args()
    cli(a.folder, a.tag) if a.folder else serve()
