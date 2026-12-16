---
description: Tag one Math AA paper's questions with syllabus topics, by looking at images only
argument-hint: <paper id, e.g. MAA-HL-2025-M-P1-TZ1>
---

Tag the Mathematics: analysis and approaches paper `$ARGUMENTS` from the question images (tagging sheets).
Do not extract or read the question text.

## Steps

1. Run `python -I -X utf8 pipeline/tag_sheets.py $ARGUMENTS --dense`. It writes
   `data/$ARGUMENTS/tag_sheets/sheet_NN.png`.
2. Read `taxonomy/math-aa.md` once (topic codes M1.1 to M5.19; "(HL)" marks higher level only).
3. Read every sheet once, in order. Each question sits under a blue banner with its number and marks.
4. Write `data/$ARGUMENTS/topics.json`, one entry per question:
   `{"<id>": {"confidence": "high", "note": "", "parts": {"a": {"topics": ["M5.6", "M5.8"]}}}}`
   - `<id>` is `$ARGUMENTS-Q<number>`.
   - Part labels must be exactly those in `data/$ARGUMENTS/questions.json` (`parts[].label`: `a`, `b`, or
     `-` for a question without parts). Read that file only for the labels and marks.
5. Run `python -I -X utf8 pipeline/categorize.py apply --data data --paper $ARGUMENTS --taxonomy taxonomy`.
   Fix any invalid code or missing part it reports, and run it again.
6. Report in two or three lines: questions tagged, and any marked medium or low.

## Tagging rules

- Up to 2 topics per part. The first is the one carrying most of the marks.
- Tag what the part actually requires, not only the setting of the question (an induction proof about a
  derivative is M1.15 first, then the calculus topic).
- A part that depends on an earlier part takes the topic of its own working.
- Use `confidence: "high"` only when the topic is clear; otherwise `"medium"` with a one-line `note`.
- An SL paper (`-SL-` in the id) must not use (HL) topics.
- All papers from 2021 to 2025 follow this same syllabus, so there is no old-syllabus crosswalk.
