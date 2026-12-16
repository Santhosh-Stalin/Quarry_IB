"""Cut an IB question paper PDF into one stitched image per question.

Anchors (verified on Physics paper 2 TZ3 HL, May/Nov 2025 layout):
  - question start: a line that is just "N." at the left margin (x ~43), N in sequence
  - continuation page: a line "(Question N continued)"
  - page chrome to drop: header band (page number, paper code), footer band (barcode,
    "Turn over"), "(This question continues ...)" lines, crop marks and hatched margins
  - parts: "(a)" at x ~71, "(i)" at x ~99; marks "[n]" at the right margin (x >= 530)

Usage:
  python splicer.py PAPER.pdf --subject PHY --level HL --year 2025 --session N --paper 2 --tz TZ3 --out data
"""
import argparse
import json
import re
import unicodedata
from pathlib import Path

import pymupdf

HEADER_BOTTOM = 60      # pt: page number / paper code live above this
FOOTER_TOP = 765        # pt: barcode, "Turn over" live below this
CROP_X0, CROP_X1 = 35, 560
PAD = 6
ZOOM = 2.5

ANCHOR = re.compile(r"^(\d{1,2})\.$")
# Page markers in English, Spanish and French. A continuation line names its question; the others are page chrome.
CONTINUED = re.compile(r"^\((?:Option [A-D],\s*)?[Qq]uestion (\d+) continued\)$"      # "(Option A, question 4 continued)" on old Paper 3
                       r"|^\(Pregunta (\d+):? continuación\)$"                      # Spanish
                       r"|^\(Suite de la question (\d+)\)$"                          # French
                       r"|^\(Continuación: opción [A-D], pregunta (\d+)\)$")        # Spanish, old Paper 3                           # French
CHROME = re.compile(r"^\(This question continues|^Turn over$|^\((?:Option [A-D],\s*)?[Qq]uestion \d+ continued\)$"
                    r"|^\(Option [A-D] continu|^\(Option [A-D], question \d+ continu|^End of Option [A-D]$"
                    r"|^\(Esta pregunta contin|^\(Pregunta \d+:? continuaci|^\(Suite de la question"
                    r"|^\(Continuación: opci|^\(Opción [A-D]: continuaci|^\(La opción [A-D] contin|^Fin de la opci")
PART = re.compile(r"^\(([a-z])\)(?:\s|$)")   # the label may share its line with the text ("(a) Describe ...")
PART_SUB = re.compile(r"^\(([a-z])\)\s+\(([ivx]+)\)(?:\s|$)")   # "(a) (i) Identify ..." on one line
SUBPART = re.compile(r"^\(([ivx]+)\)(?:\s|$)")
MARKS = re.compile(r"^\[(\d+)\]$")
TRAILING_MARK = re.compile(r"\[(\d+)\]\s*$")


def mark_of(rect, text):
    """The [n] mark a text line carries, or None. Usually the mark is a line of its own at the right
    margin, but when a sentence runs to the margin the mark is the end of the same line."""
    m = MARKS.match(text)
    if m and rect.x0 >= 530:
        return int(m.group(1))
    m = TRAILING_MARK.search(text)
    if m and rect.x1 >= 545:
        return int(m.group(1))
    return None


def page_items(page):
    """Return (lines, boxes). lines: dicts with bbox/text. boxes: bboxes of drawings and images."""
    lines, boxes = [], []
    for b in page.get_text("dict")["blocks"]:
        if b["type"] == 1:
            boxes.append(pymupdf.Rect(b["bbox"]))
            continue
        for l in b["lines"]:
            text = "".join(s["text"] for s in l["spans"]).replace("\t", " ").strip()
            # skip empty lines and stray control characters (e.g. a backspace left at page foot)
            if text and not all(unicodedata.category(c).startswith("C") for c in text):
                lines.append({"rect": pymupdf.Rect(l["bbox"]), "text": text})
    for d in page.get_drawings():
        r = d["rect"]
        # skip hatched margin strips and anything outside the content band
        if r.x0 < CROP_X0 or r.x1 > CROP_X1 + 5:
            continue
        boxes.append(pymupdf.Rect(r))
    return lines, boxes


def is_chrome(line):
    r = line["rect"]
    return r.y0 < HEADER_BOTTOM or r.y0 > FOOTER_TOP or bool(CHROME.match(line["text"]))


def find_segments(doc):
    """Walk pages, return ordered segments: dicts with qnum, page, top, bottom, lines."""
    segments = []
    expected = 1
    for pno, page in enumerate(doc):
        lines, boxes = page_items(page)
        starts = []
        for ln in lines:
            r = ln["rect"]
            if r.y0 < HEADER_BOTTOM or r.x0 > 60:
                continue
            m = ANCHOR.match(ln["text"])
            if m and int(m.group(1)) == expected:
                starts.append((int(m.group(1)), r.y0 - 4))
                expected += 1
                continue
            m = CONTINUED.match(ln["text"])
            if m:
                starts.append((int(next(g for g in m.groups() if g)), r.y1 + 2))
        if not starts:
            continue
        starts.sort(key=lambda s: s[1])
        for i, (q, top) in enumerate(starts):
            limit = starts[i + 1][1] - 2 if i + 1 < len(starts) else FOOTER_TOP
            ys = [ln["rect"].y1 for ln in lines
                  if not is_chrome(ln) and top <= ln["rect"].y0 and ln["rect"].y1 <= limit]
            seg_boxes = sorted((b for b in boxes if top <= b.y0 and b.y1 <= limit
                                and b.y0 > HEADER_BOTTOM), key=lambda b: b.y1)
            # drop a stray thin full-width rule that sits well below everything else
            if seg_boxes:
                last = seg_boxes[-1]
                prev_y = seg_boxes[-2].y1 if len(seg_boxes) > 1 else 0
                if last.height < 2 and last.width > 480 and last.y0 - prev_y > 12 \
                        and last.y0 - max(ys, default=0) > 12:
                    seg_boxes.pop()
            ys += [b.y1 for b in seg_boxes]
            if not ys:
                continue
            seg_lines = [ln for ln in lines
                         if not is_chrome(ln) and top <= ln["rect"].y0 and ln["rect"].y1 <= limit]
            segments.append({"qnum": q, "page": pno, "top": top, "bottom": max(ys) + PAD,
                             "lines": seg_lines, "boxes": seg_boxes})
    return segments


def question_text(segs):
    """Reading-order text of a question (search/categorizing only; the image is the content)."""
    out = []
    for seg in segs:
        rows = sorted(seg["lines"], key=lambda l: (round(l["rect"].y0 / 4), l["rect"].x0))
        out.append(" ".join(l["text"] for l in rows))
    text = " ".join(out)
    text = re.sub(r"[�․.\s]{6,}", " ", text)  # dotted answer lines come out as junk runs
    return re.sub(r"\s+", " ", text).strip()


def _label_first(events):
    """Sort label events, but put a part label ahead of its "(i)" when the "(i)" sits a few pt higher on the same
    row (Chemistry 2021: "(a)" at y 97, "(i)" at y 94), so the sub-part is not wiped by the new part."""
    ev = sorted(events)
    i = 0
    while i < len(ev) - 1:
        if ev[i][1] == 1 and ev[i + 1][1] == 0 and ev[i + 1][0] - ev[i][0] < 6:
            ev[i], ev[i + 1] = ev[i + 1], ev[i]
            i += 1
        i += 1
    return ev


def extract_parts(segs, subparts=True):
    """Assign each [n] mark to the most recent (a)/(i) label. Returns list of {label, marks}.

    Labels and marks are ordered over the whole question (not page by page), because a part
    label can sit at the foot of one page with its sub-parts and marks on the next."""
    tol = 4  # a mark on the same baseline as its label can have a slightly smaller y0
    events, off = [], 0.0
    for seg in segs:
        for ln in seg["lines"]:
            r, t = ln["rect"], ln["text"]
            cy = off + r.y0 - seg["top"]
            m = PART_SUB.match(t)
            if m and r.x0 < 85:
                events.append((cy, 0, m.group(1)))
                if subparts:
                    events.append((cy + 0.01, 1, m.group(2)))
                continue
            m = PART.match(t)
            if m and r.x0 < 85:
                events.append((cy, 0, m.group(1)))
                continue
            m = SUBPART.match(t)
            if subparts and m and 90 <= r.x0 < 130:
                events.append((cy, 1, m.group(1)))
                continue
            mk = mark_of(r, t)
            if mk is not None:
                # labels up to tol below the mark still count. A mark ending a sentence with sub/superscripts
                # sits in a taller line that can start above its "(i)" label, so allow more for those
                events.append((cy + (tol if MARKS.match(t) else max(tol, 0.7 * r.height)), 2, mk))
        off += seg["bottom"] - seg["top"]
    parts, cur, sub = [], None, None
    for _, kind, val in _label_first(events):
        if kind == 0:
            cur, sub = val, None
        elif kind == 1:
            sub = val
        else:
            label = (cur or "") + (f"({sub})" if sub else "")
            parts.append({"label": label or "-", "marks": val})
    return parts


def part_regions(segs, subparts=True):
    """Each part's OWN region in the stitched question image, in pt (image px = pt * ZOOM).

    Returns (total_height, {label: (y0, y1, removable, lead_in_or_None)}). A part's own region runs from its label
    line to the bottom of its answer box (or, when it has no box, the line carrying its [n] mark).
    Everything outside the own regions (the stem, graphs, diagrams and text that introduce later
    parts) is shared context. A worksheet that trims to one topic removes only the own regions of
    off-topic parts and keeps all the context, so the remaining parts stay answerable.

    An answer box is a full-width rectangle with no real text inside (dotted answer lines or a
    drawing grid). A full-width frame around a graph has axis labels in it, so it is context.
    A part whose label shares a line with the question number ("3. (a) ...") is not removable.
    """
    events, marks, boxes, off = [], [], [], 0.0
    for seg in segs:
        texts = [(ln["rect"], ln["text"]) for ln in seg["lines"]]
        for r, t in texts:
            cy = off + r.y0 - seg["top"]
            m = PART_SUB.match(t)
            if m and r.x0 < 85:
                events.append((cy, 0, m.group(1)))
                events.append((cy + 0.01, 1, m.group(2)))
                continue
            m = PART.match(t)
            if m and r.x0 < 85:
                events.append((cy, 0, m.group(1)))
                continue
            m = SUBPART.match(t)
            if m and 90 <= r.x0 < 130:
                events.append((cy, 1, m.group(1)))
                continue
            if mark_of(r, t) is not None:
                marks.append(off + r.y1 - seg["top"])
        for b in seg.get("boxes", []):
            # boxes are drawn as separate lines: a tall thin line at the left edge marks one
            if b.width < 2 and b.height > 20 and 38 <= b.x0 <= 48:
                has_text = any(r.y0 >= b.y0 - 1 and r.y1 <= b.y1 + 1 and any(c.isalnum() for c in t)
                               for r, t in texts)
                if not has_text:
                    boxes.append((off + b.y0 - seg["top"], off + b.y1 - seg["top"]))
        off += seg["bottom"] - seg["top"]
    total = off
    if not subparts:
        events = [e for e in events if e[1] != 1]
    events[:] = _label_first(events)
    groups = []                      # (letter, y, [(sub, y), ...])
    for cy, kind, val in events:
        if kind == 0:
            groups.append([val, cy, []])
        elif groups:
            groups[-1][2].append((val, cy))
    leaves = []                      # (label, own start, lead-in region or None, limit start)
    for letter, py, subs in groups:
        if not subs:
            leaves.append((letter, py, None, py))
        else:
            for i, (sub, sy) in enumerate(subs):
                if i == 0 and sy - py > 14:
                    # text and diagrams between "(d)" and "(i)" introduce every sub-part of (d)
                    leaves.append((f"{letter}({sub})", sy, (py - 3, sy - 3), py))
                else:
                    leaves.append((f"{letter}({sub})", py if i == 0 else sy, None, py if i == 0 else sy))
    regions = {}
    for i, (label, start, lead, _) in enumerate(leaves):
        nxt = leaves[i + 1][3] if i + 1 < len(leaves) else total
        ends = [b[1] for b in boxes if start - 1 <= b[0] < nxt]
        ends += [m for m in marks if start - 4 <= m < nxt]
        end = max(ends, default=nxt - 2)
        regions[label] = (round(max(start - 3, 0.0), 1), round(min(end + 2, total), 1), start >= 14,
                          None if lead is None else (round(lead[0], 1), round(lead[1], 1)))
    return total, regions


MAX_MARK = re.compile(r"\[Maximum marks?:\s*(\d+)\]")


def math_parts(segs, text):
    """(parts, flags) for Mathematics: parts are by letter only (mark schemes total at that level), and a
    question without parts takes its marks from "[Maximum mark: n]", which also checks the others."""
    parts = []
    for p in extract_parts(segs, subparts=False):
        if parts and parts[-1]["label"] == p["label"]:
            parts[-1]["marks"] += p["marks"]
        else:
            parts.append(p)
    m = MAX_MARK.search(text)
    if not m:
        return parts, ["no_maximum_mark"]
    maximum = int(m.group(1))
    if not parts or all(p["label"] == "-" for p in parts):
        return [{"label": "-", "marks": maximum}], []
    found = sum(p["marks"] for p in parts)
    return parts, [] if found == maximum else [f"marks {found} != maximum {maximum}"]


def render_question(doc, segs, out_png):
    width = CROP_X1 - CROP_X0
    height = sum(s["bottom"] - s["top"] for s in segs)
    out = pymupdf.open()
    page = out.new_page(width=width, height=height)
    y = 0.0
    for s in segs:
        h = s["bottom"] - s["top"]
        clip = pymupdf.Rect(CROP_X0, s["top"], CROP_X1, s["bottom"])
        page.show_pdf_page(pymupdf.Rect(0, y, width, y + h), doc, s["page"], clip=clip)
        y += h
    page.get_pixmap(matrix=pymupdf.Matrix(ZOOM, ZOOM)).save(out_png)
    out.close()


# Expected paper totals, (subject, level, paper) -> marks. Verify before adding more.
EXPECTED_TOTAL = {("PHY", "HL", "2"): 90, ("PHY", "HL", "1B"): 20,
                  ("PHY", "SL", "2"): 50, ("PHY", "SL", "1B"): 20}  # SL values: all papers agreed
# Chemistry totals from the 2025 guide (HL P2 is left out: the 2016 papers had 95, not 90)
EXPECTED_TOTAL.update({("CHE", "HL", "1B"): 35, ("CHE", "SL", "1B"): 25, ("CHE", "SL", "2"): 50})

# Math AA totals are fixed by the course guide
EXPECTED_TOTAL.update({("MAA", "HL", "1"): 110, ("MAA", "HL", "2"): 110, ("MAA", "HL", "3"): 55,
                       ("MAA", "SL", "1"): 80, ("MAA", "SL", "2"): 80})


def contact_sheet(out_dir, manifest, cols=5, cell_w=300, cell_h=560):
    """One PNG with every question as a thumbnail, for a quick visual scan."""
    rows = -(-len(manifest) // cols)
    sheet = pymupdf.open().new_page(width=cols * cell_w, height=rows * cell_h)
    for i, q in enumerate(manifest):
        pix = pymupdf.Pixmap(str(out_dir / q["question_images"][0]))
        scale = min((cell_w - 10) / pix.width, (cell_h - 30) / pix.height)
        x, y = (i % cols) * cell_w + 5, (i // cols) * cell_h + 22
        sheet.insert_text((x, y - 6), f'Q{q["question_number"]}  [{q["marks"]}]', fontsize=11)
        sheet.insert_image(pymupdf.Rect(x, y, x + pix.width * scale, y + pix.height * scale),
                           filename=str(out_dir / q["question_images"][0]))
    sheet.get_pixmap(matrix=pymupdf.Matrix(1, 1)).save(out_dir / "contact_sheet.png")


def validate(manifest, args):
    """Return paper-level flags and add question-level flags in place."""
    paper_flags = []
    nums = [q["question_number"] for q in manifest]
    if nums != list(range(1, len(nums) + 1)):
        paper_flags.append(f"question_numbers_not_sequential: {nums}")
    total = sum(q["marks"] for q in manifest)
    expected = EXPECTED_TOTAL.get((args.subject, args.level, args.paper))
    if expected is not None and total != expected:
        paper_flags.append(f"total_marks {total} != expected {expected}")
    for q in manifest:
        if any(p["label"] == "-" for p in q["parts"]) and (args.subject != "MAA" or len(q["parts"]) > 1):
            q["flags"].append("mark_without_part_label")
    return paper_flags


def trim_bleed(doc):
    """A4 copy of a PDF whose pages carry a printer's bleed (Math SL Nov 2021 P2 is 637 x 884 pt), so
    the fixed margins used here line up again."""
    out = pymupdf.open()
    for i, page in enumerate(doc):
        dx, dy = (page.rect.width - 595.3) / 2, (page.rect.height - 842) / 2
        out.new_page(width=595.3, height=842).show_pdf_page(
            pymupdf.Rect(0, 0, 595.3, 842), doc, i, clip=pymupdf.Rect(dx, dy, dx + 595.3, dy + 842))
    return pymupdf.open("pdf", out.tobytes(garbage=3, deflate=True))


def splice(pdf_path, args):
    global FOOTER_TOP
    doc = pymupdf.open(pdf_path)
    # Mathematics prints answer text down to about y 770; its real footer starts past 800
    FOOTER_TOP = 780 if args.subject == "MAA" else 765
    if args.subject == "MAA" and any(p.rect.width > 610 for p in doc):
        doc = trim_bleed(doc)
    by_q = {}
    for seg in find_segments(doc):
        by_q.setdefault(seg["qnum"], []).append(seg)

    paper_id = f"{args.subject}-{args.level}-{args.year}-{args.session}-P{args.paper}-{args.tz}"
    out_dir = Path(args.out) / paper_id
    out_dir.mkdir(parents=True, exist_ok=True)

    manifest = []
    for q in sorted(by_q):
        segs = by_q[q]
        qid = f"{paper_id}-Q{q}"
        png = out_dir / f"Q{q}.png"
        render_question(doc, segs, png)
        math = args.subject == "MAA"
        if math:
            parts, flags = math_parts(segs, question_text(segs))
        else:
            parts, flags = extract_parts(segs), []
        if not parts:
            flags.append("no_marks_found")
        height_pt, regions = part_regions(segs, subparts=not math)
        for p in parts:
            if p["label"] in regions:
                p["y0"], p["y1"], p["removable"], lead = regions[p["label"]]
                if lead:
                    p["lead_y0"], p["lead_y1"] = lead
        manifest.append({
            "image_height_pt": round(height_pt, 1), "image_zoom": ZOOM,
            "id": qid, "subject": args.subject, "level": args.level, "year": args.year,
            "session": args.session, "paper": args.paper, "timezone": args.tz,
            "question_number": q, "source_pages": sorted({s["page"] + 1 for s in segs}),
            "question_images": [png.name], "question_text": question_text(segs), "parts": parts,
            "marks": sum(p["marks"] for p in parts), "flags": flags,
        })
    paper_flags = validate(manifest, args)
    contact_sheet(out_dir, manifest)
    (out_dir / "questions.json").write_text(
        json.dumps({"paper_id": paper_id, "paper_flags": paper_flags, "questions": manifest},
                   indent=2), encoding="utf-8")
    return manifest, paper_flags


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("--subject", required=True)
    ap.add_argument("--level", required=True)
    ap.add_argument("--year", required=True)
    ap.add_argument("--session", required=True, help="M (May) or N (November)")
    ap.add_argument("--paper", required=True)
    ap.add_argument("--tz", default="TZ0")
    ap.add_argument("--out", default="data")
    a = ap.parse_args()
    qs, paper_flags = splice(a.pdf, a)
    for q in qs:
        print(q["id"], "pages", q["source_pages"], "marks", q["marks"],
              [f'{p["label"]}:{p["marks"]}' for p in q["parts"]], q["flags"])
    print("TOTAL", sum(q["marks"] for q in qs), "PAPER FLAGS", paper_flags or "none")
