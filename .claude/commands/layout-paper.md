---
description: Read a paper's page images and write layout.json (question boundaries) for vision-guided splicing
argument-hint: <paper id, e.g. PHY-SL-2024-N-P3-TZ0>
---

Use this only for a paper whose questions the rule-based splicer cannot find (try `bulk_ingest.py` first and
look for obvious markers: a "N." in the left margin, "(Question N continued)" lines).

1. Run `python -I -X utf8 pipeline/vision_layout.py prep "<question pdf>" "<mark scheme pdf>" --id $ARGUMENTS`.
   It writes `layouts/$ARGUMENTS/page_NN.png`: each page with a red ruler in pt on both edges (a pale line
   every 100 pt) and the 0-based PDF page index in the corner.
2. Read every page image in order. For each question, note where it starts (just above its number) and where
   it ends on each page it touches (its last answer box or line). Skip the cover, instructions, "Turn over",
   page headers and footers, "End of Option" lines, and blank pages.
3. Write `layouts/$ARGUMENTS/layout.json`:
   `{"questions": [{"number": 4, "option": "A", "segments": [{"page": 8, "y0": 62, "y1": 740}, {"page": 9, "y0": 62, "y1": 600}]}]}`
   Numbers run 1, 2, 3, ... in order. `option` is only for Paper 3 option questions. A question that continues
   over a page gets one segment per page. Read y values off the ruler; err a few pt early at the top.
4. Run `python -I -X utf8 pipeline/vision_layout.py cut --id $ARGUMENTS`. It cuts the questions, splices the
   mark scheme and links them. Fix the layout and re-run if a question's marks or links look wrong.
