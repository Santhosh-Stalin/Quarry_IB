"""IB question bank core: load spliced questions, filter them, track progress, build worksheets.

No MCP dependency here, so it can be tested on its own. ib_server.py wraps these functions
as MCP tools for Claude Desktop.
"""
import json
import re
import unicodedata
from datetime import date
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
TAXONOMY = ROOT / "taxonomy"
WORKSHEETS = ROOT / "worksheets"
PROGRESS = ROOT / "progress.json"

TAXONOMY_FILES = {"PHY": "physics-2025.json", "CHE": "chemistry-2025.json", "MAA": "math-aa.json"}
SKILL_FILES = {"PHY": "physics-skills-2025.json", "CHE": "chemistry-skills-2025.json", "MAA": "math-aa-skills.json"}
SESSION_NAME = {"M": "May", "N": "Nov"}
LINK_PROBLEMS = ("mark_scheme_missing", "ms_", "marks_mismatch", "no_marks_found", "answer_missing",
                 "mark_without_part_label", "topic_missing", "topic_invalid", "topic_part_")


# ---------------------------------------------------------------- loading

def _read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def topic_names(subject="PHY"):
    """{code: title} for topics and skills."""
    if subject not in TAXONOMY_FILES:   # a subject ingested before its topic list exists
        return {}
    names = {t["code"]: t["title"] for t in _read(TAXONOMY / TAXONOMY_FILES[subject])}
    names.update({t["code"]: t["title"] for t in _read(TAXONOMY / SKILL_FILES[subject])})
    return names


def list_topics(subject="PHY"):
    topics = _read(TAXONOMY / TAXONOMY_FILES[subject])
    skills = _read(TAXONOMY / SKILL_FILES[subject])
    return {
        "topics": [{"code": t["code"], "theme": t["theme"], "title": t["title"],
                    "hl_only": t["hl_only"]} for t in topics],
        "skills": [{"code": s["code"], "title": s["title"]} for s in skills],
    }


def load_questions():
    """Every spliced question, with paper-level fields added."""
    out = []
    if not DATA.exists():
        return out
    for d in sorted(DATA.iterdir()):
        f = d / "questions.json"
        if not f.exists():
            continue
        doc = _read(f)
        ms_text = {}
        for q in doc["questions"]:
            q = dict(q)
            if q.get("duplicate_of"):   # an exact copy of another question (see pipeline/dedupe.py)
                continue
            q.setdefault("language", "English")
            q["paper_id"] = doc["paper_id"]
            q["dir"] = str(d)
            q["subject_code"] = q["subject"]
            q["date_label"] = f'{SESSION_NAME.get(q["session"], q["session"])} {q["year"]} {q["timezone"]}'
            if q["language"] != "English":
                q["date_label"] += f' ({q["language"]})'
            q["paper_label"] = f'Paper {q["paper"]}'
            if q.get("paper_equiv"):    # old Paper 3 Section A: same kind of question as a 2025 Paper 1B
                q["paper_label"] = f'Paper 3 Section A (counts as {q["paper_equiv"]})'
            elif q.get("option"):
                q["paper_label"] = f'Paper 3 Option {q["option"]}'
            q["order_key"] = (int(q["year"]), 1 if q["session"] == "N" else 0)
            out.append(q)
    return out


def question_by_id(qid):
    for q in load_questions():
        if q["id"] == qid:
            return q
    raise KeyError(f"unknown question id: {qid}")


def problems_of(q):
    """Flags that mean the question may be wrong (not the soft 'topic_review' flag)."""
    return [f for f in q.get("flags", []) if f.startswith(LINK_PROBLEMS)]


# ---------------------------------------------------------------- progress

def load_progress():
    if PROGRESS.exists():
        return _read(PROGRESS)
    return {}


def mark_done(question_id, result, score=None, notes=""):
    question_by_id(question_id)  # validates the id
    if result not in ("correct", "partial", "wrong"):
        raise ValueError("result must be correct, partial or wrong")
    prog = load_progress()
    rec = prog.get(question_id, {"attempts": 0})
    rec.update({"status": "done" if result == "correct" else "needs_review",
                "attempts": rec["attempts"] + 1, "last_done": date.today().isoformat(),
                "result": result, "notes": notes})
    if score is not None:
        rec["score"] = score
    prog[question_id] = rec
    PROGRESS.write_text(json.dumps(prog, indent=1), encoding="utf-8")
    return rec


def get_progress(topic=None):
    prog = load_progress()
    qs = {q["id"]: q for q in load_questions()}
    rows = []
    for qid, rec in prog.items():
        q = qs.get(qid)
        if q is None or (topic and topic not in q.get("topics", [])):
            continue
        rows.append({"id": qid, **rec, "topics": q.get("topics", [])})
    stats = {}
    for r in rows:
        for t in r["topics"][:1]:  # count under the primary topic
            s = stats.setdefault(t, {"done": 0, "correct": 0, "partial": 0, "wrong": 0})
            s["done"] += 1
            s[r["result"]] += 1
    return {"records": rows, "by_primary_topic": stats}


# ---------------------------------------------------------------- searching

def selection(topic, exclude=None, subject="PHY"):
    """Normalise topic arguments to (include set, exclude set).

    `topic` may be one code ("A.1"), a list, or a whole theme letter ("A" = A.1 to A.5); `exclude`
    takes the same forms. Excluded codes are removed from the included set."""
    # theme codes expand over every subject's taxonomy (physics A-E, chemistry S/R never collide), so a theme
    # asked for in one subject is never read as "no filter"
    all_topics = [t for f in TAXONOMY_FILES.values() for t in _read(TAXONOMY / f)]

    def expand(x):
        out = set()
        for c in ([x] if isinstance(x, str) else list(x or [])):
            c = c.strip()
            if len(c) == 1 and c.isalpha():   # theme: "A" (physics), "S" or "R" (chemistry)
                out |= {t["code"] for t in all_topics if t["code"].startswith(c.upper())}
            elif len(c) == 2 and c[0].isalpha() and c[1].isdigit():   # chemistry "S1", "R3"
                out |= {t["code"] for t in all_topics if t["code"].startswith(c.upper() + ".")}
            elif c:
                out.add(c)
        return out
    inc = expand(topic) if topic else set()
    exc = expand(exclude) if exclude else set()
    return inc - exc, exc


def _on(topics, inc, exc):
    """True if a tag list touches an included topic and no excluded one."""
    s_ = set(topics)
    return bool(s_ & inc) and not (s_ & exc)


def _role(q, inc, exc):
    """How strongly a question belongs to the selection: primary (its main topic is included),
    secondary, or None (no included part, or a multiple-choice question that also tags an excluded topic)."""
    topics = q.get("topics", [])
    if q.get("parts"):
        if not any(_on(p.get("topics", []), inc, exc) for p in q["parts"]):
            return None
    elif not _on(topics, inc, exc):
        return None
    return "primary" if topics and topics[0] in inc else "secondary"


def _parts_for(q, codes):
    """Labels of the parts tagged with a topic or skill code (or any of a set of codes)."""
    codes = {codes} if isinstance(codes, str) else set(codes)
    return [p["label"] for p in q.get("parts", [])
            if codes & (set(p.get("topics", [])) | set(p.get("skills", [])))]


def on_topic_marks(q, inc, exc=frozenset()):
    """Marks on the selection. Written questions: the marks of the parts on it. Multiple choice has
    no parts, so a 1-mark question counts in full when it is on the selection."""
    if q.get("parts"):
        return sum(p["marks"] for p in q["parts"] if _on(p.get("topics", []), inc, exc))
    return q["marks"] if _on(q.get("topics", []), inc, exc) else 0


def on_topic_share(q, inc, exc=frozenset()):
    return on_topic_marks(q, inc, exc) / q["marks"] if q["marks"] else 0.0


def search_questions(topic=None, skill=None, papers=None, years=None, sessions=None, level=None,
                     text=None, include_secondary=True, progress_filter="all", sort="newest",
                     exclude_topics=None, language="English"):
    prog = load_progress()
    inc, exc = selection(topic, exclude_topics)
    if topic and not inc:
        return []      # an unknown topic must not turn into "no filter"
    rows = []
    for q in load_questions():
        if inc:
            role = _role(q, inc, exc)
            if role is None or (role == "secondary" and not include_secondary):
                continue
        else:
            role = None
        if skill and skill not in q.get("skills", []):
            continue
        if language and language.lower() != "any" and q["language"].lower() != language.lower():
            continue
        if papers and not ({q["paper"], q.get("paper_equiv")} & {str(p) for p in papers}):
            continue
        if years and int(q["year"]) not in {int(y) for y in years}:
            continue
        if sessions and q["session"] not in {s_.upper()[0] for s_ in sessions}:
            continue
        if level and q["level"] != level.upper():
            continue
        if text and text.lower() not in q.get("question_text", "").lower():
            continue
        st = prog.get(q["id"], {})
        if progress_filter == "unseen" and st:
            continue
        if progress_filter == "wrong_only" and st.get("result") not in ("wrong", "partial"):
            continue
        q["role"] = role
        rows.append(q)
    rows.sort(key=lambda q: (q["paper"], q["order_key"], q["question_number"]))
    if sort == "newest":
        rows.sort(key=lambda q: (q["paper"], tuple(-v for v in q["order_key"]), q["question_number"]))
    if inc:
        # most relevant first: primary matches, then the larger share of the question on the topic.
        # (stable sort, so newest-first order is kept within each group)
        rows.sort(key=lambda q: (q["role"] != "primary", -on_topic_share(q, inc, exc)))
    return rows


def summarize(q, topic=None, exclude=None):
    names = topic_names(q["subject_code"])
    inc, exc = selection(topic, exclude)
    return {
        "id": q["id"], "paper": q["paper_label"], "date": q["date_label"], "level": q["level"],
        "question_number": q["question_number"], "marks": q["marks"],
        "topics": [f"{c} {names.get(c, '')}".strip() for c in q.get("topics", [])],
        "skills": q.get("skills", []),
        "role": q.get("role"),
        "parts_on_topic": _parts_for(q, inc) if inc else [],
        "on_topic_marks": on_topic_marks(q, inc, exc) if inc else None,
        "on_topic_share": round(on_topic_share(q, inc, exc), 2) if inc else None,
        "type": q.get("type", "written"),
        "answer": q.get("answer"),
        "problems": problems_of(q),
        "text_preview": q.get("question_text", "")[:160],
    }


# ---------------------------------------------------------------- worksheet PDF

PAGE_W, PAGE_H = 595.0, 842.0
MARGIN = 40.0
CONTENT_W = PAGE_W - 2 * MARGIN
HEADER_H = 26.0
FOOTER_H = 28.0
IMG_ZOOM = 2.5  # the question PNGs were rendered at 2.5 px per pt

# Direction: exam paper, quiet. Black on white like an IB paper, thin rules, no filled blocks. The one accent
# (deep ink blue) marks the subject and nothing else. Type is built-in Helvetica: every viewer has it and it
# matches the sans of the IB's own papers. MUTED is 6:1 against white, so grey text passes AA in print.
INK = (0.07, 0.07, 0.08)
MUTED = (0.36, 0.36, 0.38)
ACCENT = (0.09, 0.24, 0.48)
RULE = (0.78, 0.78, 0.8)
SUBJECT_NAME = {"PHY": "Physics", "CHE": "Chemistry", "MAA": "Mathematics AA"}


class Sheet:
    """Tiny flow layout over PyMuPDF pages: header text, wrapped text, image slices."""

    def __init__(self, running_title, marker=""):
        self.doc = pymupdf.open()
        self.running_title = running_title
        self.marker = marker
        self.page = None
        self.y = 0.0
        self.new_page(header=False)   # the cover carries the title itself

    # -- pages
    def new_page(self, header=True):
        self.page = self.doc.new_page(width=PAGE_W, height=PAGE_H)
        if header:
            self.page.insert_text((MARGIN, 24), self.running_title, fontsize=8, fontname="helv", color=MUTED)
            if self.marker:
                w = pymupdf.get_text_length(self.marker, fontname="hebo", fontsize=8)
                self.page.insert_text((PAGE_W - MARGIN - w, 24), self.marker, fontsize=8, fontname="hebo",
                                      color=ACCENT)
            self.page.draw_line((MARGIN, 30), (PAGE_W - MARGIN, 30), color=RULE, width=0.5)
        self.y = MARGIN + HEADER_H - 6

    def finish(self):
        """Page numbers go in last, once the page count is known."""
        total = self.doc.page_count
        self.doc.set_metadata({"title": self.running_title, "subject": self.marker,
                               "creator": "IB Question Quarry", "producer": "PyMuPDF"})
        for n, page in enumerate(self.doc, 1):
            t = f"Page {n} of {total}"
            w = pymupdf.get_text_length(t, fontname="helv", fontsize=8)
            page.insert_text((PAGE_W - MARGIN - w, PAGE_H - 18), t, fontsize=8, fontname="helv", color=MUTED)

    @property
    def room(self):
        return PAGE_H - FOOTER_H - self.y

    def ensure(self, h):
        if h > self.room:
            self.new_page()

    # -- text
    def wrap(self, text, size, font="helv", width=CONTENT_W):
        words, lines, cur = text.split(), [], ""
        for w in words:
            trial = (cur + " " + w).strip()
            if pymupdf.get_text_length(trial, fontname=font, fontsize=size) <= width:
                cur = trial
            else:
                lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        return lines or [""]

    def text(self, text, size=10, font="helv", color=INK, gap=3, indent=0.0, width=None):
        width = (width or CONTENT_W) - indent
        for line in self.wrap(text, size, font, width):
            self.ensure(size + 3)
            self.page.insert_text((MARGIN + indent, self.y + size), line, fontsize=size,
                                  fontname=font, color=color)
            self.y += size + 3
        self.y += gap

    def space(self, h):
        self.y += h

    def rule(self):
        self.ensure(6)
        self.page.draw_line((MARGIN, self.y), (PAGE_W - MARGIN, self.y), color=RULE, width=0.5)
        self.y += 6

    def part_list(self, lines, size=8.5):
        """Parts and their topics under a question. A part on this worksheet has a bar and bold type, the others
        are grey, so the difference survives a black-and-white printer. lines is a list of (text, on_topic)."""
        for txt, on in lines:
            font = "hebo" if on else "helv"
            for k, ln in enumerate(self.wrap(txt, size, font, CONTENT_W - 10)):
                self.ensure(size + 4)
                if on:
                    self.page.draw_rect(pymupdf.Rect(MARGIN, self.y + 0.5, MARGIN + 2, self.y + size + 2),
                                        color=None, fill=INK)
                self.page.insert_text((MARGIN + 8 + (10 if k else 0), self.y + size), ln, fontsize=size,
                                      fontname=font, color=INK if on else MUTED)
                self.y += size + 3
        self.y += 4

    # -- decoration
    def banner(self, title, sub, facts, marker, total):
        """Cover: subject marker, title, four plain facts between rules, then name, date and score."""
        pg = self.page
        pg.draw_rect(pymupdf.Rect(MARGIN, 46, MARGIN + 30, 49), color=None, fill=ACCENT)
        y = 66.0
        pg.insert_text((MARGIN, y), marker, fontsize=10, fontname="hebo", color=ACCENT)
        y += 6
        for ln in self.wrap(title, 22, "hebo", CONTENT_W)[:2]:
            y += 26
            pg.insert_text((MARGIN, y), ln, fontsize=22, fontname="hebo", color=INK)
        self.y = y + 10
        self.text(sub, size=9, color=MUTED, gap=8)
        self.ensure(60)
        top = self.y
        pg = self.page
        pg.draw_line((MARGIN, top), (PAGE_W - MARGIN, top), color=INK, width=0.8)
        col = CONTENT_W / len(facts)
        for i, (big, small) in enumerate(facts):
            x = MARGIN + i * col
            pg.insert_text((x, top + 20), str(big), fontsize=15, fontname="hebo", color=INK)
            pg.insert_text((x, top + 33), small, fontsize=8, fontname="helv", color=MUTED)
        pg.draw_line((MARGIN, top + 42), (PAGE_W - MARGIN, top + 42), color=RULE, width=0.5)
        self.y = top + 56
        self.ensure(30)
        pg = self.page
        for label, x0, x1 in (("Name", MARGIN, MARGIN + 230), ("Date", MARGIN + 250, MARGIN + 390)):
            pg.insert_text((x0, self.y + 12), label, fontsize=9, fontname="hebo", color=MUTED)
            pg.draw_line((x0 + 32, self.y + 13), (x1, self.y + 13), color=RULE, width=0.7)
        sx = MARGIN + 410
        pg.insert_text((sx, self.y + 12), "Score", fontsize=9, fontname="hebo", color=MUTED)
        pg.draw_rect(pymupdf.Rect(sx + 34, self.y - 1, sx + 68, self.y + 15), color=INK, width=0.6)
        pg.insert_text((sx + 74, self.y + 12), f"/ {total}", fontsize=9, fontname="helv", color=INK)
        self.y += 32

    def section_bar(self, text, count_txt=""):
        self.ensure(60)
        self.space(10)
        self.page.insert_text((MARGIN, self.y + 12), text, fontsize=12, fontname="hebo", color=INK)
        if count_txt:
            w = pymupdf.get_text_length(count_txt, fontname="helv", fontsize=9)
            self.page.insert_text((PAGE_W - MARGIN - w, self.y + 12), count_txt, fontsize=9, fontname="helv",
                                  color=MUTED)
        self.page.draw_line((MARGIN, self.y + 19), (PAGE_W - MARGIN, self.y + 19), color=INK, width=1.0)
        self.y += 30

    def q_header(self, num, text, marks_txt, score_max):
        """A rule, the question number and source, then marks and a box to write the score in."""
        self.ensure(34)
        top = self.y
        pg = self.page
        pg.draw_line((MARGIN, top), (PAGE_W - MARGIN, top), color=INK, width=0.8)
        base = top + 17
        label = f"Question {num}"
        pg.insert_text((MARGIN, base), label, fontsize=11, fontname="hebo", color=INK)
        lw = pymupdf.get_text_length(label, fontname="hebo", fontsize=11)
        pg.insert_text((MARGIN + lw + 10, base), text, fontsize=8.5, fontname="helv", color=MUTED)
        x = PAGE_W - MARGIN
        tail = f"/ {score_max}"
        x -= pymupdf.get_text_length(tail, fontname="helv", fontsize=9)
        pg.insert_text((x, base), tail, fontsize=9, fontname="helv", color=INK)
        x -= 5 + 34
        pg.draw_rect(pymupdf.Rect(x, base - 12, x + 34, base + 3), color=INK, width=0.6)
        x -= 6 + pymupdf.get_text_length("Score", fontname="helv", fontsize=9)
        pg.insert_text((x, base), "Score", fontsize=9, fontname="helv", color=MUTED)
        x -= 16 + pymupdf.get_text_length(marks_txt, fontname="helv", fontsize=9)
        pg.insert_text((x, base), marks_txt, fontsize=9, fontname="helv", color=INK)
        self.y += 28

    # -- images
    def image(self, png_path, min_slice_pt=140):
        """Place a question image at content width, slicing at blank rows if it is taller than a page."""
        src = pymupdf.open(png_path)
        pdf = pymupdf.open("pdf", src.convert_to_pdf())
        pix = pymupdf.Pixmap(png_path)
        scale = CONTENT_W / pix.width
        rows = self._blank_rows(pix)
        top = 0
        total = pix.height
        while top < total:
            avail_px = int(max(self.room, 0) / scale)
            if avail_px < min_slice_pt / scale and top < total:
                self.new_page()
                avail_px = int(self.room / scale)
            if total - top <= avail_px:
                cut = total
            else:
                cut = self._best_cut(rows, top, top + avail_px, int(min_slice_pt / scale))
            h = (cut - top) * scale
            rect = pymupdf.Rect(MARGIN, self.y, MARGIN + CONTENT_W, self.y + h)
            f = pdf[0].rect.width / pix.width  # converted page size is in pt, not pixels
            self.page.show_pdf_page(rect, pdf, 0, clip=pymupdf.Rect(0, top * f, pix.width * f, cut * f))
            self.y += h + 4
            top = cut
            if top < total:
                self.new_page()
                self.text("(question continued)", size=8, color=MUTED, gap=2)
        pix = None

    def image_height(self, png_path):
        """Height in pt this image will take at content width."""
        pix = pymupdf.Pixmap(png_path)
        return pix.height * CONTENT_W / pix.width

    def ensure_block(self, head_h, png_path):
        """Keep a question together: start a new page if the whole thing would fit on one page
        but not in the space left here. Taller ones just need room for their first slice."""
        cap = PAGE_H - FOOTER_H - (MARGIN + HEADER_H - 6)
        img_h = self.image_height(png_path)
        need = head_h + (img_h if head_h + img_h <= cap else 220)
        self.ensure(need)

    @staticmethod
    def _blank_rows(pix):
        n, stride = pix.height, pix.width * pix.n
        s = pix.samples
        return [not s[i * stride:(i + 1) * stride].strip(b"\xff") for i in range(n)]

    @staticmethod
    def _best_cut(blank, lo, hi, min_len):
        """Where to cut an image that is taller than the room left. Cutting at the last blank row can fall between two
        lines of one sentence, or between a fraction's numerator and its bar. A part or paragraph break is a wider
        gap, so the widest gap in the lower part of the window wins; the last blank row is the fallback."""
        start = lo + min_len
        window_from = max(start, hi - int((hi - lo) * 0.45))
        best, best_len, y = None, 0, hi - 1
        while y > start:
            if blank[y]:
                end = y
                while y > start and blank[y - 1]:
                    y -= 1
                run = end - y + 1
                if y >= window_from and run > best_len:
                    best, best_len = (y + end) // 2, run
            y -= 1
        if best is not None and best_len >= 6:
            return best
        for y in range(hi - 1, lo + min_len, -1):
            if blank[y]:
                return y
        return hi


# ---------------------------------------------------------------- parts that depend on other parts
# Trimming a question to one topic can drop a part that a kept part relies on ("using your answer to (a)", "hence").
# Those parts are put back as given context: the part as it was asked, with its mark scheme answer, not scored.

_REF_ONE = r"(?:\([a-h]\)\s*(?:\([ivx]+\))?|\([ivx]+\))"
_REF = re.compile(r"(?i)\b(?:in|to|from|of|using|use|parts?)\s+(?:parts?\s+)?(" + _REF_ONE +
                  r"(?:\s*(?:,|and/or|and|or|&)\s*" + _REF_ONE + r")*)")
_HENCE = re.compile(r"(?i)(?<!and )\bhence\b")


_NUM = re.compile(r"(?<![\w.])\d+(?:[.,]\d+)?")
# constants, unit factors and atomic masses: two parts both using one of these says nothing about a dependency
_COMMON_NUMBERS = {
    "9.8", "9.81", "6.67", "8.31", "1.60", "1.6", "3.00", "6.63", "1.38", "6.02", "8.99", "5.67", "1.66", "9.11",
    "1.67", "1.673", "1.675", "4.18", "2.99", "8.85", "1.26", "3.14", "273", "298", "100", "1000", "3600", "931.5",
    "931", "22.7", "1.00", "1.0", "2.0", "0.5", "0.50", "1.5", "180", "360", "365", "96500", "96485",
    "1.01", "12.01", "14.01", "16.00", "18.02", "22.99", "24.31", "26.98", "28.09", "30.97", "32.07", "35.45",
    "39.10", "40.08", "44.01", "55.85", "63.55", "65.38", "79.90", "107.87", "126.90"}


def _telling_numbers(text):
    """Numbers specific enough that seeing the same one in two places probably isn't a coincidence."""
    text = re.sub(r"\[\s*\d+\s*(?:max)?\s*\]", " ", unicodedata.normalize("NFKC", text or ""))
    out = set()
    for m in _NUM.findall(text):
        n = m.replace(",", ".")
        digits = n.replace(".", "").lstrip("0")
        if n in _COMMON_NUMBERS or len(digits) < 2 or ("." not in n and len(digits.rstrip("0")) < 3):
            continue
        out.add(n)
    return out


def _number_dependencies(q):
    """{part label: earlier parts whose answer it silently reuses}: a number that first appears in an earlier part's
    mark scheme, isn't given in the question, and turns up again in this part's mark scheme."""
    ms = q.get("mark_scheme_text") or {}
    given, first_seen, deps = _telling_numbers(q.get("question_text")), {}, {}
    for p in q.get("parts") or []:
        lab = p["label"]
        mine = _telling_numbers(ms.get(lab)) - given
        deps[lab] = {first_seen[n] for n in mine if n in first_seen}
        for n in mine:
            first_seen.setdefault(n, lab)
    return deps


def part_dependencies(q):
    """{part label: set of earlier part labels it relies on}, read from the question text. If the text can't be
    split into its parts, every part is assumed to rely on all earlier ones: showing too much is the safe error."""
    parts = q.get("parts") or []
    labels = [p["label"] for p in parts]
    chunks = re.split(r"\[\s*\d+\s*\]", q.get("question_text", ""))[:-1]
    if len(chunks) != len(parts):
        return {lab: set(labels[:i]) for i, lab in enumerate(labels)}
    deps, reused = {}, _number_dependencies(q)
    for i, (lab, text) in enumerate(zip(labels, chunks)):
        found, explicit = set(), False
        for m in _REF.finditer(text):
            letter = lab.split("(")[0]
            for ref in re.findall(_REF_ONE, m.group(1), flags=re.I):
                bits = re.findall(r"\(([a-z]+)\)", ref.lower())
                if re.fullmatch(r"[a-h]", bits[0]):
                    letter = bits[0]
                    sub_ = bits[1] if len(bits) > 1 else None
                else:
                    sub_ = bits[0]
                explicit = True
                target = f"{letter}({sub_})" if sub_ else letter
                found |= {e for e in labels[:i] if e == target or (not sub_ and e.startswith(letter + "("))}
        if i and not explicit and _HENCE.search(text):
            found.add(labels[i - 1])
        deps[lab] = found | reused.get(lab, set())
    return deps


def context_parts(q, keep):
    """Labels of dropped parts that the kept parts need, following chains ((c) needs (b), (b) needs (a))."""
    parts = q.get("parts") or []
    kept = {p["label"] for p in parts if keep(p) or not p.get("removable")}
    deps = part_dependencies(q)
    need, todo = set(), list(kept)
    while todo:
        for d in deps.get(todo.pop(), ()):
            if d not in kept and d not in need:
                need.add(d)
                todo.append(d)
    return need


def _answer_box_top(img, a_px, b_px):
    """First long horizontal rule inside the rows a_px..b_px (the top of the answer box), or b_px."""
    dark = img.crop((0, a_px, img.width, b_px)).convert("L").point(lambda v: 1 if v < 160 else 0)
    data, w = dark.tobytes(), img.width
    for y in range(b_px - a_px):
        if data[y * w:(y + 1) * w].count(1) > 0.6 * w:
            return a_px + max(y - 2, 0)
    return b_px


def _given_answer(q, part, width):
    """The mark scheme row for a part, under a label, as an image `width` px wide."""
    from PIL import Image as PILImage, ImageDraw, ImageFont
    rows, lay, ms = q.get("mark_scheme_rows") or {}, q.get("mark_scheme_layout"), q.get("mark_scheme_images")
    row = None
    if ms and lay and part["label"] in rows:
        src = PILImage.open(Path(q["dir"]) / ms[0]).convert("RGB")
        a, b = rows[part["label"]]
        row = src.crop((0, int(a * lay["zoom"]), src.width, min(int(b * lay["zoom"]), src.height)))
        row = row.resize((int(width * 0.9), max(int(row.height * width * 0.9 / row.width), 1)))
    size = max(int(width / 58), 14)
    try:
        font = ImageFont.load_default(size=size)
    except TypeError:
        font = ImageFont.load_default()
    name = _part_label(part["label"])
    text = (f"Given: the answer to {name}, from the mark scheme. You do not need to work this out." if row
            else f"{name} is needed for a later part. Its answer could not be found; check the full mark scheme.")
    head = size + 22
    out = PILImage.new("RGB", (width, head + (row.height + 12 if row else 0)), "white")
    x = int(width * 0.05)
    ImageDraw.Draw(out).text((x, 8), text, fill=(23, 61, 122), font=font)
    if row:
        out.paste(row, (x, head))
    return out


def _merge(ranges, gap=1.0):
    out = []
    for a, b in sorted(ranges):
        if out and a <= out[-1][1] + gap:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def _snap_to_blank(removed, q, keep, png, reach=30.0):
    """Mathematics only: a fraction or integral sticks out above and below the line that carries it, so
    cutting at the line leaves slivers behind. Grow each removed range to the nearest blank band, without
    entering the region of a part that stays."""
    from PIL import Image as PILImage
    zoom = q.get("image_zoom", 2.5)
    img = PILImage.open(png).convert("L").point(lambda v: 255 if v < 230 else 0)
    ink = [img.crop((0, y, img.width, y + 1)).getbbox() is not None for y in range(img.height)]
    stays = [(p["y0"], p["y1"]) for p in q["parts"] if "y0" in p and keep(p)]

    def white(row):
        """Is this row inside a white band of 2 pt or more (counted on both sides of it)?"""
        if ink[row]:
            return False
        lo = hi = row
        while lo > 0 and not ink[lo - 1] and row - lo < 6:
            lo -= 1
        while hi < len(ink) - 1 and not ink[hi + 1] and hi - row < 6:
            hi += 1
        return hi - lo + 1 >= 5

    def edge(y, step, limit):
        """y itself if it already lies in white space, else the first white band going outward."""
        row = min(max(int(round(y * zoom)), 0), len(ink) - 1)
        while 0 < row < len(ink) - 1 and (limit - row / zoom) * step > 0 and not white(row):
            row += step
        return row / zoom

    out = []
    for a, b in removed:
        top = max([a - reach] + [y1 for y0, y1 in stays if y0 < a])
        bottom = min([b + reach] + [y0 for y0, y1 in stays if y1 > b])
        out.append((min(a, edge(a, -1, top)), max(b, edge(b, 1, bottom))))
    return out


def _kept_ranges(q, keep, png=None):
    """(y0, y1) ranges of the question image to keep when trimming parts: everything except the own
    text and answer boxes of the parts for which keep(part) is false, and the lead-in of a part whose
    sub-parts are all dropped. Shared context (stem, graphs, diagrams) is never removed."""
    removed = []
    by_letter = {}
    for p in q["parts"]:
        by_letter.setdefault(p["label"].split("(")[0], []).append(p)
        if not keep(p) and p.get("removable") and "y0" in p:
            removed.append((p["y0"], p["y1"]))
    for ps in by_letter.values():
        if all(not keep(p) and p.get("removable") for p in ps):
            lead = next((p for p in ps if "lead_y0" in p), None)
            if lead and lead["lead_y0"] >= 14:   # never remove the line carrying the question number
                removed.append((lead["lead_y0"], lead["lead_y1"]))
    if png and q.get("subject") == "MAA":
        removed = _snap_to_blank(removed, q, keep, png)
    kept, y = [], 0.0
    for a_, b_ in _merge(removed):
        if a_ - y > 6:
            kept.append((y, a_))
        y = max(y, b_)
    if q["image_height_pt"] - y > 6:
        kept.append((y, q["image_height_pt"]))
    return kept, bool(removed)


def _stack_rows(png, zoom, ranges, out_path, gap_px=14):
    """Crop pixel rows of an image by pt ranges and stack them, with a small gap between pieces."""
    from PIL import Image as PILImage
    src = PILImage.open(png).convert("RGB")
    pieces = []
    for a, b in ranges:
        a_px, b_px = max(int(round(a * zoom)), 0), min(int(round(b * zoom)), src.height)
        if b_px > a_px:
            pieces.append(src.crop((0, a_px, src.width, b_px)))
    if not pieces:
        return None
    gaps = gap_px * (len(pieces) - 1)
    out = PILImage.new("RGB", (src.width, sum(p.height for p in pieces) + gaps), "white")
    y = 0
    for piece in pieces:
        out.paste(piece, (0, y))
        y += piece.height + gap_px
    out.save(out_path)
    return out_path


def _stack_with_context(q, png, kept, context, out_path, gap_px=14):
    """Like _stack_rows, but each context part loses its empty answer box and gains its answer."""
    from PIL import Image as PILImage
    src = PILImage.open(png).convert("RGB")
    zoom = q.get("image_zoom", 2.5)
    px = lambda v: min(max(int(round(v * zoom)), 0), src.height)
    ctx = sorted((p for p in q["parts"] if p["label"] in context and "y0" in p), key=lambda p: p["y0"])
    pieces = []
    for a, b in kept:
        y = a
        for p in ctx:
            if not (a - 1 <= p["y0"] < b):
                continue
            top, end = max(p["y0"], y), min(p["y1"], b)
            box = _answer_box_top(src, px(top), px(end))
            if box > px(y):
                pieces.append(src.crop((0, px(y), src.width, box)))
            pieces.append(_given_answer(q, p, src.width))
            y = end
        if px(b) - px(y) > 6:
            pieces.append(src.crop((0, px(y), src.width, px(b))))
    if not pieces:
        return None
    out = PILImage.new("RGB", (src.width, sum(p.height for p in pieces) + gap_px * (len(pieces) - 1)), "white")
    y = 0
    for piece in pieces:
        out.paste(piece, (0, y))
        y += piece.height + gap_px
    out.save(out_path)
    return out_path


def trimmed_question_image(q, keep, tmp):
    """The question image with the parts for which keep(part) is false removed. Returns
    (path, trimmed?). Falls back to the full image for multiple choice, or when part positions
    aren't available."""
    full = Path(q["dir"]) / q["question_images"][0]
    if not q.get("parts") or "image_height_pt" not in q or not any("y0" in p for p in q["parts"]):
        return full, False
    context = context_parts(q, keep)
    kept, removed_any = _kept_ranges(q, lambda p: keep(p) or p["label"] in context, full)
    if not removed_any and not context:
        return full, False
    tmp.mkdir(parents=True, exist_ok=True)
    out_path = tmp / f'{q["id"]}.png'
    if context:
        out = _stack_with_context(q, full, kept, context, out_path)
    else:
        out = _stack_rows(full, q.get("image_zoom", 2.5), kept, out_path)
    return (out, True) if out else (full, False)


def trimmed_markscheme_image(q, keep, tmp):
    """Mark scheme header plus only the rows for the parts that are kept."""
    full = Path(q["dir"]) / q["mark_scheme_images"][0]
    rows, lay = q.get("mark_scheme_rows"), q.get("mark_scheme_layout")
    if not rows or not lay or any(p["label"] not in rows for p in q["parts"]):
        return full
    labels = [p["label"] for p in q["parts"] if keep(p) and p["label"] in rows]
    if not labels or len(labels) == len(rows):
        return full
    ranges = [(0.0, lay["header_pt"])] + [tuple(rows[lab]) for lab in labels]
    tmp.mkdir(parents=True, exist_ok=True)
    return _stack_rows(full, lay["zoom"], _merge(ranges), tmp / f'{q["id"]}_ms.png', gap_px=0) or full


def _part_label(label):
    """'c(i)' -> '(c)(i)', 'b' -> '(b)'."""
    return "(" + label.replace("(", ")(") if "(" in label else f"({label})"


def _fmt_marks(n):
    return f"{n} mark" + ("" if n == 1 else "s")


def _topic_label(code, names):
    return f"{code} {names.get(code, '')}".strip()


def _section_of(q, inc, exc, order):
    """The included topic a question mainly belongs to (most on-topic marks; ties by syllabus order)."""
    if q.get("parts"):
        w = {}
        for p in q["parts"]:
            if _on(p.get("topics", []), inc, exc):
                for c in p["topics"]:
                    if c in inc:
                        w[c] = w.get(c, 0) + p["marks"]
        if w:
            return max(w, key=lambda c: (w[c], -order[c]))
    return next((c for c in q.get("topics", []) if c in inc), sorted(inc, key=order.get)[0])


def _selection_label(inc, exc, names):
    themes = {c.split(".")[0] for c in inc}
    if len(inc) > 1 and len(themes) == 1:
        label = f"Unit {next(iter(themes))} ({', '.join(sorted(inc))})"
    else:
        label = ", ".join(_topic_label(c, names) for c in sorted(inc))
    return label + (f", without {', '.join(sorted(exc))}" if exc else "")


def build_worksheet(topic, papers=None, years=None, sessions=None, level=None,
                    mark_scheme="back", progress_filter="all", sort="newest",
                    include_secondary=True, title=None, out_name=None, max_questions=None,
                    on_topic_parts_only=False, exclude_topics=None, max_marks=None,
                    time_minutes=None, minutes_per_mark=1.5, language="English"):
    """Build a PDF worksheet of every question on a topic, a list of topics, or a whole theme.

    `topic` is one code ("A.1"), a list (["A.1", "A.2"]) or a theme letter ("A" = A.1 to A.5);
    `exclude_topics` removes some (topic="A", exclude_topics=["A.4", "A.5"] is Unit A without A.4
    and A.5). With several topics the worksheet has one section per topic.

    Each question shows which part tests which topic and skill. mark_scheme: "back" (answers section
    at the end), "inline" (under each question) or "none". on_topic_parts_only: trim each written
    question to the parts on the selection (shared context such as graphs and diagrams is kept, and the
    mark scheme is trimmed to match). Even without it, parts on an excluded topic are always cut out.
    Questions are ranked primary matches first, then by how much of the question is on the topic.
    """
    if mark_scheme not in ("back", "inline", "none"):
        raise ValueError("mark_scheme must be back, inline or none")
    inc, exc = selection(topic, exclude_topics)
    if not inc:
        raise ValueError("no topics selected")
    names = {c: t for subject in TAXONOMY_FILES for c, t in topic_names(subject).items()}   # codes differ by subject
    order = {c: i for i, c in enumerate(sorted(inc))}
    rows = search_questions(topic=sorted(inc), exclude_topics=sorted(exc), papers=papers, years=years,
                            sessions=sessions, level=level, include_secondary=include_secondary,
                            progress_filter=progress_filter, sort=sort, language=language)
    # size limits: a mark budget and/or a time budget (IB pace is about 1.5 minutes per mark)
    cap = None
    if max_marks:
        cap = max_marks
    if time_minutes:
        t = int(time_minutes / minutes_per_mark)
        cap = t if cap is None else min(cap, t)
    if cap is not None:
        # fill the budget as fully as possible; among equally full choices prefer the best-ranked questions
        ms = [on_topic_marks(q, inc, exc) if (on_topic_parts_only and q.get("parts")) else q["marks"]
              for q in rows]
        best = {0: (0, [])}   # marks used -> (rank penalty, chosen indices)
        for i, m in enumerate(ms):
            for used, (pen, ch) in list(best.items()):
                u = used + m
                if m > 0 and u <= cap and (u not in best or pen + i < best[u][0]):
                    best[u] = (pen + i, ch + [i])
        rows = [rows[i] for i in best[max(best)][1]]
    if max_questions:
        rows = rows[:max_questions]
    if not rows:
        raise ValueError(f"no questions found for {_selection_label(inc, exc, names)} with these filters")
    multi = len(inc) > 1
    sec = {q["id"]: _section_of(q, inc, exc, order) for q in rows}
    if multi:   # one section per topic, in syllabus order (stable: the ranking is kept inside each)
        rows.sort(key=lambda q: order[sec[q["id"]]])

    paper_txt = ", ".join(f"Paper {p}" for p in (papers or sorted({q["paper"] for q in rows})))
    label = _selection_label(inc, exc, names)
    title = title or f"{label}: {paper_txt}"
    tmp = WORKSHEETS / ".tmp"
    on_marks = sum(on_topic_marks(q, inc, exc) for q in rows)
    total_marks = sum(q["marks"] for q in rows)
    subj = " / ".join(sorted({SUBJECT_NAME.get(q["subject_code"], q["subject_code"]) for q in rows}))
    lvl = " and ".join(sorted({q["level"] for q in rows}))
    marker = f"{subj} {lvl}"
    sheet = Sheet(title, marker)

    work_marks = on_marks if on_topic_parts_only else total_marks
    est_minutes = round(work_marks * minutes_per_mark)
    topics_txt = ", ".join(_topic_label(c, names) for c in sorted(inc))
    built = f"Built {date.today().isoformat()}"
    sheet.banner(title, built if title.startswith(topics_txt) else f"{topics_txt}  ·  {built}",
                 [(len(rows), "questions"), (work_marks, "marks"),
                  (f"~{est_minutes} min" if est_minutes < 120 else f"~{est_minutes / 60:.1f} h", "suggested time"),
                  (on_marks, "marks on topic")], marker, work_marks)
    if not on_topic_parts_only and total_marks != on_marks:
        sheet.text(f"{total_marks - on_marks} of the {total_marks} marks are other topics (see the part list "
                   "under each question).", size=9, color=MUTED, gap=2)
    if exc:
        sheet.text(f"Left out: {', '.join(_topic_label(c, names) for c in sorted(exc))}. Questions that "
                   "also have parts on these topics are shown without those parts.", size=9, color=MUTED, gap=2)
    if on_topic_parts_only:
        sheet.text("Each written question is trimmed to its parts on these topics; graphs and diagrams that "
                   "those parts need are kept. Part letters are the originals.", size=9, color=MUTED, gap=2)
    sheet.text("Each part is listed under its question with its topic. A bar and bold type mark the parts on this "
               "worksheet; the others are grey and carry their own topic or skill.", size=9, color=MUTED, gap=6)
    sheet.rule()

    answers, section_counts, current = [], {}, None
    for i, q in enumerate(rows, 1):
        new_section = None
        if multi and sec[q["id"]] != current:
            current = sec[q["id"]]
            n_in = sum(1 for r in rows if sec[r["id"]] == current)
            new_section = (_topic_label(current, names), f"{n_in} question{'s' if n_in != 1 else ''}")
        section_counts[sec[q["id"]]] = section_counts.get(sec[q["id"]], 0) + 1

        # which parts of a written question to keep
        keep = None
        if q.get("parts"):
            if on_topic_parts_only:
                keep = lambda p: _on(p.get("topics", []), inc, exc)
            elif any(set(p.get("topics", [])) & exc for p in q["parts"]):
                keep = lambda p: not (set(p.get("topics", [])) & exc)
        trimmed = False
        img = Path(q["dir"]) / q["question_images"][0]
        if keep:
            img, trimmed = trimmed_question_image(q, keep, tmp)
        shown = [p for p in q.get("parts", []) if (not trimmed) or keep(p) or not p.get("removable")]
        given = context_parts(q, keep) if trimmed else set()
        n_lines = len(shown) if q.get("type") != "mcq" else len(q["topics"])
        if new_section:
            # a section heading is only drawn where its first question fits with it, never alone at a page bottom
            sheet.ensure_block(70 + 52 + n_lines * 12, img)
            sheet.section_bar(*new_section)
        sheet.ensure_block(52 + n_lines * 12, img)
        role = "main topic" if q["role"] == "primary" else "secondary topic"
        on_q = on_topic_marks(q, inc, exc)
        shown_marks = sum(p["marks"] for p in shown) if q.get("parts") else q["marks"]
        if trimmed:
            marks_txt = _fmt_marks(shown_marks) + (" on topic" if on_topic_parts_only else "")
        elif on_q != q["marks"]:
            marks_txt = f"{_fmt_marks(q['marks'])}  ({on_q} on topic)"
        else:
            marks_txt = _fmt_marks(q["marks"])
        sheet.q_header(i, f'{q["paper_label"]}  ·  {q["date_label"]}  ·  {q["level"]}  ·  Q{q["question_number"]}',
                       marks_txt, shown_marks)
        if q.get("type") == "mcq":
            sheet.part_list([(f"{_topic_label(c, names)}" + ("   (on this worksheet)" if c in inc else ""), c in inc)
                             for c in q["topics"]])
        else:
            lines = []
            for p in shown:
                tags = [_topic_label(c, names) for c in p.get("topics", [])]
                tags += [f"Skill {_topic_label(c, names)}" for c in p.get("skills", [])]
                on_p = _on(p.get("topics", []), inc, exc)
                part = "" if p["label"] == "-" else _part_label(p["label"]) + " "
                lines.append((f'{part}[{p["marks"]}]  '
                              + "  |  ".join(tags), on_p))
            for p in q.get("parts", []):
                if p["label"] in given:
                    lines.append((f'{_part_label(p["label"])}  included with its answer, because a later part needs '
                                  'it. Not scored.', False))
            if trimmed:
                lines.append(("Other parts that are not on this worksheet are left out.", False))
            sheet.part_list(lines)
        sheet.text(f'This question is a {role} match.', size=8, color=MUTED, gap=2)
        sheet.image(img)
        if mark_scheme == "inline":
            _answer_block(sheet, q, i, keep if trimmed else None, tmp)
        else:
            answers.append((i, q, keep if trimmed else None))
        sheet.space(8)

    if mark_scheme == "back" and answers:
        sheet.new_page()
        sheet.text("Answers", size=16, font="hebo", color=INK, gap=2)
        sheet.rule()
        for i, q, keep in answers:
            _answer_block(sheet, q, i, keep, tmp)

    WORKSHEETS.mkdir(exist_ok=True)
    themes = {c.split(".")[0] for c in inc}
    base = (f"Unit_{next(iter(themes))}" if multi and len(themes) == 1 else "_".join(sorted(inc))).replace(".", "")
    if exc:
        base += "_no_" + "_".join(sorted(exc)).replace(".", "")
    safe = (out_name or f"{base}_{'-'.join(map(str, papers or ['all']))}_worksheet").replace(" ", "_")
    safe = Path(safe).name   # a caller-supplied name must not leave worksheets/
    path = WORKSHEETS / (safe if safe.endswith(".pdf") else safe + ".pdf")
    sheet.finish()
    sheet.doc.save(path)
    sheet.doc.close()
    if tmp.exists():
        for f in tmp.glob("*.png"):
            f.unlink()
        tmp.rmdir()
    return {
        "path": str(path), "questions": len(rows), "total_marks": total_marks,
        "on_topic_marks": on_marks, "trimmed_to_topic": on_topic_parts_only,
        "suggested_minutes": est_minutes,
        "topics": sorted(inc), "excluded": sorted(exc), "questions_per_topic": section_counts,
        "list": [summarize(q, sorted(inc), sorted(exc)) for q in rows],
        "warnings": [{"id": q["id"], "problems": problems_of(q)} for q in rows if problems_of(q)],
    }


def _answer_block(sheet, q, n, keep, tmp):
    head = f'{n}.  ({q["paper_label"]}, {q["date_label"]}, original Q{q["question_number"]})'
    if q.get("type") == "mcq":
        sheet.text(f'{head}:  {q.get("answer") or "(answer missing)"}', size=10, font="hebo", gap=3)
        return
    ms = q.get("mark_scheme_images")
    if ms:
        img = trimmed_markscheme_image(q, keep, tmp) if keep else Path(q["dir"]) / ms[0]
        sheet.ensure_block(28, img)   # a mark scheme that fits on one page is not split across two
        sheet.text(head + ":  mark scheme", size=10, font="hebo", gap=2)
        sheet.image(img)
    else:
        sheet.ensure(60)
        sheet.text(head + ":  mark scheme", size=10, font="hebo", gap=2)
        sheet.text("(mark scheme image missing)", size=9, color=MUTED)
