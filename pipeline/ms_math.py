"""Cut a Mathematics mark scheme PDF into one stitched image per question.

Layout (Math AA 2021 to 2025): portrait pages of free text, no table. A question starts with "N." at the
left margin, runs over pages ("Question N continued."), part letters "(a)" sit in one column and each
part (or each of its sub-parts) ends with "[n marks]" at the right. Writes markscheme.json in the same shape as markscheme.py.
"""
import json
import re
from pathlib import Path

import pymupdf

from splicer import FOOTER_TOP, page_items

TOP = 60                      # page number and paper code are above this
ZOOM = 2.0
CROP_X0, CROP_X1 = 35, 560
ANCHOR = re.compile(r"^(\d{1,2})(?:\s?\.)?(?=\s+\(a\)|$)")   # "3." or "3"; may share its line with "(a)"
CONTINUED = re.compile(r"^Question (\d+) continued\.?$", re.I)
PART = re.compile(r"^\(([a-l])\)(?=\s|\(|$)")
SUB = re.compile(r"^\((ii|iii|iv|v|vi|vii|viii)\)")
MARKS = re.compile(r"\[\s*(\d+)\s*marks?\s*\]", re.I)
TOTAL = re.compile(r"Total\s*(?::\s*)?\[?\s*(\d+)\s*marks?\s*\]|\[\s*Total\s*:?\s*(\d+)\s*marks?\s*\]", re.I)


def read_page(page):
    """page_items plus the box of every text line, including the symbol-font bracket pieces it drops."""
    lines, boxes = page_items(page)
    glyphs = [pymupdf.Rect(l["bbox"]) for b in page.get_text("dict")["blocks"] if b["type"] == 0
              for l in b["lines"] if "".join(s["text"] for s in l["spans"]).strip()]
    return lines, boxes, glyphs


def answer_start(pages):
    """(page index, x of the question-number column). The column differs between years. The instruction pages
    have numbered lists of their own, so take the last leftmost "1" up to the first page printing a total."""
    first_total = next((i for i, (lines, _, _) in enumerate(pages)
                        if any(TOTAL.search(l["text"]) for l in lines)), len(pages) - 1)
    for i in range(first_total, -1, -1):
        body = [l for l in pages[i][0] if TOP <= l["rect"].y0 <= FOOTER_TOP]
        if not body:
            continue
        left = min(l["rect"].x0 for l in body)
        for l in body:
            m = ANCHOR.match(l["text"])
            if m and l["text"].startswith("1.") and l["rect"].x0 <= left + 4:
                # "1." itself is sometimes indented, so take the leftmost question number from here on
                return i, min(o["rect"].x0 for lines, _, _ in pages[i:] for o in lines
                              if ANCHOR.match(o["text"]) and o["text"][len(ANCHOR.match(o["text"]).group(1)):].lstrip().startswith("."))
    return 0, 43.0


def find_questions(pages):
    """{question number: [segments]}; a segment is the slice of one page belonging to that question."""
    found, expected, current = {}, 1, None
    first, column = answer_start(pages)
    for pno in range(first, len(pages)):
        lines, boxes, glyphs = pages[pno]
        body = [l for l in lines if TOP <= l["rect"].y0 <= FOOTER_TOP + 20]
        if not body:
            continue
        cuts = []                       # (top, question number)
        for l in sorted(body, key=lambda l: l["rect"].y0):
            if CONTINUED.match(l["text"]):
                current = int(CONTINUED.match(l["text"]).group(1))
            m = ANCHOR.match(l["text"])
            if not m:
                continue
            # "7." may be indented into the part column by a typing slip; a number without its dot must sit
            # exactly in the number column, or any "2" inside a formula would start a question
            dx = l["rect"].x0 - column
            if not (-5 <= dx <= 32 if l["text"][len(m.group(1)):].lstrip().startswith(".") else abs(dx) <= 1.5):
                continue
            if int(m.group(1)) == expected:
                # tall brackets or fractions on the question's first row start above its number
                row_top = l["rect"].y0
                while True:     # climb through overlapping pieces (bracket, then entry, then bracket top)
                    higher = min((g.y0 for g in glyphs if TOP <= g.y0 < row_top < g.y1 + 1), default=row_top)
                    if higher >= row_top or l["rect"].y0 - higher > 60:
                        break
                    row_top = higher
                cuts.append((min(l["rect"].y0 - 8, row_top - 2), expected))
                expected += 1
        first_top = min(l["rect"].y0 for l in body) - 6
        if current is not None and (not cuts or cuts[0][0] - first_top > 20):
            cuts.insert(0, (first_top, current))
        for i, (top, q) in enumerate(cuts):
            limit = cuts[i + 1][0] if i + 1 < len(cuts) else FOOTER_TOP + 20
            inside = [l for l in body if top <= (l["rect"].y0 + l["rect"].y1) / 2 < limit]
            ys = [l["rect"].y1 for l in inside] + [b.y1 for b in boxes if top <= b.y0 and b.y1 <= limit]
            if not inside:
                continue
            found.setdefault(q, []).append({"page": pno, "top": top, "bottom": min(max(ys) + 4, limit),
                                            "lines": inside})
            current = q
    return found, column


def part_rows(segs, column):
    """(entries, height) for one question: each entry has label, marks and its y range in the stitched image."""
    flat, off = [], 0.0
    for s in segs:
        for l in s["lines"]:
            flat.append((off + l["rect"].y0 - s["top"], l["rect"].x0, l["text"]))
        off += s["bottom"] - s["top"]
    flat.sort(key=lambda f: (round(f[0]), f[1]))
    starts, expected = [], "a"
    for y, x, text in flat:
        m = PART.match(text)
        text = ANCHOR.sub("", text).strip()
        m = PART.match(text)
        # a letter is sometimes indented into the sub-part column; "i" and "v" stay numerals out there
        if m and m.group(1) == expected and column - 5 <= x <= column + (42 if expected in "iv" else 62):
            starts.append((expected, max(y - 4, 0.0)))
            expected = chr(ord(expected) + 1)
    total = None
    for _, _, text in flat:
        m = TOTAL.search(text)
        if m:
            total = int(m.group(1) or m.group(2))
    ranges = [("-", 0.0, off)] if not starts else [
        (label, y, starts[i + 1][1] if i + 1 < len(starts) else off) for i, (label, y) in enumerate(starts)]
    entries = []
    for label, y0, y1 in ranges:
        rows = [(x, t) for y, x, t in flat if y0 <= y + 1 < y1 + 1]
        # each sub-part closes with its own "[n marks]"; alternative methods repeat it, so take one per sub-part
        marks, last, order = [], None, ["ii", "iii", "iv", "v", "vi", "vii", "viii"]
        for x, t in rows:
            m = SUB.match(t)
            if m and x < 200 and order and m.group(1) == order[0]:
                order.pop(0)
                if last is not None:
                    marks.append(last)
                last = None
            if x > 380 and not TOTAL.search(t):
                for found in MARKS.finditer(t):
                    last = int(found.group(1))
        if last is not None:
            marks.append(last)
        # "[n marks]" closes a part; a single-part question may only print the total
        value = sum(marks) if marks else (total if label == "-" else None)
        entries.append({"label": label, "marks": value, "y0": round(y0, 1), "y1": round(y1, 1),
                        "text": " ".join(t for _, t in rows)})
    return entries, off


def stitch(doc, segs, out_png):
    height = sum(s["bottom"] - s["top"] for s in segs)
    out = pymupdf.open()
    page = out.new_page(width=CROP_X1 - CROP_X0, height=height)
    y = 0.0
    for s in segs:
        h = s["bottom"] - s["top"]
        page.show_pdf_page(pymupdf.Rect(0, y, CROP_X1 - CROP_X0, y + h), doc, s["page"],
                           clip=pymupdf.Rect(CROP_X0, s["top"], CROP_X1, s["bottom"]))
        y += h
    page.get_pixmap(matrix=pymupdf.Matrix(ZOOM, ZOOM)).save(out_png)
    out.close()


def splice_markscheme(pdf_path, paper_id, out_root):
    doc = pymupdf.open(pdf_path)
    pages = [read_page(p) for p in doc]
    out_dir = Path(out_root) / paper_id
    out_dir.mkdir(parents=True, exist_ok=True)
    result = []
    questions, column = find_questions(pages)
    for q, segs in sorted(questions.items()):
        entries, height = part_rows(segs, column)
        png = out_dir / f"MS_Q{q}.png"
        stitch(doc, segs, png)
        result.append({"question_number": q, "image": png.name, "pages": sorted({s["page"] + 1 for s in segs}),
                       "header_pt": 0.0, "height_pt": round(height, 1), "zoom": ZOOM, "entries": entries})
    (out_dir / "markscheme.json").write_text(
        json.dumps({"paper_id": paper_id, "questions": result}, indent=2, ensure_ascii=False), encoding="utf-8")
    return result
