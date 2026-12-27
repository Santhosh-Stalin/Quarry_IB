<div align="center">

<img src="website/logo.png" width="120" height="127" alt="Quarry logo: an open book inside a hexagonal Q">

# Quarry

**Stop redoing what you already know. Practise exactly what you don't.**

Quarry turns the IB past papers you already own into a question bank sorted by syllabus topic.<br>
Ask Claude for a topic and get a printable worksheet, with the mark scheme attached.

[**Download for Windows**](https://github.com/Santhosh-Stalin/Quarry_IB/releases/latest) &nbsp;·&nbsp; [**Download for Mac**](https://github.com/Santhosh-Stalin/Quarry_IB/releases/latest/download/Quarry-Mac-System.zip) &nbsp;·&nbsp; [Website](https://quarry-ib.santhosh-stalin-7737.workers.dev/) &nbsp;·&nbsp; [Changelog](CHANGELOG.md) &nbsp;·&nbsp; [Email support](mailto:Quarry_support@proton.me)

Physics &nbsp;·&nbsp; Chemistry &nbsp;·&nbsp; Mathematics: analysis and approaches &nbsp;·&nbsp; HL and SL

</div>

> **Quarry is in public beta.** It works, but some papers will split badly or get the wrong mark scheme. Check anything that looks off, and [tell me](mailto:Quarry_support@proton.me) which paper and which question.

---

## You ask, Quarry finds it

> Give me every HL Paper 2 question on D.1 that mentions escape speed.

> Build me a 40 minute Chemistry worksheet on equilibrium. Only questions I haven't done, mark scheme at the back.

> Make me a sheet from the questions I got wrong.

No scrolling through twelve PDFs looking for one question. No second tab for the mark scheme. No screenshots pasted into a doc.

## Why it's different

**It sorts by part.** A question that starts in kinematics and ends in energy shows up under both, with each part tagged separately.

**It speaks both syllabuses.** Physics and Chemistry changed for May 2025. Quarry converts questions from older papers to the new topics, so one search covers both:

| Your 2019-style topic | Where Quarry files it |
|:--|:--|
| 2.4 Momentum and impulse | A.2 Forces and momentum |
| 3.2 Modelling a gas | B.3 Gas laws |
| 7.1 Discrete energy and radioactivity | Split between E.1 and E.3, part by part |
| 7.3 Structure of matter | Marked legacy-only, kept out of your worksheets |

**It remembers.** Mark a question right, partly right or wrong. Your next worksheet can skip what you've nailed and bring back what you haven't.

**It runs on your computer.** Your papers, your question bank and your progress stay on your PC. When you ask a question, your AI app sees the questions Quarry hands it.


## Install in two minutes

<table>
<tr><th>Windows 10 or 11</th><th>Mac (macOS 11 or newer)</th></tr>
<tr valign="top"><td>

1. Download [`QuarrySetup-System.exe`](https://github.com/Santhosh-Stalin/Quarry_IB/releases/latest/download/QuarrySetup-System.exe) and run it. Python is included.
2. If Windows says "Windows protected your PC", click **More info**, then **Run anyway**.
3. Leave **Claude Desktop** ticked on the "Connect to Claude" page and finish.
4. Fully quit Claude (including the tray icon) and open it again.

</td><td>

1. Download [`Quarry-Mac-System.zip`](https://github.com/Santhosh-Stalin/Quarry_IB/releases/latest/download/Quarry-Mac-System.zip), unzip it, and double-click `install.command`. Python is included. (Prefer a disk image? Use [`Quarry-Mac-System.dmg`](https://github.com/Santhosh-Stalin/Quarry_IB/releases/latest/download/Quarry-Mac-System.dmg) and open `install.command` from inside it.)
2. If macOS blocks it: in Terminal run `xattr -dr com.apple.quarantine ~/Downloads/Quarry`, then `bash ~/Downloads/Quarry/install.command`. (Or right-click the file, choose **Open**.)
3. Fully quit Claude (Cmd+Q) and open it again.
4. Later, open **Update Quarry** from Launchpad to get new versions.

</td></tr>
</table>

Then ask Claude: **"list the Physics topics in Quarry"**. If it answers, you're connected. Worksheets are saved as PDFs in `worksheets` inside the install folder on Windows (`%LOCALAPPDATA%\Programs\Quarry` by default) or `~/Quarry/worksheets` (Mac).

**What should work out of the box**

| | Windows | Mac |
|---|---|---|
| Nothing else to install (Python included) | Yes | Yes |
| Claude Desktop, set up automatically | Yes | Yes |
| Claude Code, set up automatically | Manual | Yes, if `claude` is installed |
| Add your own papers | Yes, from the Start menu | Yes, "Add papers to Quarry" in Launchpad |
| Sort papers by topic | Yes, needs Claude Code | Yes, needs Claude Code |
| Worksheets with mark schemes | Yes | Yes |

Neither installer is code signed yet, so both systems warn the first time. The Mac installer has had limited testing: if something breaks, email [Quarry_support@proton.me](mailto:Quarry_support@proton.me).

## The full path, step by step

1. **Install.** Download [`QuarrySetup-System.exe`](https://github.com/Santhosh-Stalin/Quarry_IB/releases/latest) and run it. Python is included.

   > Windows may say "Windows protected your PC", because the installer isn't code signed yet. Click **More info**, then **Run anyway**.

2. **Drop in your papers.** Open **Add papers to Quarry** from the Start menu. File names don't matter: it reads each cover and pairs every paper with its mark scheme.
3. **Sort by topic.** One button. This step uses [Claude Code](https://claude.com/claude-code) and counts against your Claude plan.
4. **Ask.** Open Claude and ask for a worksheet.

## Bring your own papers

Quarry ships empty. It includes **no IB papers, mark schemes or subject guides**: you add copies you already have, for your own study. Quarry is not affiliated with or endorsed by the International Baccalaureate Organization.

## What's next

- [x] Physics, Chemistry and Maths AA
- [x] Worksheets, progress tracking and old-to-new syllabus conversion
- [x] Mac support
- [ ] More subjects
- [ ] Fixes and security tools
- [ ] **Quarry Explainer:** shows exactly where you lost each mark and why, linked to topic notes and formula derivations. No made-up grade predictions.

## Become a beta tester

Use Quarry for a week, tell me what broke and what annoyed you, and I'll give you early access to new features as I build them. [Email me to join](mailto:Quarry_support@proton.me?subject=Quarry%20beta%20tester) with the subjects you take.

## Built by one person

This is a solo project. I'm committed to fixing bugs and maintaining Quarry for six months, though progress won't always be a straight line. If a paper reads badly or a mark scheme looks wrong, [tell me](mailto:Quarry_support@proton.me) which paper and which question.

---

<details>
<summary><b>For developers</b></summary>

<br>

Needs Python 3.11.

```powershell
pip install -r requirements.txt
python pipeline/quarry_import.py   # add papers
python server/ib_server.py         # start the MCP server (stdio)
```

Connecting it to an AI app: [server/README.md](server/README.md).

Building the installer (needs Inno Setup 6):

```powershell
powershell -ExecutionPolicy Bypass -File installer\build.ps1 -NoData
```

| Folder | Contents |
|:--|:--|
| `pipeline/` | Paper identification, splitting, mark scheme matching, tagging |
| `server/` | The MCP server and worksheet builder |
| `taxonomy/` | Syllabus topics and the old-to-new topic mapping |
| `installer/` | Windows installer, hosting setup, and the Mac installer in `installer/mac/` |
| `website/` | The project website (static HTML) |

</details>

Licensed under the [GNU AGPL v3](LICENSE).
