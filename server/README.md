# IB Question Quarry ("Quarry"): MCP server

Needs: Python 3.11+, then `pip install -r requirements.txt` from the project folder (mcp 2.x renamed FastMCP and is not supported here).

Moving to another computer: copy the whole folder (`data/`, `taxonomy/`, `server/`, `progress.json`; `Test papers/` only if you will ingest more), install the requirements, and point the config below at the new Python and `server/ib_server.py`. The server finds its data relative to its own location, so no other path needs changing.

## Connect it

**Claude Desktop**: add to its config file, then fully quit and reopen Claude Desktop. Use Settings > Developer > Edit Config to open the right file. (On the Microsoft Store install it is `%LOCALAPPDATA%\Claude-Data\claude_pzs8sxrjxfjjc\claude_desktop_config.json`; the copy under `%APPDATA%\Claude` is not read.)

```json
{
  "mcpServers": {
    "quarry": {
      "command": "C:\\path\\to\\python.exe",
      "args": ["C:\\path\\to\\quarry\\server\\ib_server.py"]
    }
  }
}
```

**Claude Code**: `claude mcp add quarry -- "C:\path\to\python.exe" "C:\path\to\quarry\server\ib_server.py"`

## Tools

| Tool | What it does |
|---|---|
| `list_topics` | 2025 topic and skill codes |
| `search_questions` | filter by topic, skill, paper, year, session, level, text, progress |
| `get_question` | one question: parts with topics and skills, marks, answer or mark scheme text |
| `get_question_image` | the question or its mark scheme as an image |
| `build_worksheet` | PDF of every question on a topic into `worksheets/`, answers at the back, inline or none |
| `mark_done` / `get_progress` | record attempts; later searches can skip done questions or revisit wrong ones |

Data comes from `data/*/questions.json` (built by the pipeline); progress is saved in `progress.json`.
Example: "Build me a worksheet for A.1, Paper 1 only, answers at the back."
