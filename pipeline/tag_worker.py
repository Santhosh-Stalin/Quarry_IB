"""Sort papers by syllabus topic. Works on Windows, Mac and Linux.

  python pipeline/tag_worker.py [--id 1] [--model sonnet] [--only "MAA-HL-*"] [--root PATH]

Same job as tag_worker.ps1. A worker repeatedly claims one untagged paper (an atomic lock folder
data/<id>/.claim), tags it with a fresh headless Claude Code session, and moves on. Several workers can run
at once. A failed paper is released and retried up to 3 times; a claim older than 90 minutes is treated as dead.
The last worker to finish validates every paper and writes logs/tag_summary.txt.
Create the file logs/STOP to make a worker stop after its current paper.
"""
import argparse
import fnmatch
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

MAX_ATTEMPTS = 3
HERE = Path(__file__).resolve().parent


def now():
    return datetime.now().strftime("%H:%M:%S")


def say(msg):
    print(msg, flush=True)


def prompt_for(root, pid):
    name = "tag-paper-maa.md" if pid.startswith("MAA-") else "tag-paper.md"
    text = (root / ".claude" / "commands" / name).read_text(encoding="utf-8")
    text = re.sub(r"(?s)^---.*?---\s*", "", text, count=1)
    return text.replace("$ARGUMENTS", pid)


def try_claim(d, wid):
    claim = d / ".claim"
    if claim.exists() and time.time() - claim.stat().st_mtime > 90 * 60:
        shutil.rmtree(claim, ignore_errors=True)
    try:
        claim.mkdir()
    except FileExistsError:
        return False
    (claim / "owner.txt").write_text(f"worker {wid}  {datetime.now().isoformat(timespec='seconds')}", encoding="utf-8")
    return True


def release(d):
    shutil.rmtree(d / ".claim", ignore_errors=True)


def attempts(d):
    try:
        return int((d / ".attempts").read_text().strip())
    except (OSError, ValueError):
        return 0


def papers(data, only):
    ids = [d for d in data.iterdir() if d.is_dir() and (d / "questions.json").exists() and fnmatch.fnmatch(d.name, only)]
    # written papers first (they show flow bugs cheaply), then multiple choice
    return sorted(ids, key=lambda d: (1 if "P1A" in d.name else 0, d.name))


def held_claims(data):
    return [d for d in data.iterdir() if d.is_dir() and (d / ".claim").exists()]


def run_claude(root, claude, model, prompt):
    env = dict(os.environ)
    # the prompts say "python": make that resolve to the Python Quarry runs on (a Mac may only have python3)
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env.get("PATH", "")
    r = subprocess.run([claude, "-p", "--model", model, "--strict-mcp-config", "--allowedTools",
                        "Read,Write,Edit,Bash(python:*)", "--max-turns", "80"],
                       input=prompt, cwd=root, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return (r.stdout or "") + (r.stderr or "")


def finish(root):
    logs = root / "logs"
    logs.mkdir(exist_ok=True)
    say("\n=== validating all tags")
    for label, args, log in (("apply", ["pipeline/categorize.py", "apply", "--data", "data", "--taxonomy", "taxonomy"], "apply_all.log"),
                             ("check", ["pipeline/check_tags.py", "--top", "3"], "check_tags.log")):
        r = subprocess.run([sys.executable, "-I", "-X", "utf8", *args], cwd=root, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        out = (r.stdout or "") + (r.stderr or "")
        (logs / log).write_text(out, encoding="utf-8")
        say(out)
    lines = [f"Tagging finished {datetime.now().isoformat(timespec='seconds')}"]
    for d in sorted((root / "data").iterdir()):
        if not (d.is_dir() and (d / "questions.json").exists()):
            continue
        if (d / "topics.json").exists():
            lines.append(f"tagged    {d.name}")
        elif (d / ".failed").exists():
            lines.append(f"FAILED    {d.name}  ({(d / '.failed').read_text().strip()})")
        else:
            lines.append(f"UNTAGGED  {d.name}")
    (logs / "tag_summary.txt").write_text("\n".join(lines), encoding="utf-8")
    say("\n".join(lines))
    say("\nDone. Summary in logs/tag_summary.txt.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", type=int, default=1)
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--only", default="*")
    ap.add_argument("--root", default=str(HERE.parent))
    a = ap.parse_args()
    root = Path(a.root).resolve()
    data = root / "data"
    (root / "logs").mkdir(exist_ok=True)
    claude = shutil.which("claude")
    if not claude:
        say("Claude Code was not found. Install it from claude.com/claude-code, then try again.")
        return 3

    say(f"worker {a.id} started {now()}")
    idle = 0
    while True:
        if (root / "logs" / "STOP").exists():
            say(f"logs/STOP found: worker {a.id} stops after its current paper")
            break
        did = False
        for d in papers(data, a.only):
            if (d / "topics.json").exists() or (d / ".failed").exists():
                continue
            if not try_claim(d, a.id):
                continue
            if (d / "topics.json").exists():
                release(d)
                continue
            n = attempts(d) + 1
            (d / ".attempts").write_text(str(n))
            say(f"\n=== worker {a.id} tagging {d.name} (attempt {n})  {now()}")
            out = run_claude(root, claude, a.model, prompt_for(root, d.name))
            (root / "logs" / f"tag_{d.name}.attempt{n}.log").write_text(out, encoding="utf-8")
            say(out)
            if (d / "topics.json").exists():
                say(f"worker {a.id} finished {d.name}")
            elif re.search(r"hit your .{0,30}limit|usage limit reached", out):
                # not the paper's fault: give the attempt back and stop, so nothing gets marked failed
                (d / ".attempts").write_text(str(n - 1))
                release(d)
                say(f"usage limit reached: worker {a.id} stops. Start it again after the reset.")
                return 0
            else:
                say(f"!! worker {a.id} - {d.name} not tagged (attempt {n})")
                if n >= MAX_ATTEMPTS:
                    (d / ".failed").write_text(f"gave up after {n} attempts")
                elif re.search(r"API Error|ENOTFOUND|ECONNREFUSED|Connection refused|rate limit|usage limit|overloaded", out):
                    say("   network or usage error: waiting 3 minutes before retrying")
                    time.sleep(180)
            release(d)
            did = True
            break  # re-scan the queue from the top after every paper
        if not did:
            # nothing claimable. If other workers still hold claims, wait a little in case one releases a paper.
            if not held_claims(data):
                break
            idle += 1
            if idle > 40:
                break
            time.sleep(30)
        else:
            idle = 0

    say(f"worker {a.id} has nothing left to do")
    if not held_claims(data):
        finish(root)
    return 0


if __name__ == "__main__":
    sys.exit(main())
