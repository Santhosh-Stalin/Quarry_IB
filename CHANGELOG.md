# Changelog

## 1.2.4 (December 2026)

### Fixed
- The importer could give a May paper the wrong time zone when the cover did not print one: adding only the TZ3 paper labelled it TZ1, which put the wrong ID on every question. It now reads the zone from the exam code, then from the mark scheme, then from the file name (such as `Physics_paper_1A_TZ3_HL.pdf`), and only guesses as a last resort.
- When the time zone is a guess, the "Add papers" page says so and lets you pick the right one before you add the paper.
- After adding papers, the "Sort by topic now" step was never offered, so new papers stayed unsorted while the page said everything was sorted. It now appears.
- Worksheets: a section heading (for example "D.2 Electric and magnetic fields") could be left alone at the bottom of a page while its first question started on the next. The heading now moves with its first question.
- The "Add papers" page no longer mentions ChatGPT.

### Added
- Papers that need checking now show why: how many questions did not match a mark scheme answer, and the first few problems found.
- Windows: an "Update Quarry" entry in the Start menu that checks GitHub for a newer version and starts its installer. Your papers, worksheets and progress are kept.

## 1.2.3 (December 2026)

### Changed
- The Windows installer is less than half the size: about 51 MB instead of 118 MB, and about 140 MB installed instead of about 300 MB. It no longer carries packages Quarry never uses. Imported papers and worksheets are the same.
- Worksheets: a page now breaks at a paragraph or part boundary instead of between two lines of one sentence, so fewer questions are cut in the middle of a fraction or a sentence.
- Worksheets: a mark scheme that fits on one page is kept together, so graphs are no longer sliced across two pages.
- Worksheets: a section heading is kept with the start of its first question, instead of being left alone at the bottom of a page.

### Added
- Mac: a disk image (`Quarry-Mac-System.dmg`) built and tested on a real Mac, alongside the zip.

## 1.2.2 (December 2026)

### Added
- Mac: the installer now includes its own Python and packages, so there is nothing to install first and no internet is needed. It supports Apple Silicon and Intel.
- Mac: "Add papers to Quarry", "Quarry worksheets" and "Update Quarry" apps in ~/Applications, and an update script that installs the newest release.

### Changed
- Windows installer: ChatGPT is no longer offered in the setup wizard. Quarry is set up for Claude.
- Mac uses PyMuPDF 1.28.2 and a smaller set of packages.

## 1.2.1 (December 2026)

### Added
- Sorting papers by topic now works on Mac. The sorting tool is a new cross-platform script, `pipeline/tag_worker.py`, and the "Add papers to Quarry" page uses it on Windows too. The old PowerShell worker is still included.

### Changed
- The Mac known issue about topic sorting no longer applies.

## 1.2.0 (December 2026)

### Added
- **Quarry now runs on Mac.** Download `Quarry-Mac-System.zip`, double-click `install.command`, and Quarry is set up locally and added to Claude Desktop and Claude Code. It includes an uninstaller and the "Add papers to Quarry" page.
- A script to build the Mac packages from any computer: `installer/mac/build_mac.py`.

### Known issues
- The Mac installer is not signed, so macOS blocks it the first time. Right-click it and choose Open, or see `README-Mac.txt`.
- The Mac installer needs Python 3.10 or newer already installed (python.org/downloads/macos).
- The Mac installer has had limited testing.

## 1.1.1 (December 2026)

### Fixed
- A worksheet trimmed to one topic could leave out an earlier part that a kept part depends on, such as "using your answer to (a)", which made the question unanswerable. The earlier part is now included with its answer from the mark scheme, and is not scored. Dependencies are detected from part references, "hence", and numbers reused between mark scheme answers.

## 1.1.0 (December 2026)

### Added
- "Add papers to Quarry": a browser page where you drop in PDFs with any file names. It identifies each paper from its cover and pairs it with its mark scheme.
- System edition of the installer (about 120 MB), with no papers or question data.
- Installer option to host Quarry from your PC for claude.ai, using Tailscale Funnel and a bearer token.
- Download links for worksheets built on a hosted server.
- Support for older Chemistry Paper 3 papers.
- Project website.

### Changed
- Quarry is licensed under the GNU AGPL v3, to match PyMuPDF, which the installer includes.

### Fixed
- When a question part cannot be located in its mark scheme, the full mark scheme is shown in place of a trimmed one.

### Known issues
- The importer can label the time zone of some 2025 papers incorrectly (for example TZ2 for TZ3). This affects question IDs.
- The importer page has had limited testing in the browser.
- The installer is not code signed, so Windows may warn about an unknown publisher.

## 1.0.0 (December 2026)

First packaged release.

- Question and mark scheme splitting for IB Physics, Chemistry and Mathematics: analysis and approaches
- Per-part topic and skill tagging, including old-to-new syllabus conversion
- MCP server with search, worksheet building and progress tracking
- Windows installer with setup for Claude Desktop and ChatGPT
