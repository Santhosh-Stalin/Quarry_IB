<img src="website/logo.png" width="96" alt="Quarry logo">

# Quarry

Quarry turns the IB past papers you already have into a question bank sorted by syllabus topic. Connect it to Claude or ChatGPT and ask for what you want to practise:

> Build a 40 minute Physics HL worksheet on D.1 gravitational fields, with the mark scheme at the back.

[Website](https://quarry-ib.privaccc12.workers.dev/) · [Changelog](CHANGELOG.md) · Support: Quarry_support@proton.me

**Quarry includes no IB papers, mark schemes or subject guides.** You add your own copies, and the question bank is built on your computer. Quarry is not affiliated with or endorsed by the International Baccalaureate Organization.

## What it does

- Splits each paper into single questions and matches every question to its mark scheme
- Tags each part of each question with a syllabus topic and a skill
- Converts questions from older Physics and Chemistry papers to the 2025 syllabus topics
- Builds printable PDF worksheets by topic, level, paper, year, time or marks
- Remembers which questions you have done and which you got wrong

## Supported papers

English papers from 2021 onwards, HL and SL:

| Subject | Syllabus topics used |
|---|---|
| Physics | 2025 syllabus |
| Chemistry | 2025 syllabus |
| Mathematics: analysis and approaches | Current guide |

## Getting started on Windows

1. Run `QuarrySetup-System.exe`.
2. Open **Add papers to Quarry** from the Start menu and drop in your question papers and mark schemes.
3. Press **Sort by topic** to tag them. This step needs [Claude Code](https://claude.com/claude-code).
4. Ask Claude or ChatGPT for questions or a worksheet.

## Running from source

Needs Python 3.11.

```powershell
pip install -r requirements.txt
python pipeline/quarry_import.py   # add papers
python server/ib_server.py         # start the MCP server (stdio)
```

See [server/README.md](server/README.md) for connecting it to an AI app.

## Building the installer

Needs Inno Setup 6.

```powershell
powershell -ExecutionPolicy Bypass -File installer\build.ps1 -NoData
```

This builds `installer\output\QuarrySetup-System.exe`, the edition without any papers or question data.

## Layout

| Folder | Contents |
|---|---|
| `pipeline/` | Paper identification, splitting, mark scheme matching, tagging |
| `server/` | The MCP server and worksheet builder |
| `taxonomy/` | Syllabus topics and the old-to-new topic mapping |
| `installer/` | Windows installer and hosting setup |
| `website/` | The project website (static HTML) |

## Project status

Quarry is made by one developer, who is committed to fixing bugs and maintaining it for six months. Progress won't always be linear. Planned next: more subjects, then fixes and security tools, then an explainer that shows where you lost each mark.
