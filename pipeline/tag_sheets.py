"""Make image-only "tagging sheets" for a paper, so questions can be tagged by looking at them.

The overview contact sheet puts 40 questions on one image: far too small to read. A tagging sheet
holds only a few questions at a readable size (at most 1330 x 1500 px, so a vision model does not
have to shrink it), each under a banner with its question number and marks.

Layout: the empty margins of each question image are trimmed. A narrow question (most multiple
choice) goes in one of two half-width columns at about 80% scale, which is still easy to read;
a wide one (written questions with answer boxes) takes the full width. A question taller than a
sheet is cut at a blank row and continues on the next sheet.

Output: data/<paper_id>/tag_sheets/sheet_01.png ... and index.json (which questions are on which sheet).

Usage:
  python tag_sheets.py PHY-SL-2025-M-P1A-TZ1 [--data data]
"""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

SHEET_W = 1330
SHEET_H = 1500
BANNER_H = 34
PAD = 10
HALF_W = (SHEET_W - 3 * PAD) // 2          # 650
MIN_HALF_SCALE = 0.78                      # default: below this scale use full width (very readable)
DENSE_MIN_SCALE = 0.48                     # --dense: two columns at about half scale
FONTS = [r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\arial.ttf"]


def font(size):
    for f in FONTS:
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            continue
    return ImageFont.load_default()


def drop_answer_lines(img):
    """Cut a trailing box of dotted answer lines (Mathematics papers): it costs sheets and shows nothing.
    Only cut below a full-width rule when everything under it, inside the box sides, is dots."""
    dark = img.convert("L").point(lambda v: 255 if v < 215 else 0)
    w, h = dark.size
    for y in range(h - 2, 0, -1):
        if dark.crop((0, y, w, y + 1)).histogram()[255] < 0.85 * w:
            continue
        inner = dark.crop((40, y + 3, w - 40, h))
        run = tallest = 0
        for row in range(inner.height):
            run = run + 1 if inner.crop((0, row, inner.width, row + 1)).getbbox() else 0
            tallest = max(tallest, run)
        return img.crop((0, 0, w, y)) if inner.height > 100 and tallest <= 8 else img
    return img


def trim_sides(img, margin=6):
    """Crop empty space at the left and right (keep full height)."""
    box = ImageOps.invert(img.convert("L")).getbbox()
    if not box:
        return img
    return img.crop((max(box[0] - margin, 0), 0, min(box[2] + margin, img.width), img.height))


def blank_row(gray, y):
    return ImageOps.invert(gray.crop((0, y, gray.width, y + 1))).getbbox() is None


def cut_point(gray, top, hi, min_len=120):
    """Last all-white row at or before hi (past top+min_len), so text lines are not sliced."""
    for y in range(min(hi, gray.height - 1), top + min_len, -1):
        if blank_row(gray, y):
            return y
    return hi


class Sheets:
    def __init__(self, out_dir):
        self.out_dir, self.items, self.count = out_dir, [], 0
        self.canvas = self.draw = None
        self.y = [0, 0]                      # next free y in the left and right column
        self.new_sheet(first=True)

    def new_sheet(self, first=False):
        if not first:
            self.save()
        self.count += 1
        self.canvas = Image.new("RGB", (SHEET_W, SHEET_H), "white")
        self.draw = ImageDraw.Draw(self.canvas)
        self.y = [0, 0]

    def save(self):
        used = max(self.y)
        if used > 0:
            self.canvas.crop((0, 0, SHEET_W, min(used + PAD, SHEET_H))).save(
                self.out_dir / f"sheet_{self.count:02d}.png")

    def banner(self, x, y, w, label, sub, big):
        self.draw.rectangle((x, y, x + w, y + BANNER_H), fill=(33, 70, 138))
        self.draw.text((x + 8, y + 3), label, fill="white", font=font(24))
        self.draw.text((x + 8 + (150 if big else 110), y + 9), sub, fill=(205, 220, 245), font=font(15))

    def place_half(self, img, label, sub, qid, qn, piece):
        h = BANNER_H + 4 + img.height + PAD
        order = sorted((0, 1), key=lambda c: self.y[c])       # emptier column first
        col = next((c for c in order if self.y[c] + h <= SHEET_H), None)
        if col is None:
            self.new_sheet()
            col = 0
        x = PAD + col * (HALF_W + PAD)
        self.banner(x, self.y[col], HALF_W, label, sub, big=False)
        self.canvas.paste(img, (x, self.y[col] + BANNER_H + 4))
        self.y[col] += h
        self.items.append({"sheet": self.count, "id": qid, "question_number": qn, "piece": piece})

    def place_full(self, img, label, sub, qid, qn, piece):
        h = BANNER_H + 4 + img.height + PAD
        top = max(self.y)
        if top + h > SHEET_H:
            self.new_sheet()
            top = 0
        self.banner(PAD, top, SHEET_W - 2 * PAD, label, sub, big=True)
        self.canvas.paste(img, (PAD, top + BANNER_H + 4))
        self.y = [top + h, top + h]
        self.items.append({"sheet": self.count, "id": qid, "question_number": qn, "piece": piece})


def make_sheets(paper_dir, min_half_scale=MIN_HALF_SCALE):
    paper_dir = Path(paper_dir)
    doc = json.loads((paper_dir / "questions.json").read_text(encoding="utf-8"))
    out_dir = paper_dir / "tag_sheets"
    out_dir.mkdir(exist_ok=True)
    for old in out_dir.glob("sheet_*.png"):
        old.unlink()
    sh = Sheets(out_dir)

    for q in doc["questions"]:
        img = Image.open(paper_dir / q["question_images"][0]).convert("RGB")
        if q["id"].startswith("MAA-"):
            img = drop_answer_lines(img)
        img = trim_sides(img)
        qn = q["question_number"]
        sub = f'{q["marks"]} mark{"s" if q["marks"] != 1 else ""}'
        qid = q["id"]
        half = img.width * min_half_scale <= HALF_W
        if half:
            s = min(HALF_W / img.width, 1.0)
            img = img.resize((int(img.width * s), int(img.height * s)), Image.LANCZOS)
            if img.height <= SHEET_H - BANNER_H - 3 * PAD:
                sh.place_half(img, f"Q{qn}", sub, qid, qn, "1/1")
                continue
        # full width (and possibly several pieces)
        s = min((SHEET_W - 2 * PAD) / img.width, 1.0)
        img = img.resize((int(img.width * s), int(img.height * s)), Image.LANCZOS) if s < 1 else img
        gray = img.convert("L")
        pieces, t = [], 0
        room = SHEET_H - max(sh.y) - BANNER_H - 2 * PAD
        while t < img.height:
            avail = room if not pieces else SHEET_H - BANNER_H - 2 * PAD
            if img.height - t <= avail:
                pieces.append((t, img.height))
                break
            if avail < 250 and not pieces:
                pieces.append(None)          # not enough room here: begin on a fresh sheet
                room = SHEET_H - BANNER_H - 2 * PAD
                continue
            c = cut_point(gray, t, t + avail)
            pieces.append((t, c))
            t = c
        real = [p for p in pieces if p]
        n = 0
        for p in pieces:
            if p is None:
                sh.new_sheet()
                continue
            n += 1
            label = f"Q{qn}" + (f"  ({n}/{len(real)})" if len(real) > 1 else "")
            sh.place_full(img.crop((0, p[0], img.width, p[1])), label, sub, qid, qn, f"{n}/{len(real)}")
    sh.save()
    (out_dir / "index.json").write_text(
        json.dumps({"paper_id": doc["paper_id"], "sheets": sh.count, "items": sh.items}, indent=1),
        encoding="utf-8")
    return sh.count, len(doc["questions"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("paper_id")
    ap.add_argument("--data", default="data")
    ap.add_argument("--dense", action="store_true",
                    help="two questions side by side at about half scale: about 2x fewer images")
    a = ap.parse_args()
    n, q = make_sheets(Path(a.data) / a.paper_id, DENSE_MIN_SCALE if a.dense else MIN_HALF_SCALE)
    print(f"{a.paper_id}: {q} questions on {n} sheets -> {a.data}/{a.paper_id}/tag_sheets/")
