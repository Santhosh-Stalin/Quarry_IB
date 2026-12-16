---
description: Tag one paper's questions with 2025 syllabus topics and skills, by looking at images only
argument-hint: <paper id, e.g. PHY-SL-2025-M-P1A-TZ1>  (leave empty to list untagged papers)
---

Tag the paper `$ARGUMENTS` in this question bank using only the question images (tagging sheets).
Do not extract or read the question text: the sheets are the input.

If no paper id was given, list the papers that still have no `topics.json` (folders in `data/` that
contain `questions.json` but no `topics.json`), grouped by paper type, then stop and ask which to do.

## Steps

1. **Make the sheets.** Run `python -I -X utf8 pipeline/tag_sheets.py $ARGUMENTS --dense` for a paper
   whose id contains `P1A` (multiple choice). For `P1B` or `P2` (written) run it without `--dense`.
   It writes `data/$ARGUMENTS/tag_sheets/sheet_NN.png`.
2. **Read the topic list once:** `taxonomy/physics-2025.md` (24 topics A.1 to E.5 with their content
   points) and `taxonomy/physics-skills-2025.json` (T1-T3 tools, I1-I3 inquiry).
3. **Read every sheet** in order with the Read tool and decide the tags as you go. Each question sits
   under a blue banner showing its number (Q12) and marks. A question can continue over two sheets
   ("Q4 (1/2)").
4. **Write `data/$ARGUMENTS/topics.json`.** Check the format against `pipeline/categorize.py`.
   - Multiple choice (`P1A`): `{"<id>": {"topics": ["A.2", "A.3"], "confidence": "high", "note": "..."}}`.
   - Written (`P1B`, `P2`): per part, `{"<id>": {"confidence": "...", "note": "...", "parts": {"a(i)": {"topics": [...], "skills": [...]}}}}`.
     Part labels must be exactly the ones in `data/$ARGUMENTS/questions.json` (`parts[].label`, e.g.
     `a`, `b(ii)`). Read that file only to get the labels and marks, not the question text.
   - The question's `<id>` is `$ARGUMENTS-Q<number>`.
5. **Apply and validate:** `python -I -X utf8 pipeline/categorize.py apply --data data --paper $ARGUMENTS --taxonomy taxonomy`.
   Fix any invalid code or missing part it reports, and run it again.
6. **Report** in a few lines: how many questions, how many are medium or low confidence (list them),
   and anything you could not read on a sheet.

## Tagging rules

- Tag against the **2025 syllabus** topic codes only. First topic = the one carrying most of the question.
  Up to 3 topics for a multiple-choice question, up to 2 per written part.
- Use `confidence: "high"` only when the topic is clear. Use `"medium"` when two topics both fit or you
  are unsure of the order, and say why in `note` (one short line). Never guess silently.
- **Written questions are tagged per part.** A part that is only a skill (draw a best-fit line, state
  the precision of an instrument, evaluate a conclusion) gets `"topics": []` and a skill code.
  Uncertainties, calculations and graphs are `T3`; instrument technique is `T1`; designing a method is
  `I1`; processing data is `I2`; conclusions and evaluation are `I3`.
- **SL papers (`-SL-` in the id) must not use the HL-only topics** A.4, A.5, B.4, D.4, E.2. If a
  question seems to need one, tag your best alternative and mark it `medium` with a note.
- Paper 1A questions run in syllabus theme order (A mechanics, then B thermal/circuits, then C waves,
  then D fields, then E nuclear/quantum); boundaries move by a few questions between papers. Use this
  only to sanity-check your tags: a tag that jumps theme out of order deserves a second look.
- Known mappings: circular motion is A.2; gravitation and orbits are D.1; Doppler is C.5; latent heat
  is B.1; the greenhouse effect is B.2; internal energy of a gas is B.3; thermodynamics and entropy
  are B.4 (HL); half-life and decay are E.3; fission is E.4; stars and parallax are E.5.
- Old-syllabus content that is not in the 2025 syllabus (capacitors, transformers, polarization,
  lenses, particle physics, cosmology) is tagged `"topics": ["legacy-only"]` with a note. Do not stretch
  it into a 2025 topic. (See `taxonomy/crosswalk-draft.md`.)

## Papers from before 2025 (2021-2024, old syllabus)

Check the paper's year in its id. For `-2021-` to `-2024-` papers the questions were set under the old
syllabus (topics 1-12 and options A-D) but are still tagged to the **2025 codes**.
- Read `taxonomy/crosswalk-physics.json` once (or the Physics table in `taxonomy/crosswalk-draft.md`):
  each old topic lists its 2025 codes. Where it lists several (`split`), choose by the content of the
  part, not by the old topic.
- Content that is not in the 2025 syllabus is `legacy_only`: tag `"topics": ["legacy-only"]`. This
  includes capacitors, transformers and rectification, quarks and particle physics, energy sources,
  resolution, polarization, lenses, optics instruments and cosmology. Mixed parts get the current topic first.
- Add `"original": "<old topic>"` to each question entry, e.g. `"original": "6.1 Circular motion"`, so
  the old code is kept. Skills (uncertainties, graphs, data analysis) map as in the 2025 rules above.
- Paper 3 (options) and old-style HL-only topics follow the same rules; old HL-only topics that are core
  in 2025 do not make the question HL-only.

## Chemistry papers (`CHE-` in the id)

Same rules and output format as above, with these differences.
- Topic list: `taxonomy/chemistry-2025.md` (22 subtopics: S1.1 to S3.2 Structure, R1.1 to R3.4 Reactivity, with their
  understandings; "AHL" lines are higher level only) and the same skill codes (`taxonomy/chemistry-skills-2025.json`:
  T1 experimental techniques, T2 technology, T3 mathematics, I1 to I3 inquiry).
- **HL-only:** R1.4 (entropy and spontaneity). Some understandings inside other subtopics are HL-only (the AHL lines),
  e.g. rate equations and the Arrhenius equation (R2.2), pOH, Ka/Kb, buffers and indicator choice (R3.1), electrode
  potentials (R3.2), SN1/SN2 and benzene substitution (R3.4), NMR/IR/MS and stereoisomers (S3.2), resonance, hybridization
  and formal charge (S2.2). An **SL** paper (`-SL-`) must not use an HL-only understanding; tag the nearest SL topic and
  mark it `medium` with a note. HL papers may use all of it.
- Old papers (2021-2024) use the 2016 syllabus (topics 1-11, HL 12-21, options A-D): read
  `taxonomy/crosswalk-chemistry.json` once and tag to the 2025 codes, keeping `"original"` as in the Physics section.
  The crosswalk is a DRAFT (the old topic list was not checked against the 2016 guide), so for rows marked `unsure`, or
  where it is `split`, decide by what the part actually tests.
- Old Paper 3 does not exist any more: its Section A (data and practical) is tagged by topic plus T/I skills like Paper 1B;
  Section B options (A materials, B biochemistry, C energy, D medicinal chemistry) are tagged to the nearest 2025 code,
  and `legacy-only` where the content is gone (most of biochemistry and medicinal chemistry; liquid crystals,
  nanotechnology, solar cells). Polymers, fuels, fuel cells and rechargeable cells stay in 2025 (S2.4, R1.3, R3.2).
- Known mappings: mole and concentration are S1.4; ideal gases S1.5; Lewis structures and VSEPR S2.2; intermolecular
  forces S2.2; periodic trends S3.1; organic naming and isomers S3.2; calorimetry and Hess's law R1.1/R1.2; rates and
  collision theory R2.2; equilibrium R2.3; titrations and pH R3.1; redox and cells R3.2; radicals R3.3; nucleophiles and
  electrophiles R3.4. Paper 1B (and old Paper 3 Section A) questions on data, uncertainties and graphs carry T3/I2.

## Keep it cheap

Do one paper per run. Do not re-read a sheet. Do not open the individual question images unless a
sheet is too unclear to read. Leave the sheets in place afterwards: they can be regenerated.
