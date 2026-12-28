"""Work out what an IB paper PDF is from its cover page, so people can add files with any name.

identify(pdf) reads the first pages and returns subject, level, paper, year, session and whether it is a
question paper or a mark scheme. pair() matches question papers with their mark schemes. stage() copies
matched pairs into the folder layout bulk_ingest.py expects (<root>/<year>/<May|November>/<name>.pdf).

Only English papers of the three subjects Quarry knows are accepted. Anything else comes back with a plain
reason ("not a paper Quarry knows", "no mark scheme") instead of an error.
"""
import re
import shutil
from pathlib import Path

import pymupdf

SUBJECTS = {
    "Physics": ("PHY", "Physics"),
    "Chemistry": ("CHE", "Chemistry"),
    "Mathematics: analysis and approaches": ("MAA", "Mathematics_analysis_and_approaches"),
}
SEP = r"[\s|]*"
HEADING = re.compile(r"(Physics|Chemistry|Mathematics:[\s|]+analysis[\s|]+and[\s|]+approaches)" + SEP + r"(Higher|Standard)(?:[\s|]+level)?"
                     + SEP + r"Paper (1A|1B|1|2|3)(?:\s*[\u2013-]\s*Section ([AB]))?\b", re.I)
SESSION = re.compile(r"\b(May|November) (20\d\d)\b")
CODE = re.compile(r"\b(\d{4})\s*[–−-]\s*(\d{3,4})(M?)\b")      # 2225 - 6707  /  2225 - 6707M
EXAM_CODE = re.compile(r"\b([MN])(\d\d)/\d/\w+/([HS])P(\w+)/ENG/TZ(\d)/XX(/M)?")  # M23/5/MATHX/HP1/ENG/TZ1/XX/M
DATE = re.compile(r"\b(\d{1,2}) (January|February|March|April|May|June|July|August|September|October|November|December) (20\d\d)\b")
# an exam sat in April or June still belongs to the May session, one sat in October or December to November
SESSION_OF_MONTH = {"March": "May", "April": "May", "May": "May", "June": "May",
                    "October": "November", "November": "November", "December": "November"}
ZONES = re.compile(r"Zone A\s+(\w+)\s+Zone B\s+(\w+)\s+Zone C\s+(\w+)")


def identify(pdf):
    """Return a dict describing the PDF, or {"file": ..., "problem": "<reason>"} when it is not a paper Quarry can use."""
    pdf = Path(pdf)
    try:
        doc = pymupdf.open(pdf)
    except Exception:
        return {"file": pdf, "problem": "this file could not be opened as a PDF"}
    try:
        lines = []
        for i in range(min(3, len(doc))):
            lines += [re.sub(r"\s+", " ", l).strip() for l in doc[i].get_text().split("\n") if l.strip()]
        text = " | ".join(lines)
        pages = len(doc)
    finally:
        doc.close()
    m = HEADING.search(text)
    if not m:
        return {"file": pdf, "problem": "not an English IB paper for Physics, Chemistry or Mathematics: analysis and approaches"}
    subject = next(k for k in SUBJECTS if k.lower() == re.sub(r"[\s|]+", " ", m.group(1)).lower())
    level = "HL" if m.group(2).lower() == "higher" else "SL"
    paper = m.group(3).upper() + (m.group(4).upper() if m.group(4) and m.group(3) == "1" else "")
    ms = bool(re.search(r"\bMarkscheme\b", " | ".join(lines[:14]))) or bool(re.search(r"/XX/M\b", text))
    code = CODE.search(text)
    exam = EXAM_CODE.search(text)
    sess = SESSION.search(text)
    date = DATE.search(text)
    zones = ZONES.search(text)
    if exam:
        session, year = {"M": "May", "N": "November"}[exam.group(1)], "20" + exam.group(2)
    elif sess:
        session, year = sess.group(1), sess.group(2)
    elif date and date.group(2) in SESSION_OF_MONTH:
        session, year = SESSION_OF_MONTH[date.group(2)], date.group(3)
    else:
        return {"file": pdf, "problem": "could not find the exam session on the cover"}
    return {
        "file": pdf, "kind": "markscheme" if ms else "paper", "subject": subject,
        "subject_code": SUBJECTS[subject][0], "folder_name": SUBJECTS[subject][1],
        "level": level, "paper": paper, "year": year, "session": session, "pages": pages,
        "code": f"{code.group(1)}-{code.group(2)}" if code else None,
        "tz": exam.group(5) if exam else _tz_from_name(pdf),
        "tz_source": "cover" if exam else ("filename" if _tz_from_name(pdf) else None),
        "when": _when(date, text),
    }


def _tz_from_name(pdf):
    """The cover of many papers does not name the time zone, but the file name often does: Physics_paper_1A_TZ3_HL.pdf."""
    m = re.search(r"(?<![A-Za-z])TZ\s*[_-]?([0-3])(?!\d)", Path(pdf).name, re.I)
    return m.group(1) if m else None


MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]


def _when(date, text):
    """Sort key for when a paper was sat: (year, month, day, morning=0/afternoon=1), or None when the cover has no date."""
    if not date:
        return None
    part = re.search(r"\((morning|afternoon)\)", text)
    return (int(date.group(3)), MONTHS.index(date.group(2)), int(date.group(1)), 1 if part and part.group(1) == "afternoon" else 0)


def _family(paper):
    return paper[0]          # 1A and 1B are both "Paper 1" on a mark scheme cover


def _group_key(i):
    return (i["subject_code"], i["level"], i["paper"], i["year"], i["session"])


def pair(infos):
    """Match question papers with mark schemes. Returns (jobs, problems): jobs are dicts with paper, markscheme, tz."""
    good = [i for i in infos if "problem" not in i]
    problems = [(i["file"], i["problem"]) for i in infos if "problem" in i]
    papers = [i for i in good if i["kind"] == "paper"]
    schemes = [i for i in good if i["kind"] == "markscheme"]
    # a May session has several time zones; the cover only says which when an exam code is printed, so otherwise
    # the papers of one kind and session are numbered in the order they were sat
    groups = {}
    for p in papers:
        groups.setdefault(_group_key(p), []).append(p)
    for key, grp in groups.items():
        if all(p["tz"] for p in grp):
            continue
        grp.sort(key=lambda p: (p["when"] or (), p["code"] or ""))
        if grp[0]["session"] == "November" and len(grp) == 1:
            grp[0]["tz"] = grp[0]["tz"] or "0"
            grp[0]["tz_source"] = grp[0]["tz_source"] or "single"
            continue
        # the mark schemes of older papers print their time zone, so the n-th paper takes the n-th zone they name
        zones = sorted({s["tz"] for s in schemes if s["tz"] and _group_key(s)[:1] + _group_key(s)[1:2] + _group_key(s)[3:]
                        == key[:1] + key[1:2] + key[3:] and _family(s["paper"]) == _family(key[2])})
        if len(zones) == len(grp):
            for p, z in zip(grp, zones):
                if not p["tz"]:
                    p["tz"], p["tz_source"] = z, "markscheme"
        else:
            used = {p["tz"] for p in grp if p["tz"]}
            spare = iter(t for t in "123" if t not in used)
            for p in grp:
                if not p["tz"]:
                    p["tz"], p["tz_source"] = next(spare, "1"), "guess"
    jobs, taken = [], set()
    for p in sorted(papers, key=lambda p: str(p["file"])):
        match = next((s for s in schemes if id(s) not in taken and s["code"] and s["code"] == p["code"]), None)
        if not match:
            same = [s for s in schemes if id(s) not in taken and _group_key(s)[:2] == _group_key(p)[:2]
                    and _family(s["paper"]) == _family(p["paper"]) and _group_key(s)[3:] == _group_key(p)[3:]]
            exact = [s for s in same if s["tz"] == p["tz"]] if any(s["tz"] for s in same) else []
            match = exact[0] if len(exact) == 1 else (same[0] if len(same) == 1 and len(groups[_group_key(p)]) == 1 else None)
        if match:
            taken.add(id(match))
            # a paper's own mark scheme often prints its time zone (an exam code ending /TZ3/XX/M): trust that over a guess
            if p.get("tz_source") == "guess" and match["tz"]:
                p["tz"], p["tz_source"] = match["tz"], "markscheme"
            jobs.append({"paper": p, "markscheme": match, "tz": p["tz"], "tz_guessed": p.get("tz_source") == "guess"})
        else:
            problems.append((p["file"], "no mark scheme for this paper yet (add the mark scheme PDF too)"))
    for s in schemes:
        if id(s) not in taken:
            problems.append((s["file"], "mark scheme without its question paper"))
    return jobs, problems


def target_name(info, tz, markscheme=False):
    """The file name bulk_ingest.py reads: Physics_paper_2__TZ1_SL.pdf (or ..._markscheme.pdf)."""
    zone = f"TZ{tz}_" if tz != "0" else ""
    return f'{info["folder_name"]}_paper_{info["paper"]}__{zone}{info["level"]}{"_markscheme" if markscheme else ""}.pdf'


def stage(jobs, root):
    """Copy matched pairs into root/<year>/<session>/ with the names bulk_ingest.py expects. Returns the staged paths."""
    root = Path(root)
    out = []
    for j in jobs:
        p = j["paper"]
        folder = root / p["year"] / p["session"]
        folder.mkdir(parents=True, exist_ok=True)
        for info, ms in ((p, False), (j["markscheme"], True)):
            dest = folder / target_name(p, j["tz"], ms)
            shutil.copyfile(info["file"], dest)
            out.append(dest)
    return out
