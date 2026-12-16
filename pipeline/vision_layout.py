"""Vision-guided splicing, for papers whose layout the coordinate rules cannot read (old Paper 3 options).

The rule-based splicer finds a question by its "N." number in the left margin. When a paper does not
follow that, Claude looks at the pages instead and says where each question starts and ends; the
code then does the exact cutting. Nothing is guessed from pixels: Claude only supplies boundaries,
read off a ruler printed on every page image. Part labels, marks and answer boxes still come from the
PDF's own text and drawings (splicer.py), and the mark scheme goes through the usual markscheme/link.

Steps:
  python pipeline/vision_layout.py prep PAPER.pdf MARKSCHEME.pdf --id PHY-SL-2024-N-P3-TZ0
      -> layouts/<id>/page_NN.png (ruler in pt, 0-based page index) and source.json
  (Claude Code, /layout-paper <id>, reads the pages and writes layouts/<id>/layout.json)
  python pipeline/vision_layout.py cut --id PHY-SL-2024-N-P3-TZ0 [--data data]
      -> data/<id>/ exactly like the normal splice, then the mark scheme is spliced and linked.

layout.json:
  {"questions": [{"number": 4, "option": "A",
                  "segments": [{"page": 8, "y0": 62, "y1": 740}, {"page": 9, "y0": 62, "y1": 600}]}]}
  page = 0-based PDF page index; y0/y1 in pt (the ruler). y0 sits just above the question number,
  y1 at or just below the last thing that belongs to the question on that page (its last answer box).
  A question that continues onto the next page gets another segment there.
"""
import argparse
import json
import sys
from pathlib import Path

import pymupdf
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))  # python -I drops the script dir
import link
import markscheme
import splicer

LAYOUTS = Path("layouts")
DPI = 90


def prep(pdf, ms_pdf, paper_id):
    out = LAYOUTS / paper_id
    out.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open(pdf)
    k = DPI / 72
    for n, page in enumerate(doc):
        pix = page.get_pixmap(dpi=DPI)
        im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        d = ImageDraw.Draw(im)
        for y in range(0, int(page.rect.height), 10):
            long_ = y % 50 == 0
            d.line([(0, y * k), ((14 if long_ else 6), y * k)], fill=(220, 0, 0), width=1)
            d.line([(im.width - (14 if long_ else 6), y * k), (im.width, y * k)], fill=(220, 0, 0), width=1)
            if y % 100 == 0:
                d.line([(0, y * k), (im.width, y * k)], fill=(255, 190, 190), width=1)
            if long_:
                d.text((16, y * k - 5), str(y), fill=(220, 0, 0))
                d.text((im.width - 38, y * k - 5), str(y), fill=(220, 0, 0))
        d.rectangle([(0, 0), (150, 14)], fill=(255, 255, 255))
        d.text((4, 2), f"PDF page index {n}", fill=(0, 0, 200))
        im.save(out / f"page_{n:02d}.png")
    (out / "source.json").write_text(json.dumps({"pdf": str(pdf), "markscheme": str(ms_pdf),
                                                 "pages": doc.page_count}), encoding="utf-8")
    print(f"{paper_id}: {doc.page_count} page images in {out}")


def segments_from_layout(doc, layout):
    """Turn Claude's boundaries into the same segment dicts the rule-based splicer makes."""
    segs = []
    for q in layout["questions"]:
        for s in q["segments"]:
            page = doc[s["page"]]
            lines, boxes = splicer.page_items(page)
            top, limit = float(s["y0"]), float(s["y1"]) + 6
            seg_lines = [ln for ln in lines if not splicer.is_chrome(ln)
                         and top <= ln["rect"].y0 and ln["rect"].y1 <= limit]
            seg_boxes = sorted((b for b in boxes if top <= b.y0 and b.y1 <= limit
                                and b.y0 > splicer.HEADER_BOTTOM), key=lambda b: b.y1)
            ys = [ln["rect"].y1 for ln in seg_lines] + [b.y1 for b in seg_boxes]
            if not ys:
                continue
            segs.append({"qnum": q["number"], "page": s["page"], "top": top,
                         "bottom": min(max(ys) + splicer.PAD, limit), "lines": seg_lines, "boxes": seg_boxes})
    return segs


def cut(paper_id, data):
    src = json.loads((LAYOUTS / paper_id / "source.json").read_text(encoding="utf-8"))
    layout = json.loads((LAYOUTS / paper_id / "layout.json").read_text(encoding="utf-8"))
    subject, level, year, session, paper, tz = paper_id.split("-")
    paper = paper.lstrip("P")
    doc = pymupdf.open(src["pdf"])
    by_q = {}
    for seg in segments_from_layout(doc, layout):
        by_q.setdefault(seg["qnum"], []).append(seg)
    options = {q["number"]: q.get("option") for q in layout["questions"]}

    out_dir = Path(data) / paper_id
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = []
    for q in sorted(by_q):
        segs = by_q[q]
        png = out_dir / f"Q{q}.png"
        splicer.render_question(doc, segs, png)
        parts = splicer.extract_parts(segs)
        flags = [] if parts else ["no_marks_found"]
        height_pt, regions = splicer.part_regions(segs)
        for p in parts:
            if p["label"] in regions:
                p["y0"], p["y1"], p["removable"], lead = regions[p["label"]]
                if lead:
                    p["lead_y0"], p["lead_y1"] = lead
        item = {
            "image_height_pt": round(height_pt, 1), "image_zoom": splicer.ZOOM,
            "id": f"{paper_id}-Q{q}", "subject": subject, "level": level, "year": year,
            "session": session, "paper": paper, "timezone": tz, "question_number": q,
            "source_pages": sorted({s["page"] + 1 for s in segs}), "question_images": [png.name],
            "question_text": splicer.question_text(segs), "parts": parts,
            "marks": sum(p["marks"] for p in parts), "flags": flags, "layout": "vision",
        }
        if options.get(q):
            item["option"] = options[q]
        manifest.append(item)
    splicer.contact_sheet(out_dir, manifest)
    nums = [m["question_number"] for m in manifest]
    paper_flags = [] if nums == list(range(1, len(nums) + 1)) else [f"question_numbers_not_sequential: {nums}"]
    (out_dir / "questions.json").write_text(
        json.dumps({"paper_id": paper_id, "paper_flags": paper_flags, "questions": manifest}, indent=2),
        encoding="utf-8")
    markscheme.splice_markscheme(src["markscheme"], paper_id, str(data))
    rep = link.link(paper_id, str(data))
    print(f"{paper_id}: {len(manifest)} questions, {sum(m['marks'] for m in manifest)} marks, "
          f"linked {rep['linked']}/{len(manifest)}")
    for p in rep["problems"][:12]:
        print("  problem:", p)
    return manifest


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["prep", "cut"])
    ap.add_argument("files", nargs="*")
    ap.add_argument("--id", required=True)
    ap.add_argument("--data", default="data")
    a = ap.parse_args()
    if a.cmd == "prep":
        prep(a.files[0], a.files[1], a.id)
    else:
        cut(a.id, a.data)
