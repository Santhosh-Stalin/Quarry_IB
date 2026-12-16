"""Prepare question batches for topic tagging, and apply the tags back.

The tagging itself is done by Claude in a Claude Code session (one-time job per paper):
  1. `prep` writes data/<paper>/categorize_batch.json: question text, mark scheme text and,
     for multiple-choice papers, a soft hint from the question's position in the paper.
  2. Claude reads a batch (opening the question image when the text is thin) and writes
     data/<paper>/topics.json:
       Multiple choice: {"<id>": {"topics": ["A.2"], "confidence": "high|medium|low", "note": "..."}}
       Written:         {"<id>": {"confidence": "...", "note": "...",
                                  "parts": {"a(i)": {"topics": ["A.2"], "skills": ["T3"]}, ...}}}
     Every part gets its own topics (2025 syllabus codes) and skills (Tools T1-T3, Inquiry I1-I3).
  3. `apply` checks every code against the topic and skill lists, writes each part's topics,
     skills and topic_level, derives the question's topics (most marks first) and a
     `topic_review` flag (medium/low confidence or any problem) into questions.json.

Usage:
  python categorize.py prep  --data data [--paper PHY-HL-2025-N-P1A-TZ3]
  python categorize.py apply --data data [--paper ...] --taxonomy taxonomy
"""
import argparse
import json
import re
from pathlib import Path

TAXONOMY_FILES = {"PHY": "physics-2025.json", "CHE": "chemistry-2025.json", "MAA": "math-aa.json"}
SKILL_FILES = {"PHY": "physics-skills-2025.json", "CHE": "chemistry-skills-2025.json", "MAA": "math-aa-skills.json"}
LEGACY = "legacy-only"   # content that is not in the 2025 syllabus (see taxonomy/crosswalk-draft.md)
MAX_TEXT, MAX_MS = 1500, 1200

# Position hint for Paper 1A (questions run in syllabus theme order). Boundaries move a few
# questions between papers, so these ranges are only a prior, from two papers (Nov 2025
# TZ3 and TZ1): where they disagreed the hint names both themes.
P1A_HINT = [
    (1, 9, "A"), (10, 16, "B"), (17, 17, "B or C"), (18, 23, "C"), (24, 25, "C or D"),
    (26, 31, "D"), (32, 32, "D or E"), (33, 40, "E"),
]


def p1a_hint(n):
    for lo, hi, theme in P1A_HINT:
        if lo <= n <= hi:
            return f"Paper 1A question {n}: probably theme {theme} (soft hint, the question wins)"
    return None


def paper_dirs(data, paper):
    root = Path(data)
    return [root / paper] if paper else sorted(p for p in root.iterdir() if (p / "questions.json").exists())


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def prep(data, paper):
    for d in paper_dirs(data, paper):
        doc = load(d / "questions.json")
        batch = []
        for q in doc["questions"]:
            item = {
                "id": q["id"], "level": q["level"], "paper": q["paper"],
                "question_number": q["question_number"], "marks": q["marks"],
                "text": q.get("question_text", "")[:MAX_TEXT],
                "image": str(d / q["question_images"][0]),
            }
            if q.get("type") == "mcq":
                item["correct_answer"] = q.get("answer")
                hint = p1a_hint(q["question_number"]) if q["id"].startswith("PHY-") else None
                if hint:
                    item["hint"] = hint
            else:
                ms = q.get("mark_scheme_text", {})
                item["mark_scheme"] = " | ".join(f"{k}: {v}" for k, v in ms.items())[:MAX_MS]
                item["parts"] = [f'{p["label"]}[{p["marks"]}]' for p in q["parts"]]
            batch.append(item)
        (d / "categorize_batch.json").write_text(
            json.dumps(batch, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"{d.name}: {len(batch)} questions -> categorize_batch.json")


def apply(data, paper, taxonomy_dir):
    for d in paper_dirs(data, paper):
        topics_path = d / "topics.json"
        if not topics_path.exists():
            print(f"{d.name}: no topics.json yet")
            continue
        subject = d.name.split("-")[0]
        tdir = Path(taxonomy_dir)
        tax = {t["code"]: t for t in load(tdir / TAXONOMY_FILES[subject])}
        skills = {t["code"]: t for t in load(tdir / SKILL_FILES[subject])}
        tags = load(topics_path)
        doc = load(d / "questions.json")
        review, missing = [], []
        for q in doc["questions"]:
            q["flags"] = [f for f in q["flags"] if not f.startswith("topic_")]
            t = tags.get(q["id"])
            if not t:
                missing.append(q["id"])
                q["flags"].append("topic_missing")
                continue
            problems = []
            part_tags = t.get("parts", {})
            if q["parts"]:
                # written question: every part carries its own topics and skills
                weight, sweight = {}, {}
                for p in q["parts"]:
                    pt = part_tags.get(p["label"])
                    if pt is None:
                        problems.append(f"topic_part_missing:{p['label']}")
                        continue
                    codes, sk = pt.get("topics", []), pt.get("skills", [])
                    bad = [c for c in codes if c not in tax and c != LEGACY] + [c for c in sk if c not in skills]
                    if bad:
                        problems.append(f"topic_invalid_code:{p['label']}:" + ",".join(bad))
                    if not codes and not sk:
                        problems.append(f"topic_part_empty:{p['label']}")
                    p["topics"] = [c for c in codes if c in tax or c == LEGACY]
                    p["skills"] = [c for c in sk if c in skills]
                    p["topic_level"] = ("HL-only topic" if p["topics"]
                                        and all(tax[c]["hl_only"] for c in p["topics"] if c in tax)
                                        and any(c in tax for c in p["topics"]) else "core")
                    for c in p["topics"]:
                        weight[c] = weight.get(c, 0) + p["marks"]
                    for c in p["skills"]:
                        sweight[c] = sweight.get(c, 0) + p["marks"]
                extra = [k for k in part_tags if k not in {p["label"] for p in q["parts"]}]
                problems += [f"topic_unknown_part:{k}" for k in extra]
                # question-level tags are derived from the parts, heaviest (most marks) first
                q["topics"] = sorted(weight, key=lambda c: (-weight[c], c))
                q["skills"] = sorted(sweight, key=lambda c: (-sweight[c], c))
                q["topic_marks"] = weight
            else:
                codes, sk = t.get("topics", []), t.get("skills", [])
                bad = [c for c in codes if c not in tax and c != LEGACY] + [c for c in sk if c not in skills]
                if bad:
                    problems.append("topic_invalid_code:" + ",".join(bad))
                if not codes and not sk and not t.get("note"):   # skill-only or nature-of-science questions are fine if explained
                    problems.append("topic_empty")
                q["topics"] = [c for c in codes if c in tax or c == LEGACY]
                q["skills"] = [c for c in sk if c in skills]
            if q["level"] == "SL" and any(tax[c]["hl_only"] for c in q["topics"] if c in tax):
                problems.append("topic_hl_only_on_sl_paper")
            q["flags"] += problems
            q["topic_confidence"] = t.get("confidence")
            if t.get("original"):   # old-syllabus topic of a pre-2025 paper, e.g. "6.1 Circular motion"
                q["original_topic"] = t["original"]
            if t.get("note"):
                q["topic_note"] = t["note"]
            if problems:  # medium/low confidence tags are accepted by the user
                q["flags"].append("topic_review")
                review.append((q["id"], t.get("confidence"), q["topics"], problems or t.get("note", "")[:90]))
        (d / "questions.json").write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"{d.name}: tagged {len(doc['questions']) - len(missing)}/{len(doc['questions'])}, "
              f"{len(review)} to review, {len(missing)} missing")
        for r in review:
            print("   review:", r)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["prep", "apply"])
    ap.add_argument("--data", default="data")
    ap.add_argument("--paper")
    ap.add_argument("--taxonomy", default="taxonomy")
    a = ap.parse_args()
    prep(a.data, a.paper) if a.cmd == "prep" else apply(a.data, a.paper, a.taxonomy)
