"""Build the Physics 2025 topic list from the official IB guide text.

Reads 'Physics, 2025.pdf' (syllabus pages), splits it into the 24 subtopics A.1 to E.5, and
keeps each subtopic's first-level content points (the 'Students should understand/be able to'
bullets), split into standard-level content and HL-only additions.

Output: taxonomy/physics-2025.json (machine use) and taxonomy/physics-2025.md (compact, for
putting in a categorizing prompt).

Usage:
  python build_taxonomy.py "Physics, 2025.pdf" --out taxonomy
"""
import argparse
import json
import re
from pathlib import Path

import pymupdf

THEMES = {
    "A": "Space, time and motion", "B": "The particulate nature of matter",
    "C": "Wave behaviour", "D": "Fields", "E": "Nuclear and quantum physics",
}
# Topics taught only at HL (guide Table 4, three dots)
HL_ONLY = {"A.4", "A.5", "B.4", "D.4", "E.2"}
FIRST_PAGE, LAST_PAGE = 39, 65          # 1-based syllabus-content pages (A.1 to E.5)
FOOTER = re.compile(r"^(Syllabus content|Physics guide|\d{1,3})$")
HEAD = re.compile(r"^([A-E])\.(\d) (\S.*)$")
LEVEL = re.compile(r"^(Standard level and higher level|Additional higher level): (\d+) hours?$")
STOP = re.compile(r"^(Guidance|Linking questions|Guiding questions|Understandings|"
                  r"Applications and skills|Students should (understand|be able to):?)$")


def page_lines(doc):
    lines = []
    for pn in range(FIRST_PAGE - 1, LAST_PAGE):
        for ln in doc[pn].get_text().splitlines():
            ln = ln.strip()
            if ln and not FOOTER.match(ln):
                lines.append(ln)
    return lines


def split_topics(lines):
    """Return {code: (title, [lines])}. A heading line is only trusted if it is the next known
    code in order (A.1, A.2 ...), so running text that mentions a topic can't start a new one."""
    order = [f"{t}.{n}" for t, counts in zip("ABCDE", (5, 5, 5, 4, 5)) for n in range(1, counts + 1)]
    out, cur, idx = {}, None, 0
    for ln in lines:
        m = HEAD.match(ln)
        if m and idx < len(order) and f"{m.group(1)}.{m.group(2)}" == order[idx]:
            cur = order[idx]
            out[cur] = (m.group(3).strip(), [])
            idx += 1
            continue
        if cur:
            out[cur][1].append(ln)
    return out


def first_level_bullets(lines):
    """First-level bullets only ('•'), as {'sl': [...], 'hl': [...]} by the hours headings."""
    section, res = "sl", {"sl": [], "hl": []}
    cur = None
    for ln in lines:
        m = LEVEL.match(ln)
        if m:
            section = "hl" if m.group(1).startswith("Additional") else "sl"
            cur = None
            continue
        if ln == "•":
            cur = []
            res[section].append(cur)
            continue
        if ln == "◦" or STOP.match(ln):
            cur = None
            continue
        if cur is not None:
            cur.append(ln)
    return {k: [" ".join(b)[:140] for b in v if b] for k, v in res.items()}


def build(pdf_path):
    doc = pymupdf.open(pdf_path)
    topics = split_topics(page_lines(doc))
    out = []
    for code, (title, lines) in topics.items():
        b = first_level_bullets(lines)
        hl_only = code in HL_ONLY
        out.append({
            "code": code, "theme": THEMES[code[0]], "title": title,
            "hl_only": hl_only,
            "content_sl": [] if hl_only else b["sl"],
            "content_hl": b["sl"] + b["hl"] if hl_only else b["hl"],
        })
    return out


def to_markdown(topics):
    md = ["# Physics 2025 syllabus topics (from the official IB guide)\n"]
    theme = None
    for t in topics:
        if t["theme"] != theme:
            theme = t["theme"]
            md.append(f"\n## {t['code'][0]}. {theme}\n")
        tag = " (HL only)" if t["hl_only"] else ""
        md.append(f"### {t['code']} {t['title']}{tag}")
        for c in t["content_sl"]:
            md.append(f"- {c}")
        for c in t["content_hl"]:
            md.append(f"- [HL] {c}")
        md.append("")
    return "\n".join(md)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("--out", default="taxonomy")
    a = ap.parse_args()
    topics = build(a.pdf)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "physics-2025.json").write_text(json.dumps(topics, indent=2, ensure_ascii=False), encoding="utf-8")
    (out / "physics-2025.md").write_text(to_markdown(topics), encoding="utf-8")
    for t in topics:
        print(t["code"], t["title"], "| SL pts", len(t["content_sl"]), "| HL pts", len(t["content_hl"]))
