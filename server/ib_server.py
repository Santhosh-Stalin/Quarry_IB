"""IB Question Quarry MCP server (stdio). Run by Claude Desktop / Claude Code, not by hand.

Tools: list_topics, search_questions, get_question, get_question_image, build_worksheet,
mark_done, get_progress. All the logic lives in core.py.
"""
import os
import sys
from pathlib import Path
from urllib.parse import quote, unquote

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mcp.server.fastmcp import FastMCP, Image  # noqa: E402

import core  # noqa: E402
import links  # noqa: E402

def _coverage():
    """One line per paper in the bank, built from the data on disk each time the server starts."""
    papers = {}
    for q in core.load_questions():
        p = papers.setdefault(q["paper_id"], {"label": f'{q["subject_code"]} {q["level"]} Paper {q["paper"]}, '
                                                      f'{q["date_label"]}', "n": 0, "as_1b": 0})
        p["n"] += 1
        p["as_1b"] += 1 if q.get("paper_equiv") else 0
    lines = [f'  - {p["label"]}: {p["n"]} questions' + (f' ({p["as_1b"]} of them count as Paper 1B)' if p["as_1b"] else "")
             for _, p in sorted(papers.items())]
    total = sum(p["n"] for p in papers.values())
    return total, "\n".join(lines) or "  (no papers loaded yet)"


def _guide():
    total, lines = _coverage()
    return f"""YOU ARE CONNECTED TO IB QUESTION QUARRY ("QUARRY"), THE USER'S PERSONAL IB PAST-PAPER QUESTION BANK. USE IT FOR ANY IB PRACTICE-QUESTION REQUEST.

WHAT IS IN IT ({total} questions; Physics, Chemistry and Mathematics: analysis and approaches):
{lines}
Every question is tagged against the syllabus topics of its subject (Physics and Chemistry 2025). Physics: A.1 Kinematics ... E.5 Fusion
and stars. Chemistry: S1.1 to S3.2 (Structure) and R1.1 to R3.4 (Reactivity); in a worksheet topic "S" or "R" (or "S1",
"R3") means a whole theme. Mathematics AA: M1.1 to M5.19 (M1 number and algebra, M2 functions, M3 geometry and
trigonometry, M4 statistics and probability, M5 calculus; "M5" means a whole theme); its papers are 1, 2 and 3,
parts are tracked by letter and it has no skill codes. Call list_topics (subject="PHY", "CHE" or "MAA") for the full list. Skills (T1-T3 tools,
I1-I3 inquiry) are shared. Written questions
(Paper 1B, Paper 2) are tagged PER PART, so you can tell which part tests which topic. Paper 1A is
multiple choice with an answer key. Questions from older syllabus years (2024) are tagged to the 2025 topics; content the 2025 syllabus dropped is
tagged legacy-only and left out of topical worksheets. Old Paper 3 does not exist any more: its Section A (data and
experimental questions) counts as Paper 1B (papers=["1B"] finds it, labelled "Paper 3 Section A"), and its
option questions (Section B) stay Paper 3. 2024 Paper 1 is filed as 1A.

WHAT YOU CAN DO FOR THE USER WITH THESE TOOLS:
1. Make a worksheet: build_worksheet(topic="A.1", papers=["1A","1B"], ...) writes a PDF (topic can also
   be a list or a whole theme letter, e.g. topic="A", exclude_topics=["A.4","A.5"] for "Unit A without
   A.4 and A.5": one section per topic) (with each
   part's topic label and the answers at the back, inline, or none) and returns the file path. Tell the
   user the path AND how many marks are actually on the topic (on_topic_marks vs total_marks): long
   written questions often have only one or two on-topic parts. If most marks are off-topic, offer
   on_topic_parts_only=True (trims each written question to its on-topic parts and keeps the graphs
   and diagrams they need) or include_secondary=False (drops questions where the topic is only a
   secondary tag). Results are ranked primary matches first, then by share of the question on topic.
2. Find questions: search_questions by topic, skill, paper, year, session, level or words in the text.
3. Show a question or its mark scheme: get_question_image (question or markscheme).
4. Check the student's answer: get_question for the marks, then get_question_image(which="markscheme")
   and mark against the scheme. Read the image, not the text: equations in the extracted text are garbled.
5. Track progress: mark_done after the student attempts a question (ask first), get_progress, and
   progress_filter="unseen" or "wrong_only" to skip finished questions or revisit mistakes.

WHEN TO USE IT: whenever the user asks for IB practice questions, past-paper questions, a worksheet, a
topic by code or name ("A.1", "kinematics", "circular motion" = A.2, "gravitation" = D.1), or wants an
answer checked. Do NOT write IB questions from memory when this bank has them. Map topic names to codes
with list_topics first if unsure.

CARE: if a question's `problems` list is not empty, tell the user and read the image before relying on it.
Only the papers listed above are loaded; say so if asked about another subject, level or year."""


mcp = FastMCP("quarry", instructions=_guide())


@mcp.resource("ib://guide")
def guide_resource() -> str:
    """What this question bank contains and how to use it."""
    return _guide()


@mcp.prompt()
def ib_practice(topic: str = "A.1", papers: str = "1A,1B") -> str:
    """Start an IB practice session on a topic."""
    return (f"Use the quarry tools to build a worksheet for topic {topic} from paper(s) "
            f"{papers} with the answers at the back, then tell me the file path and how many "
            f"questions and marks it has.")


@mcp.tool()
def about_question_bank() -> str:
    """Describe what the question bank contains and what Claude can do with it. Call this first if
    you are unsure whether the bank covers what the user is asking for."""
    return _guide()


@mcp.tool()
def list_topics(subject: str = "PHY") -> dict:
    """List the 2025 syllabus topics of a subject (subject="PHY" Physics, "CHE" Chemistry or "MAA" Mathematics AA): code, theme,
    title, whether HL-only, and the skill codes. Use these codes in the other tools, e.g. topic="A.1"
    (Physics), topic="R2.2" (Chemistry) or topic="M5.16" (Mathematics AA)."""
    return core.list_topics(subject.upper())


@mcp.tool()
def search_questions(
    topic: str | list[str] | None = None,
    exclude_topics: list[str] | None = None,
    skill: str | None = None,
    papers: list[str] | None = None,
    years: list[int] | None = None,
    sessions: list[str] | None = None,
    level: str | None = None,
    text: str | None = None,
    include_secondary: bool = True,
    progress_filter: str = "all",
    language: str = "English",
    limit: int = 50,
) -> list[dict]:
    """Find questions. topic: a code like "A.1", a list of codes, or a whole theme letter ("A" = A.1 to
    A.5). exclude_topics: codes to leave out (topic="A", exclude_topics=["A.4","A.5"] = Unit A without
    A.4 and A.5). skill: a code like "T3". papers: ["1A","1B","2"].
    years: e.g. [2025]. sessions: ["May"] or ["Nov"]. level: "SL" or "HL". text: words that must
    appear in the question text. include_secondary: also return questions where the topic is a
    secondary match. progress_filter: "all", "unseen" or "wrong_only". Returns compact records:
    id, paper, date, marks, topics, which parts are on the topic, answer (multiple choice),
    and any `problems` found when the question was linked to its mark scheme."""
    rows = core.search_questions(topic=topic, skill=skill, papers=papers, years=years,
                                 sessions=sessions, level=level, text=text,
                                 include_secondary=include_secondary,
                                 progress_filter=progress_filter, exclude_topics=exclude_topics,
                                 language=language)
    return [core.summarize(q, topic, exclude_topics) for q in rows[:limit]]


@mcp.tool()
def get_question(question_id: str) -> dict:
    """Full record for one question: topics and skills per part, marks, the multiple-choice
    answer or the mark scheme text per part, and the question text. Mark scheme *text* can be
    garbled for equations; use get_question_image(which="markscheme") to read it properly."""
    q = core.question_by_id(question_id)
    names = core.topic_names(q["subject_code"])
    out = core.summarize(q)
    out["question_text"] = q.get("question_text", "")
    out["parts"] = [{"label": p["label"], "marks": p["marks"],
                     "topics": [f"{c} {names.get(c, '')}".strip() for c in p.get("topics", [])],
                     "skills": [f"{c} {names.get(c, '')}".strip() for c in p.get("skills", [])],
                     "topic_level": p.get("topic_level")} for p in q.get("parts", [])]
    out["mark_scheme_text"] = q.get("mark_scheme_text")
    out["source_pages"] = q.get("source_pages")
    out["flags"] = q.get("flags", [])
    return out


@mcp.tool()
def get_question_image(question_id: str, which: str = "question") -> Image:
    """Return the image of a question (which="question") or its mark scheme (which="markscheme").
    Paper 1A multiple-choice questions have no mark scheme image: their answer is in get_question."""
    q = core.question_by_id(question_id)
    if which == "markscheme":
        files = q.get("mark_scheme_images")
        if not files:
            raise ValueError("this question has no mark scheme image (multiple choice: see answer)")
        return Image(path=str(Path(q["dir"]) / files[0]))
    return Image(path=str(Path(q["dir"]) / q["question_images"][0]))


@mcp.tool()
def build_worksheet(
    topic: str | list[str],
    exclude_topics: list[str] | None = None,
    papers: list[str] | None = None,
    years: list[int] | None = None,
    sessions: list[str] | None = None,
    level: str | None = None,
    mark_scheme: str = "back",
    progress_filter: str = "all",
    include_secondary: bool = True,
    title: str | None = None,
    out_name: str | None = None,
    max_questions: int | None = None,
    on_topic_parts_only: bool = False,
    max_marks: int | None = None,
    time_minutes: int | None = None,
    minutes_per_mark: float = 1.5,
    language: str = "English",
) -> dict:
    """Build a PDF worksheet of every question on a topic, a list of topics, or a whole theme, saved
    in the project's worksheets/ folder. topic is one code ("A.1"), a list (["A.1","A.2"]) or a theme
    letter ("A" = A.1 to A.5). exclude_topics removes some: topic="A", exclude_topics=["A.4","A.5"]
    is "Unit A without A.4 and A.5". With several topics the worksheet has a section per topic.
    Parts on an excluded topic are always cut out of written questions (and out of the mark scheme);
    multiple-choice questions that also tag an excluded topic are left out. Each question lists its parts with their topic and skill tags, and
    highlights the parts that test the chosen topic. mark_scheme: "back" (answers section at
    the end, default), "inline" (under each question) or "none". progress_filter: "all",
    "unseen" or "wrong_only".

    Questions are ranked primary matches first, then by how much of the question is on the topic,
    and the worksheet header and each question header say how many marks are on topic. Written
    questions are often mostly about other topics (a 12-mark question may have 1 mark on the
    topic). Set on_topic_parts_only=True to trim each written question to its on-topic parts: the
    off-topic parts and their answer boxes are removed, shared context (stem, graphs, diagrams) is
    kept, and the mark scheme is trimmed to match. Multiple-choice questions are always whole.
    Set include_secondary=False to leave out questions where the topic is only a secondary tag.

    Language: language="English" by default; "French" or "Spanish" give the translated papers (same
    questions, tagged the same, marked with the English mark scheme); "any" does not filter.

    Size: worksheets can be any size. max_questions caps the question count, max_marks caps the total
    marks (on-topic marks when on_topic_parts_only), and time_minutes fits the sheet to a time slot
    (marks allowed = time_minutes / minutes_per_mark; IB pace is about 1.5 min per mark). The best-ranked
    questions that fit are chosen. The PDF has a cover with name/date/score fields, question and mark
    totals and a suggested time, coloured topic sections, and a score box on every question.

    When the server is hosted online the result has download_url: give the user that link so they can
    open or save the PDF (the file path is on the server's computer, not theirs).

    Returns the file path, total and on_topic_marks, suggested_minutes, per-question on-topic marks and share, and
    any warnings. When you report back, say how many marks are actually on the topic."""
    result = core.build_worksheet(topic=topic, papers=papers, years=years, sessions=sessions,
                                level=level, mark_scheme=mark_scheme,
                                progress_filter=progress_filter,
                                include_secondary=include_secondary, title=title,
                                out_name=out_name, max_questions=max_questions,
                                on_topic_parts_only=on_topic_parts_only,
                                exclude_topics=exclude_topics, max_marks=max_marks,
                                time_minutes=time_minutes, minutes_per_mark=minutes_per_mark,
                                language=language)
    host = os.environ.get("MCP_PUBLIC_HOST", "")
    if host and os.environ.get("MCP_API_KEY") and result.get("path"):
        name = Path(result["path"]).name
        result["download_url"] = f"https://{host}/dl/{links.sig('dl', name)}/{quote(name)}"
    return result


@mcp.tool()
def mark_done(question_id: str, result: str, score: int | None = None, notes: str = "") -> dict:
    """Record that the student attempted a question. result: "correct", "partial" or "wrong".
    Use progress_filter="unseen" or "wrong_only" in search_questions / build_worksheet to skip
    or revisit questions later."""
    return core.mark_done(question_id, result, score, notes)


@mcp.tool()
def get_progress(topic: str | None = None) -> dict:
    """What the student has attempted, optionally for one topic, with counts per primary topic."""
    return core.get_progress(topic)


def serve_http(port=8080):
    """Streamable HTTP on localhost for Tailscale Funnel. Every request needs the bearer token."""
    import hmac
    import os

    import uvicorn
    from dotenv import load_dotenv
    from mcp.server.transport_security import TransportSecuritySettings

    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
    token = os.environ.get("MCP_API_KEY", "")
    public = os.environ.get("MCP_PUBLIC_HOST", "")
    if len(token) < 32:
        sys.exit("MCP_API_KEY is missing or too short: not starting without authentication")
    expected = f"Bearer {token}".encode()

    # the SDK only accepts localhost Host headers by default; Funnel sends the public name
    mcp.settings.transport_security = TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=[f"127.0.0.1:{port}", f"localhost:{port}", public],
        allowed_origins=[f"https://{public}"],
    )
    app = mcp.streamable_http_app()

    from starlette.responses import FileResponse, PlainTextResponse

    async def download(scope, receive, send):
        # /dl/<signature>/<file.pdf> for worksheets and /get/<signature>/<file> for shared files:
        # the signature stands in for the token, so a link works in a browser
        parts = scope.get("path", "").split("/")
        kind = {"dl": "dl", "get": "get"}.get(parts[1]) if len(parts) == 4 else None
        name = unquote(parts[3]) if kind else ""
        folder = core.WORKSHEETS if kind == "dl" else core.ROOT / "downloads"
        path = folder / name
        ok = (kind and name == Path(name).name and path.is_file() and links.valid(kind, name, parts[2])
              and (kind == "get" or name.lower().endswith(".pdf")))
        resp = FileResponse(path, filename=name, media_type="application/pdf" if kind == "dl" else None) if ok \
            else PlainTextResponse("not found", status_code=404)
        await resp(scope, receive, send)

    async def guarded(scope, receive, send):
        if scope["type"] == "http" and scope.get("method") in ("GET", "HEAD") \
                and scope.get("path", "").startswith(("/dl/", "/get/")):
            await download(scope, receive, send)
            return
        if scope["type"] != "lifespan":
            given = dict(scope.get("headers", [])).get(b"authorization", b"")
            if scope["type"] != "http" or not hmac.compare_digest(given, expected):
                # say why, never what: the header value must not reach the log
                if not given:
                    why = "no authorization header"
                elif not given.startswith(b"Bearer "):
                    why = f"header does not start with 'Bearer ' ({len(given)} characters)"
                else:
                    why = f"wrong token ({len(given) - 7} characters, expected {len(token)})"
                print(f"401 {scope.get('path', '')}: {why}", flush=True)
                await send({"type": "http.response.start", "status": 401,
                            "headers": [(b"www-authenticate", b"Bearer")]})
                await send({"type": "http.response.body", "body": b"unauthorized"})
                return
        await app(scope, receive, send)

    uvicorn.run(guarded, host="127.0.0.1", port=port)


if __name__ == "__main__":
    if "--http" in sys.argv:
        serve_http(int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 8080)
    else:
        mcp.run()   # stdio: what Claude Desktop and Claude Code use
