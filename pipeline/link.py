"""Link spliced questions to their mark scheme entries and report mismatches.

Reads data/<paper_id>/questions.json and markscheme.json, matches each question's parts
({"label": "a(i)", "marks": 2}) to the mark scheme entries with the same label, writes the
links back into questions.json, and writes data/<paper_id>/link_report.json.

Flags (added to question["flags"]):
  mark_scheme_missing          no mark scheme rows at all for the question
  ms_part_missing:<label>      a question part has no mark scheme row
  ms_extra_part:<label>        a mark scheme row has no matching question part
  marks_mismatch:<label>:q=<n>/ms=<n>
  ms_marks_missing:<label>     the mark scheme row had no [n] total

Usage:
  python link.py --paper-id PHY-HL-2025-N-P2-TZ3 --out data
"""
import argparse
import json
from pathlib import Path


def link(paper_id, out_root):
    out_dir = Path(out_root) / paper_id
    qpath = out_dir / "questions.json"
    qdoc = json.loads(qpath.read_text(encoding="utf-8"))
    mdoc = json.loads((out_dir / "markscheme.json").read_text(encoding="utf-8"))
    ms_by_q = {m["question_number"]: m for m in mdoc["questions"]}

    report = {"paper_id": paper_id, "problems": [], "linked": 0, "questions": len(qdoc["questions"])}
    for q in qdoc["questions"]:
        q["flags"] = [f for f in q["flags"] if not f.startswith(("mark_scheme_missing", "ms_", "marks_mismatch"))]
        ms = ms_by_q.get(q["question_number"])
        if ms is None:
            q["flags"].append("mark_scheme_missing")
            report["problems"].append({"id": q["id"], "problem": "mark_scheme_missing"})
            continue

        ms_entries = {e["label"]: e for e in ms["entries"]}
        q_parts = {p["label"]: p for p in q["parts"]}
        problems = []
        for label, p in q_parts.items():
            e = ms_entries.get(label)
            if e is None:
                problems.append(f"ms_part_missing:{label}")
            elif e["marks"] is None:
                problems.append(f"ms_marks_missing:{label}")
            elif e["marks"] != p["marks"]:
                problems.append(f'marks_mismatch:{label}:q={p["marks"]}/ms={e["marks"]}')
        for label in ms_entries:
            if label not in q_parts:
                problems.append(f"ms_extra_part:{label}")

        q["mark_scheme_images"] = [ms["image"]]
        q["mark_scheme_rows"] = {e["label"]: [e["y0"], e["y1"]] for e in ms["entries"]}
        q["mark_scheme_layout"] = {"header_pt": ms["header_pt"], "height_pt": ms["height_pt"],
                                   "zoom": ms["zoom"]}
        q["mark_scheme_text"] = {e["label"]: e["text"] for e in ms["entries"]}
        q["flags"] += problems
        report["problems"] += [{"id": q["id"], "problem": p} for p in problems]
        if not problems:
            report["linked"] += 1

    qpath.write_text(json.dumps(qdoc, indent=2, ensure_ascii=False), encoding="utf-8")
    (out_dir / "link_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--paper-id", required=True)
    ap.add_argument("--out", default="data")
    a = ap.parse_args()
    r = link(a.paper_id, a.out)
    print(f'{r["linked"]}/{r["questions"]} questions fully linked')
    for p in r["problems"]:
        print(" ", p["id"], p["problem"])
