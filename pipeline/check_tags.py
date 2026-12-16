"""Mechanical second opinion on topic tags: does the question text look like the topic it was tagged with?

Each of the 24 topics is a bag of words from its title and the guide's content points. A question's
text is scored against every topic (rare words count more), and the tagged topics are compared with
the ranking. This knows nothing about physics, so it is only a cross-check: where it disagrees with a
tag, a person (or Claude) should look. It cannot confirm a tag, only find ones worth a second look.

Usage:
  python check_tags.py [paper_id ...] [--data data] [--taxonomy taxonomy] [--top 3]
"""
import argparse
import json
import math
import re
from collections import Counter
from pathlib import Path

STOP = set("""the and for that with this from are was were has have had not but its into than then them
their there these those what which when where who whom how why can will would could should may might must
shall about above below between both each few more most other some such only own same too very just also
one two three four five six per using used use given shown show state calculate determine explain suggest
outline describe estimate deduce identify draw find value values question mark marks answer paper time
point points following correct statement statements true false graph diagram figure table""".split())


def tokens(text):
    out = []
    for w in re.findall(r"[a-z][a-z\-]{2,}", text.lower()):
        if w in STOP:
            continue
        for suf in ("ing", "ed", "es", "s"):
            if w.endswith(suf) and len(w) - len(suf) >= 4:
                w = w[: -len(suf)]
                break
        out.append(w)
    return out


def build_index(tax_path):
    topics = json.loads(Path(tax_path).read_text(encoding="utf-8"))
    docs = {}
    for t in topics:
        text = " ".join([t["title"]] * 3 + t["content_sl"] + t["content_hl"])
        docs[t["code"]] = set(tokens(text))
    df = Counter(w for d in docs.values() for w in d)
    idf = {w: math.log(1 + len(docs) / c) for w, c in df.items()}
    return docs, idf


def rank(text, docs, idf):
    qt = set(tokens(text))
    scores = {c: sum(idf[w] for w in qt if w in d) for c, d in docs.items()}
    return sorted(scores, key=lambda c: -scores[c]), scores


def check_paper(pdir, docs, idf, top):
    doc = json.loads((pdir / "questions.json").read_text(encoding="utf-8"))
    n = agree = 0
    flagged = []
    for q in doc["questions"]:
        tags = [t for t in q.get("topics", []) if t in docs]
        if not tags:
            continue
        order, scores = rank(q.get("question_text", ""), docs, idf)
        n += 1
        best = order[:top]
        ok = tags[0] in best or (q.get("parts") and any(t in best for t in tags))
        if ok:
            agree += 1
        else:
            flagged.append((q["question_number"], tags, order[:3], q.get("question_text", "")[:70]))
    return n, agree, flagged


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("papers", nargs="*")
    ap.add_argument("--data", default="data")
    ap.add_argument("--taxonomy", default="taxonomy")
    ap.add_argument("--top", type=int, default=3)
    a = ap.parse_args()
    index = {}

    def index_for(name):   # one TF-IDF index per subject, built when first needed
        subj = name.split("-")[0]
        if subj not in index:
            files = {"PHY": "physics-2025.json", "CHE": "chemistry-2025.json"}
            index[subj] = build_index(Path(a.taxonomy) / files[subj])
        return index[subj]

    dirs = [Path(a.data) / p for p in a.papers] or sorted(
        d for d in Path(a.data).iterdir() if (d / "questions.json").exists()
        and not d.name.startswith("MAA-"))   # formulae extract as noise, so there is no text to compare
    tn = ta = 0
    for d in dirs:
        docs, idf = index_for(d.name)
        n, agree, flagged = check_paper(d, docs, idf, a.top)
        if not n:
            continue
        tn += n
        ta += agree
        print(f"{d.name:26} {agree}/{n} tagged topics are in the text's top {a.top}")
        for qn, tags, order, snippet in flagged:
            print(f"     Q{qn}: tagged {tags}  text points to {order}  | {snippet!r}")
    print(f"\nall papers checked: {ta}/{tn} agree ({100 * ta / max(tn, 1):.0f}%)")
