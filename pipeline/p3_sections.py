"""Old Paper 3 (2021-2024): mark Section A (data-based and experimental questions) and the option sections.

The 2025 course has no Paper 3: its data and experimental-skills questions moved into Paper 1B. So the
Section A questions of an old Paper 3 are the same kind of question as a 2025 Paper 1B, and are given
`paper_equiv = "1B"` so a search for Paper 1B finds them too. Section B (the options, e.g. Relativity) has
no 2025 counterpart: those questions stay Paper 3, keep their option letter, and are tagged to 2025 topics
where the content survived (the rest is legacy-only).

Section B starts at the first page that carries the heading "Option A -" (page 1 only lists the options).
"""
import json
import re
from pathlib import Path

import pymupdf

HEADING = re.compile(r"^Option ([A-D]) [—–-]")


def annotate(paper_id, pdf, data):
    doc = pymupdf.open(pdf)
    heads = []   # (page index, option letter)
    for pno, page in enumerate(doc):
        if pno < 2:
            continue
        for b in page.get_text("dict")["blocks"]:
            for l in b.get("lines", []):
                text = "".join(s["text"] for s in l["spans"]).strip()
                m = HEADING.match(text)
                if m and l["bbox"][0] < 80:
                    heads.append((pno, m.group(1)))
    f = Path(data) / paper_id / "questions.json"
    d = json.loads(f.read_text(encoding="utf-8"))
    if not heads:
        d["paper_flags"].append("p3_sections_not_found")
    first_b = heads[0][0] if heads else None
    for q in d["questions"]:
        first = min(q["source_pages"]) - 1
        if first_b is not None and first >= first_b:
            q["section"] = "B"
            q["option"] = [c for p, c in heads if p <= first][-1]
            q.pop("paper_equiv", None)
        else:
            q["section"] = "A"
            q["paper_equiv"] = "1B"
    f.write_text(json.dumps(d, indent=2), encoding="utf-8")
    a = [q for q in d["questions"] if q["section"] == "A"]
    return {"section_a": len(a), "section_a_marks": sum(q["marks"] for q in a),
            "options": sorted({q.get("option") for q in d["questions"] if q["section"] == "B"})}
