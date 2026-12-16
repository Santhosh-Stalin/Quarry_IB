"""Splice an IB multiple-choice paper (Paper 1A) and attach its answer key.

Questions use the same left-margin "N." anchors as the written papers, so the crop logic is
reused from splicer.py. The mark scheme is a one-page key: "N." followed by the answer letter,
in several columns; unused numbers show an en dash.

Usage:
  python mcq.py PAPER.pdf KEY.pdf --subject PHY --level HL --year 2025 --session N --paper 1A --tz TZ3 --out data --expected 40
"""
import argparse
import json
import re
import sys
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parent))  # python -I drops the script dir
import splicer

NUM = re.compile(r"^(\d{1,2})\.$")
LETTER = re.compile(r"^[A-D]$")


def parse_key(key_pdf):
    """Return {question_number: 'A'..'D'}; unused numbers are left out."""
    doc = pymupdf.open(key_pdf)
    key = {}
    for page in doc:
        words = page.get_text("words")
        for w in words:
            m = NUM.match(w[4])
            if not m:
                continue
            same_row = [v for v in words if abs((v[1] + v[3]) - (w[1] + w[3])) < 8 and 0 < v[0] - w[0] < 130]
            nxt = min(same_row, key=lambda v: v[0], default=None)
            if nxt is not None and LETTER.match(nxt[4]):
                key[int(m.group(1))] = nxt[4]
    return key


def run(paper_pdf, key_pdf, args):
    doc = pymupdf.open(paper_pdf)
    by_q = {}
    for seg in splicer.find_segments(doc):
        by_q.setdefault(seg["qnum"], []).append(seg)
    key = parse_key(key_pdf)

    paper_id = f"{args.subject}-{args.level}-{args.year}-{args.session}-P{args.paper}-{args.tz}"
    out_dir = Path(args.out) / paper_id
    out_dir.mkdir(parents=True, exist_ok=True)

    manifest = []
    for q in sorted(by_q):
        segs = by_q[q]
        png = out_dir / f"Q{q}.png"
        splicer.render_question(doc, segs, png)
        flags = []
        if q not in key:
            flags.append("answer_missing")
        manifest.append({
            "id": f"{paper_id}-Q{q}", "subject": args.subject, "level": args.level,
            "year": args.year, "session": args.session, "paper": args.paper,
            "timezone": args.tz, "question_number": q, "type": "mcq",
            "source_pages": sorted({s["page"] + 1 for s in segs}),
            "question_images": [png.name], "question_text": splicer.question_text(segs),
            "parts": [], "marks": 1,
            "answer": key.get(q), "flags": flags,
        })

    paper_flags = []
    nums = [m["question_number"] for m in manifest]
    if nums != list(range(1, len(nums) + 1)):
        paper_flags.append(f"question_numbers_not_sequential: {nums}")
    if args.expected and len(manifest) != args.expected:
        paper_flags.append(f"question_count {len(manifest)} != expected {args.expected}")
    extra = sorted(set(key) - set(nums))
    if extra:
        paper_flags.append(f"answers_without_question: {extra}")

    splicer.contact_sheet(out_dir, manifest, cols=8, cell_w=190, cell_h=300)
    (out_dir / "questions.json").write_text(
        json.dumps({"paper_id": paper_id, "paper_flags": paper_flags, "questions": manifest},
                   indent=2), encoding="utf-8")
    return manifest, paper_flags


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("key")
    ap.add_argument("--subject", required=True)
    ap.add_argument("--level", required=True)
    ap.add_argument("--year", required=True)
    ap.add_argument("--session", required=True)
    ap.add_argument("--paper", required=True)
    ap.add_argument("--tz", default="TZ0")
    ap.add_argument("--out", default="data")
    ap.add_argument("--expected", type=int, default=0, help="expected number of questions")
    a = ap.parse_args()
    qs, flags = run(a.pdf, a.key, a)
    print(len(qs), "questions; answers:", "".join(q["answer"] or "?" for q in qs))
    print("pages per question:", {q["question_number"]: q["source_pages"] for q in qs if len(q["source_pages"]) > 1} or "all single-page")
    print("flags:", [(q["id"], q["flags"]) for q in qs if q["flags"]] or "none", "| paper:", flags or "none")
