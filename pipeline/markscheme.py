"""Cut an IB mark scheme PDF into one stitched image per question.

Layout (verified on Physics paper 2 HL, Nov 2025; landscape pages): a table with columns
Question | Answers | Notes | Total. Every row repeats the question number at the left,
then the part letter, then an optional sub-part (roman numeral); the row's marks are "[n]"
in the Total column. Row boundaries are the horizontal rules of the first (Question) column.

Usage:
  python markscheme.py MARKSCHEME.pdf --paper-id PHY-HL-2025-N-P2-TZ3 --out data
"""
import argparse
import json
import re
from pathlib import Path

import pymupdf

ZOOM = 2.0
ANCHOR = re.compile(r"^(\d{1,2})\.?$")  # some mark schemes print "1", others "1."
PART = re.compile(r"^[a-z]$")
SUB = re.compile(r"^[ivx]+$")
# a label can share a text line with the cell next to it ("iii 0.004 OR 0.4 %"), so match its start
PART_START = re.compile(r"^\(?([a-z])\)?(?:\s|$)")   # 2025 prints "a", 2024 prints "(a)"
SUB_START = re.compile(r"^\(?([ivx]+)\)?(?:\s|$)")


BOTH = re.compile(r"^\(([a-z])\)\s*\(([ivx]+)\)")   # Chemistry 2025 prints "(a) (i)" in one cell
TAIL = re.compile(r"^([ivx]*)\)\s*$")


def _label_in(inside, lo, hi, pattern, pool=None):
    """Text of the first label that starts a line whose left edge is inside the column [lo, hi).
    `pool` is every line of the page: a wrapped label's tail can fall below the row's rule."""
    ordered = sorted(inside, key=lambda l: (l["rect"].y0, l["rect"].x0))
    tails = sorted(pool or inside, key=lambda l: (l["rect"].y0, l["rect"].x0))
    for l in ordered:
        if lo <= l["rect"].x0 < hi:
            text = l["text"].strip()
            # a narrow cell wraps "(viii)" into "(vii" and "i)"
            if re.fullmatch(r"\([ivx]+", text):
                nxt = next((t for t in tails if abs(t["rect"].x0 - l["rect"].x0) < 3
                            and 0 < t["rect"].y0 - l["rect"].y0 < 25 and TAIL.match(t["text"].strip())),
                           None)
                if nxt:
                    text = text + TAIL.match(nxt["text"].strip()).group(1) + ")"
            m = pattern.match(text)
            if m:
                return m.group(1)
    return ""


def _both_in(inside, lo, hi):
    """(part, sub) from a single "(a) (i)" cell, else ("", "")."""
    for l in sorted(inside, key=lambda l: l["rect"].y0):
        if lo <= l["rect"].x0 < hi:
            m = BOTH.match(l["text"].strip())
            if m:
                return m.group(1), m.group(2)
    return "", ""
# Total column: "[2]" in November; "2", "Max 2" or "[1 max]" in May
MARKS = re.compile(r"^(?:max\s*)?\[?(\d+)(?:\s*max)?\]?(?:\s*max)?\.?$", re.I)


def column_borders(page):
    """The 7 vertical rules of the table: question | part | sub-part | answers | notes | total.
    Their x positions shift a little between papers and pages, so measure them per page."""
    xs = sorted((round(d["rect"].x0, 1), d["rect"].height) for d in page.get_drawings()
                if d["rect"].width < 1.5 and d["rect"].height > 20)
    clusters = []
    for x, h in xs:
        if clusters and x - clusters[-1]["x"] <= 2:
            clusters[-1]["h"] += h
        else:
            clusters.append({"x": x, "h": h})
    if len(clusters) < 7:
        return None
    best = sorted(sorted(clusters, key=lambda c: -c["h"])[:7], key=lambda c: c["x"])
    return [c["x"] for c in best]


def page_geometry(page):
    lines = []
    for b in page.get_text("dict")["blocks"]:
        if b["type"] != 0:
            continue
        for l in b["lines"]:
            text = "".join(s["text"] for s in l["spans"]).strip()
            if text:
                lines.append({"rect": pymupdf.Rect(l["bbox"]), "text": text})
    borders = column_borders(page)
    if borders is None:
        return lines, [], None
    # Row boundaries are the horizontal rules that cross the PART column. November schemes draw a
    # rule in every column for every row; May schemes merge the question-number cell across the
    # rows of a question, so the question column has no rule between its sub-rows, but the part
    # column always does. A merged header rule spans the part column too, so it is included.
    ys = sorted({round(d["rect"].y0, 1) for d in page.get_drawings()
                 if d["rect"].height < 2 and d["rect"].width < 150
                 and d["rect"].x0 <= borders[1] + 3 and d["rect"].x1 >= borders[2] - 3})
    merged = []
    for y in ys:
        if not merged or y - merged[-1] > 1.5:
            merged.append(y)
    return lines, merged, borders


def table_header(lines):
    """Return the 'Question' header cell's rect if the page has the 4-column header, else None.
    The header sits at a different height on each page, so don't rely on a fixed y."""
    cand = [l for l in lines if l["rect"].y0 < 250]
    words = {l["text"] for l in cand}
    if not {"Answers", "Notes", "Total"} <= words:
        return None
    # the first column is headed "Question", or just "Q" in some schemes
    first = next((l for l in cand if l["text"] in ("Question", "Q", "Qn", "Q.")), None)
    return first["rect"] if first else None


def find_entries(doc):
    """One entry per mark scheme row (question, part, sub-part). A row may print its question
    number (November: every row; May: first row of each question only), so a row without one
    belongs to the question before it."""
    entries, headers = [], {}
    last_q = 0
    last_header = None
    for pno, page in enumerate(doc):
        lines, ys, bd = page_geometry(page)
        if bd is None:
            continue
        hdr = table_header(lines)
        x0, x1 = bd[0] - 1, bd[6] + 1
        skip = None   # y-range of a header row in the middle of the page
        if hdr is not None:
            below = [y for y in ys if y > hdr.y1 - 1]
            if not below:
                continue
            body_top = below[0]
            # keep the crop below the page header (page number / paper code), wherever it ends
            above = [l["rect"].y1 for l in lines if l["rect"].y1 <= hdr.y0 + 1]
            top = max(hdr.y0 - 6, max(above, default=0) + 1)
            last_header = {"page": pno, "top": top, "bottom": body_top + 0.5, "x0": x0, "x1": x1}
            headers[pno] = last_header
            if hdr.y0 > 130:
                # the header is mid-page: the rows above it finish the previous question (the next
                # question's table starts below), so keep them and only skip the header row itself
                skip = (hdr.y0 - 8, body_top)
                body_top = ys[0]
        else:
            # May mark schemes print the column header on the first page only. A later page of the
            # table has the column rules but no header: the table starts at its first row rule,
            # and the header crop is borrowed from the last page that had one.
            if last_header is None or not ys:
                continue
            body_top = ys[0]
            headers[pno] = last_header
        ys = [y for y in ys if y >= body_top]

        def row_text(top, bottom):
            return [l for l in lines if top - 1 <= l["rect"].y0 and l["rect"].y1 <= bottom + 1
                    and l["rect"].x0 >= bd[3] - 1]

        def seg(top, bottom):
            return {"page": pno, "top": top, "bottom": bottom, "x0": x0, "x1": x1}

        for top, bottom in zip(ys, ys[1:]):
            if bottom - top < 6:
                continue
            if skip and top >= skip[0] and bottom <= skip[1] + 1:
                continue
            # a label can start a few pt above its row rule (2025 Chemistry "(iii) Molecular geometry"),
            # so a line belongs to the row that holds its vertical centre
            inside = [l for l in lines
                      if top <= (l["rect"].y0 + l["rect"].y1) / 2 < bottom]
            q_line = next((l for l in inside if bd[0] - 2 <= l["rect"].x0 < bd[1]
                           and ANCHOR.match(l["text"])
                           and int(ANCHOR.match(l["text"]).group(1)) >= last_q), None)
            part, sub = _both_in(inside, bd[1], bd[3])
            if not part:
                part = _label_in(inside, bd[1], bd[2], PART_START)
                sub = _label_in(inside, bd[2], bd[3], SUB_START, lines)
            if not part and not sub:
                # Chemistry Nov 2021 SL: a lone part letter ("a", "b") can sit in the sub-part column
                part = _label_in(inside, bd[2], bd[3], PART_START)
            if q_line is None and not part and not sub:
                # no labels: the row's content continues the previous row over a page break
                if entries and row_text(top, bottom):
                    entries[-1]["segments"].append(seg(top, bottom))
                    entries[-1]["lines"] += row_text(top, bottom)
                continue
            if q_line is not None:
                last_q = int(ANCHOR.match(q_line["text"]).group(1))
            if last_q == 0:
                continue
            if sub and not part and entries and entries[-1]["qnum"] == last_q:
                part = entries[-1]["part"]   # the part letter is a merged cell: carry it down
            marks = None
            for ln in inside:
                if ln["rect"].x0 >= bd[5]:
                    m = MARKS.match(ln["text"])
                    if m:
                        marks = int(m.group(1))
            entries.append({"qnum": last_q, "part": part, "sub": sub, "marks": marks,
                            "segments": [seg(top, bottom)], "lines": row_text(top, bottom)})
    # a part whose first row prints no "(i)" ("(c)" then "(ii)", "(iii)"): the unlabelled row is (i)
    for k, e in enumerate(entries):
        if e["part"] and not e["sub"] and k + 1 < len(entries):
            nx = entries[k + 1]
            if nx["qnum"] == e["qnum"] and nx["part"] == e["part"] and nx["sub"] == "ii" \
                    and (k == 0 or entries[k - 1]["qnum"] != e["qnum"] or entries[k - 1]["part"] != e["part"]):
                e["sub"] = "i"
    return entries, headers


def label(e):
    return (e["part"] or "") + (f'({e["sub"]})' if e["sub"] else "")


def stitch(doc, segs, out_png):
    width = max(s["x1"] - s["x0"] for s in segs)
    height = sum(s["bottom"] - s["top"] for s in segs)
    out = pymupdf.open()
    page = out.new_page(width=width, height=height)
    y = 0.0
    for s in segs:
        h = s["bottom"] - s["top"]
        clip = pymupdf.Rect(s["x0"], s["top"], s["x1"], s["bottom"] + 0.5)
        page.show_pdf_page(pymupdf.Rect(0, y, s["x1"] - s["x0"], y + h), doc, s["page"], clip=clip)
        y += h
    page.get_pixmap(matrix=pymupdf.Matrix(ZOOM, ZOOM)).save(out_png)
    out.close()


def splice_markscheme(pdf_path, paper_id, out_root):
    doc = pymupdf.open(pdf_path)
    entries, headers = find_entries(doc)
    out_dir = Path(out_root) / paper_id
    out_dir.mkdir(parents=True, exist_ok=True)

    by_q = {}
    for e in entries:
        by_q.setdefault(e["qnum"], []).append(e)

    result = []
    for q, es in sorted(by_q.items()):
        first_page = es[0]["segments"][0]["page"]
        h0 = headers[first_page]
        segs = [{"page": h0.get("page", first_page), "top": h0["top"], "bottom": h0["bottom"],
                 "x0": h0["x0"], "x1": h0["x1"]}]
        for e in es:
            segs += e["segments"]
        png = out_dir / f"MS_Q{q}.png"
        stitch(doc, segs, png)
        # where each row sits in the stitched image (pt; image px = pt * ZOOM), so a worksheet
        # can show only the rows for the parts it includes
        header_h = segs[0]["bottom"] - segs[0]["top"]
        off, rows = header_h, {}
        for e in es:
            start = off
            for s in e["segments"]:
                off += s["bottom"] - s["top"]
            rows[id(e)] = (round(start, 1), round(off, 1))
        result.append({
            "question_number": q, "image": png.name,
            "pages": sorted({s["page"] + 1 for s in segs}),
            "header_pt": round(header_h, 1), "height_pt": round(off, 1), "zoom": ZOOM,
            "entries": [{
                "label": label(e) or "-", "marks": e["marks"],
                "y0": rows[id(e)][0], "y1": rows[id(e)][1],
                "text": " ".join(l["text"] for l in sorted(
                    e["lines"], key=lambda l: (round(l["rect"].y0), l["rect"].x0))),
            } for e in es],
        })
    (out_dir / "markscheme.json").write_text(
        json.dumps({"paper_id": paper_id, "questions": result}, indent=2, ensure_ascii=False),
        encoding="utf-8")
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("--paper-id", required=True)
    ap.add_argument("--out", default="data")
    a = ap.parse_args()
    for q in splice_markscheme(a.pdf, a.paper_id, a.out):
        print(f'Q{q["question_number"]}', "pages", q["pages"],
              [f'{e["label"]}:{e["marks"]}' for e in q["entries"]])
