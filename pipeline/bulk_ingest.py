"""Ingest every paper in a folder tree: splice questions, splice mark schemes, link them, report.

Expected layout:  <root>/<year>/<May|November>/Physics_paper_<1A|1B|2>_<TZn>_<HL|SL>[_markscheme].pdf
The year comes from the folder name, the session from the sub-folder, the rest from the file name.
Skipped (and listed in the report): French/Spanish translations, anything not matching the pattern,
papers with no mark scheme, and papers already in data/ (use --force to redo them).

One bad paper never stops the run: errors are recorded per paper and the next paper is processed.
Afterwards papers of the same type (subject, level, paper) are compared with each other: their
question counts and mark totals should agree, so an outlier is flagged without needing a table of
expected totals.

Usage:
  python bulk_ingest.py "Test papers/2025" --data data
  python bulk_ingest.py "Test papers/2025" --only May --paper 1A --force
"""
import argparse
import hashlib
import json
import re
import sys
import time
import traceback
from argparse import Namespace
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import link  # noqa: E402
import markscheme  # noqa: E402
import mcq  # noqa: E402
import ms_math  # noqa: E402
import p3_sections  # noqa: E402
import splicer  # noqa: E402

SUBJECTS = {"Physics": "PHY", "Chemistry": "CHE", "Mathematics_analysis_and_approaches": "MAA"}
SESSIONS = {"May": "M", "November": "N"}
# 2025: Physics_paper_1A_TZ1_HL.pdf   2024: Physics_paper_1__TZ1_HL.pdf (May), Physics_paper_1__HL.pdf (Nov, no zone)
NAME = re.compile(r"^(?P<subject>[A-Za-z_]+?)_paper_(?P<paper>1A|1B|1|2|3)_{1,2}(?:(?P<tz>TZ\d)_)?(?P<level>HL|SL)"
                  r"(?P<ms>_markscheme)?(?:_(?P<lang>French|Spanish))?(?:\.[0-9a-f]{1,4})?\.pdf$")
LANG_CODE = {"French": "FR", "Spanish": "ES"}
LANG_NAME = {"FR": "French", "ES": "Spanish"}
# A translated question paper (2025 May TZ2: ..._HL_French.pdf) is a separate paper whose id ends in -FR / -ES.
# IB publishes no translated mark scheme: it is marked with the English one.


def discover(root, languages=("English",)):
    """Return (jobs, skipped). A job is a question paper with its mark scheme."""
    root = Path(root)
    papers, schemes, skipped = {}, {}, []
    for f in sorted(root.rglob("*.pdf")):
        session_dir = f.parent.name
        year = f.parent.parent.name
        m = NAME.match(f.name)
        if not m or session_dir not in SESSIONS or not year.isdigit() or m["subject"] not in SUBJECTS:
            why = "translation" if re.search(r"French|Spanish", f.name) else "name or folder not recognised"
            skipped.append((str(f.relative_to(root)), why))
            continue
        lang = m["lang"] or "English"
        if not m["ms"] and lang not in languages and "all" not in languages:
            skipped.append((str(f.relative_to(root)), "translation"))
            continue
        # the old single multiple-choice Paper 1 is filed as 1A so it shares the multiple-choice tools
        key = (SUBJECTS[m["subject"]], m["level"], year, SESSIONS[session_dir],
               "1A" if m["paper"] == "1" and SUBJECTS[m["subject"]] != "MAA" else m["paper"], m["tz"] or "TZ0")
        if m["ms"]:
            schemes[key] = f
        else:
            if lang != "English":
                key = key[:5] + (f"{key[5]}-{LANG_CODE[lang]}",)
            papers[key] = f
    jobs = []
    for key, pdf in sorted(papers.items()):
        base = key[:5] + (key[5].split("-")[0],)   # a translation uses the English mark scheme
        if base not in schemes:
            skipped.append((str(pdf.relative_to(root)), "no mark scheme"))
            continue
        jobs.append((key, pdf, schemes[base]))
    english = {k[:5] + (k[5].split("-")[0],) for k in papers}
    for key, pdf in schemes.items():
        if key not in english:
            skipped.append((str(pdf.relative_to(root)), "mark scheme without a question paper"))
    return jobs, skipped


def paper_id(key):
    subject, level, year, session, paper, tz = key
    return f"{subject}-{level}-{year}-{session}-P{paper}-{tz}"


def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_sources(data):
    f = Path(data) / "_sources.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def save_sources(data, sources):
    (Path(data) / "_sources.json").write_text(json.dumps(sources, indent=2), encoding="utf-8")


def ingest_one(key, pdf, ms_pdf, data):
    subject, level, year, session, paper, tz = key
    args = Namespace(subject=subject, level=level, year=year, session=session, paper=paper, tz=tz,
                     out=str(data), expected=0)
    pid = paper_id(key)
    t0 = time.time()
    if paper == "1A":
        manifest, paper_flags = mcq.run(str(pdf), str(ms_pdf), args)
        problems = [f"{q['id'][-4:]}:{f}" for q in manifest for f in q["flags"]]
        linked = sum(1 for q in manifest if q.get("answer"))
    else:
        manifest, paper_flags = splicer.splice(str(pdf), args)
        (ms_math if subject == "MAA" else markscheme).splice_markscheme(str(ms_pdf), pid, str(data))
        rep = link.link(pid, str(data))
        problems = [f"{p['id'].rsplit('-', 1)[-1]}:{p['problem']}" for p in rep["problems"]]
        linked = rep["linked"]
    lang = LANG_NAME.get(tz.partition("-")[2], "English")
    base_tz = tz.partition("-")[0]
    f = Path(data) / pid / "questions.json"
    doc = json.loads(f.read_text(encoding="utf-8"))
    for q in doc["questions"]:
        q["language"] = lang
        q["timezone"] = base_tz
    f.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
    if paper == "3" and lang == "English" and subject != "MAA":   # old options paper: Section A counts as 1B, Section B stays Paper 3 by option
        paper_flags = list(paper_flags) + [f"p3 {p3_sections.annotate(pid, pdf, data)}"]
    return {
        "paper_id": pid, "level": level, "paper": paper, "session": session, "tz": tz,
        "questions": len(manifest), "marks": sum(q["marks"] for q in manifest),
        "linked": linked, "paper_flags": paper_flags, "problems": problems,
        "seconds": round(time.time() - t0, 1),
    }


def copy_tags(data):
    """A translated paper has the same questions and parts as its English twin, so it gets the same tags
    (and, for old Paper 3, the same section/option). No AI involved."""
    done = []
    for d in sorted(Path(data).glob("???-*-*-*-*-*-??")):
        pid = d.name
        if not (d / "questions.json").exists() or (d / "topics.json").exists():
            continue
        en = d.parent / pid.rsplit("-", 1)[0]
        if not (en / "topics.json").exists():
            continue
        topics = json.loads((en / "topics.json").read_text(encoding="utf-8"))
        old, new = en.name + "-Q", pid + "-Q"
        (d / "topics.json").write_text(json.dumps({k.replace(old, new): v for k, v in topics.items()},
                                                  indent=2, ensure_ascii=False), encoding="utf-8")
        en_q = {q["question_number"]: q for q in json.loads((en / "questions.json").read_text(encoding="utf-8"))["questions"]}
        doc = json.loads((d / "questions.json").read_text(encoding="utf-8"))
        for q in doc["questions"]:
            for k in ("section", "option", "paper_equiv"):
                if en_q.get(q["question_number"], {}).get(k):
                    q[k] = en_q[q["question_number"]][k]
        (d / "questions.json").write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
        done.append(pid)
    return done


def cross_check(results):
    """Flag papers whose question count or total differs from the majority of their type."""
    groups = defaultdict(list)
    for r in results:
        if "error" not in r:
            groups[(r["paper_id"].split("-")[0], r["level"], r["paper"])].append(r)
    for rs in groups.values():
        if len(rs) < 3:
            continue
        # mark totals must agree for every paper type; question counts only for multiple choice
        # (written papers legitimately have different numbers of questions)
        for field in (("questions", "marks") if rs[0]["paper"] == "1A" else ("marks",)):
            common, n = Counter(r[field] for r in rs).most_common(1)[0]
            if n < 2:
                continue
            for r in rs:
                if r[field] != common:
                    r["paper_flags"].append(f"{field} {r[field]} differs from the usual {common} for this paper type")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--data", default="data")
    ap.add_argument("--force", action="store_true", help="redo papers already in data/")
    ap.add_argument("--only", help="only this session folder, e.g. May")
    ap.add_argument("--paper", help="only this paper type: 1A, 1B or 2")
    ap.add_argument("--level", help="only HL or SL")
    ap.add_argument("--languages", default="English",
                    help="comma list: English (default), French, Spanish, or all")
    a = ap.parse_args()

    data = Path(a.data)
    jobs, skipped = discover(a.root, tuple(x.strip() for x in a.languages.split(",")))
    jobs = [j for j in jobs
            if (not a.only or j[0][3] == SESSIONS.get(a.only, a.only))
            and (not a.paper or j[0][4] == a.paper) and (not a.level or j[0][1] == a.level.upper())]
    # Paper 3 (old-syllabus options) is not spliced correctly yet: option questions have no number marker
    # and the totals do not match. Only run it when asked for with --paper 3.
    if not a.paper:
        jobs = [j for j in jobs if j[0][4] != "3" or j[0][0] == "MAA"]
    results, done_already, duplicates, changed = [], [], [], []
    sources = load_sources(data)   # pid -> hashes of the question paper and mark scheme it was built from
    by_hash = {v["paper"]: k for k, v in sources.items()}
    for key, pdf, ms_pdf in jobs:
        pid = paper_id(key)
        h = {"paper": file_hash(pdf), "markscheme": file_hash(ms_pdf)}
        if not a.force:
            if (data / pid / "questions.json").exists():
                known = sources.get(pid)
                if not known:   # ingested before hashes were kept: take today's files as the baseline
                    sources[pid] = h
                    by_hash[h["paper"]] = pid
                    save_sources(data, sources)
                elif known != h:   # same slot, different file: never overwrite silently (tags would be lost)
                    changed.append(pid)
                done_already.append(pid)
                continue
            twin = by_hash.get(h["paper"])
            if twin:   # identical file already ingested under another name
                duplicates.append((str(pdf), twin))
                continue
        try:
            r = ingest_one(key, pdf, ms_pdf, data)
        except Exception as e:  # keep going: report this paper and move on
            r = {"paper_id": pid, "level": key[1], "paper": key[4], "session": key[3], "tz": key[5],
                 "error": f"{type(e).__name__}: {e}", "trace": traceback.format_exc(limit=3)}
        results.append(r)
        if "error" not in r:
            sources[pid] = h
            by_hash[h["paper"]] = pid
            save_sources(data, sources)
        status = r.get("error") or f"{r['questions']}q {r['marks']}m linked {r['linked']}/{r['questions']}"
        print(f"{pid:28} {status}", flush=True)
    cross_check(results)
    copied = copy_tags(data)
    if copied:
        print(f"\ncopied tags from the English twin to {len(copied)} translated papers: run categorize.py apply")

    print("\n=== needs attention")
    clean = True
    for r in results:
        if "error" in r:
            clean = False
            print(f"  {r['paper_id']}: ERROR {r['error']}")
            continue
        if r["paper_flags"] or r["problems"] or r["linked"] != r["questions"]:
            clean = False
            print(f"  {r['paper_id']}: linked {r['linked']}/{r['questions']}"
                  + (f" | paper: {r['paper_flags']}" if r["paper_flags"] else "")
                  + (f" | {len(r['problems'])} problems: {r['problems'][:6]}" if r["problems"] else ""))
    if clean:
        print("  none")
    print(f"\ningested {len([r for r in results if 'error' not in r])}, errors "
          f"{len([r for r in results if 'error' in r])}, already in data {len(done_already)}, duplicates {len(duplicates)}, "
          f"skipped {len(skipped)}")
    for name, twin in duplicates:
        print(f"  duplicate: {name} is identical to {twin}, not ingested")
    for pid in changed:
        print(f"  changed: the files for {pid} differ from what was ingested; use --force to redo "
              "(this wipes its tags, re-run categorize.py apply afterwards)")
    for name, why in skipped:
        if why != "translation":
            print(f"  skipped: {name} ({why})")
    print(f"  skipped translations: {sum(1 for _, w in skipped if w == 'translation')}")
    (data / "_ingest_report.json").write_text(
        json.dumps({"results": results, "already_in_data": done_already, "skipped": skipped}, indent=2),
        encoding="utf-8")


if __name__ == "__main__":
    main()
