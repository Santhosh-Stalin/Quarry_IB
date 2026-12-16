"""Find questions that are exactly the same question, with no AI and no fuzzy matching.

Two questions count as duplicates only when ALL of these are identical:
  - same subject, level and language (a translation is never a duplicate of the English paper; an SL and an HL copy are kept on purpose: the HL one may have extra parts)
  - the same question text (whitespace-normalised), the same parts with the same marks, the same answer
  - the same rendered image, byte for byte
Anything that matches on text but not on the image (for example a different graph) is only reported.

By default this only reports. With --apply the older copy is marked `duplicate_of: <kept id>` in
questions.json; the search and worksheet tools then skip it. Nothing is deleted from disk, and
--undo clears the marks. Of a group, the newest paper is kept (ties: the first id).

  python pipeline/dedupe.py [--data data] [--apply | --undo]
"""
import argparse
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path


def norm(text):
    return re.sub(r"\s+", " ", text or "").strip().lower()


def load(data):
    out = []
    for f in sorted(Path(data).glob("*/questions.json")):
        doc = json.loads(f.read_text(encoding="utf-8"))
        for q in doc["questions"]:
            out.append((f, doc, q))
    return out


def image_hash(f, q):
    return hashlib.md5((f.parent / q["question_images"][0]).read_bytes()).hexdigest()


def find(data):
    rows = load(data)
    by_text = defaultdict(list)
    for f, doc, q in rows:
        key = (q["subject"], q["level"], q.get("language", "English"), norm(q["question_text"]),
               tuple((p["label"], p["marks"]) for p in q["parts"]), q.get("answer"))
        by_text[key].append((f, doc, q))
    exact, near = [], []
    for key, items in by_text.items():
        if len(items) < 2 or len(key[3]) < 40:   # too little text to say anything (figure-only questions)
            continue
        by_img = defaultdict(list)
        for it in items:
            by_img[image_hash(it[0], it[2])].append(it)
        for grp in by_img.values():
            if len(grp) > 1:
                exact.append(grp)
        if len(by_img) > 1:
            near.append([it[2]["id"] for it in items])
    return rows, exact, near


def newest_first(item):
    q = item[2]
    return (-int(q["year"]), 0 if q["session"] == "N" else 1, q["id"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--undo", action="store_true")
    a = ap.parse_args()
    rows, exact, near = find(a.data)
    if a.undo:
        for f, doc, q in rows:
            q.pop("duplicate_of", None)
        for f in {f for f, _, _ in rows}:
            doc = next(d for ff, d, _ in rows if ff == f)
            f.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
        print("cleared all duplicate marks")
        return
    marked = 0
    for grp in exact:
        grp.sort(key=newest_first)
        keep = grp[0][2]["id"]
        print(f"exact duplicates, keeping {keep}:", ", ".join(g[2]["id"] for g in grp[1:]))
        if a.apply:
            for _, _, q in grp[1:]:
                q["duplicate_of"] = keep
                marked += 1
    for ids in near:
        print("same text, different image (kept, not duplicates):", ", ".join(ids))
    if a.apply:
        for f in {f for f, _, _ in rows}:
            doc = next(d for ff, d, _ in rows if ff == f)
            f.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"{len(exact)} exact groups, {len(near)} text-only matches" + (f"; marked {marked}" if a.apply else " (report only; use --apply)"))


if __name__ == "__main__":
    main()
