#!/usr/bin/env python3
"""
LeetCode Solved Problems -> PDF

Fetches every problem you've solved (status = Accepted) from your LeetCode
account and writes a clean, searchable PDF with clickable links.

Setup
-----
    pip install requests reportlab

Authentication (needed because "solved" status is private to your account)
-------------------------------------------------------------------------
1. Log in to https://leetcode.com in your browser.
2. Open DevTools -> Application (Chrome) / Storage (Firefox) -> Cookies.
3. Copy the values of:  LEETCODE_SESSION   and   csrftoken
4. Pass them via environment variables (recommended) or flags:

    # macOS / Linux
    export LEETCODE_SESSION="eyJ..."
    export LEETCODE_CSRF="abc123..."
    python leetcode_solved_to_pdf.py

    # Windows PowerShell
    $env:LEETCODE_SESSION="eyJ..."
    $env:LEETCODE_CSRF="abc123..."
    python leetcode_solved_to_pdf.py

Usage examples
--------------
    python leetcode_solved_to_pdf.py                       # -> leetcode_solved.pdf
    python leetcode_solved_to_pdf.py -o my_list.pdf
    python leetcode_solved_to_pdf.py --difficulty Hard
    python leetcode_solved_to_pdf.py --sort difficulty
    python leetcode_solved_to_pdf.py --demo                # sample data, no login

Treat LEETCODE_SESSION like a password: never share or commit it.
"""

import argparse
import datetime as dt
import os
from pathlib import Path
import sys
import time
from xml.sax.saxutils import escape

import requests
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

GRAPHQL_URL = "https://leetcode.com/graphql"
PAGE_SIZE = 100
DIFF_ORDER = {"Easy": 0, "Medium": 1, "Hard": 2}
DIFF_COLOR = {"Easy": "#0f9d58", "Medium": "#d98200", "Hard": "#d93025"}

PROBLEMS_QUERY = """
query problemsetQuestionList($categorySlug: String, $limit: Int, $skip: Int,
                             $filters: QuestionListFilterInput) {
  problemsetQuestionList: questionList(
    categorySlug: $categorySlug, limit: $limit, skip: $skip, filters: $filters
  ) {
    total: totalNum
    questions: data {
      frontendQuestionId: questionFrontendId
      title
      titleSlug
      difficulty
      acRate
      isPaidOnly
      topicTags { name }
    }
  }
}
"""

USER_QUERY = """
query globalData {
  userStatus { isSignedIn username }
}
"""


# --------------------------------------------------------------------------
# Fetching
# --------------------------------------------------------------------------
def make_session(leetcode_session: str, csrf: str) -> requests.Session:
    s = requests.Session()
    s.headers.update(
        {
            "Content-Type": "application/json",
            "Referer": "https://leetcode.com/problemset/",
            "Origin": "https://leetcode.com",
            "x-csrftoken": csrf,
            "User-Agent": "Mozilla/5.0 (leetcode-solved-to-pdf)",
        }
    )
    s.cookies.set("LEETCODE_SESSION", leetcode_session, domain="leetcode.com")
    s.cookies.set("csrftoken", csrf, domain="leetcode.com")
    return s


def gql(session: requests.Session, query: str, variables=None, retries=3):
    payload = {"query": query, "variables": variables or {}}
    last_err = None
    for attempt in range(retries):
        try:
            r = session.post(GRAPHQL_URL, json=payload, timeout=30)
            if r.status_code == 429:
                time.sleep(2 * (attempt + 1))
                continue
            r.raise_for_status()
            data = r.json()
            if "errors" in data:
                raise RuntimeError(data["errors"][0].get("message", "GraphQL error"))
            return data["data"]
        except (requests.RequestException, ValueError, RuntimeError) as e:
            last_err = e
            time.sleep(1.5 * (attempt + 1))
    raise SystemExit(f"Request to LeetCode failed: {last_err}")


def fetch_username(session):
    status = gql(session, USER_QUERY)["userStatus"]
    if not status.get("isSignedIn"):
        raise SystemExit(
            "Not signed in. Your LEETCODE_SESSION / csrftoken cookies are "
            "missing, wrong, or expired. Log in again and copy fresh values."
        )
    return status["username"]


def fetch_solved(session):
    problems, skip, total = [], 0, None
    while total is None or skip < total:
        data = gql(
            session,
            PROBLEMS_QUERY,
            {
                "categorySlug": "",
                "skip": skip,
                "limit": PAGE_SIZE,
                "filters": {"status": "AC"},
            },
        )["problemsetQuestionList"]
        total = data["total"]
        batch = data["questions"]
        if not batch:
            break
        problems.extend(batch)
        skip += len(batch)
        print(f"  fetched {len(problems)}/{total}", end="\r", flush=True)
        time.sleep(0.4)  # be polite to the API
    print()
    return problems


def demo_data():
    rows = [
        ("1", "Two Sum", "two-sum", "Easy", 55.2, ["Array", "Hash Table"]),
        ("2", "Add Two Numbers", "add-two-numbers", "Medium", 46.1,
         ["Linked List", "Math", "Recursion"]),
        ("3", "Longest Substring Without Repeating Characters",
         "longest-substring-without-repeating-characters", "Medium", 36.9,
         ["Hash Table", "String", "Sliding Window"]),
        ("4", "Median of Two Sorted Arrays", "median-of-two-sorted-arrays",
         "Hard", 43.8, ["Array", "Binary Search", "Divide and Conquer"]),
        ("20", "Valid Parentheses", "valid-parentheses", "Easy", 42.3,
         ["String", "Stack"]),
        ("42", "Trapping Rain Water", "trapping-rain-water", "Hard", 64.9,
         ["Array", "Two Pointers", "Dynamic Programming", "Stack"]),
        ("146", "LRU Cache", "lru-cache", "Medium", 45.2,
         ["Hash Table", "Linked List", "Design"]),
    ]
    return [
        {
            "frontendQuestionId": n, "title": t, "titleSlug": slug,
            "difficulty": d, "acRate": ac, "isPaidOnly": False,
            "topicTags": [{"name": x} for x in tags],
        }
        for n, t, slug, d, ac, tags in rows
    ]


# --------------------------------------------------------------------------
# PDF
# --------------------------------------------------------------------------
def _footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#777777"))
    canvas.drawString(15 * mm, 9 * mm, "LeetCode solved problems")
    canvas.drawRightString(A4[0] - 15 * mm, 9 * mm, f"Page {doc.page}")
    canvas.restoreState()


def build_pdf(problems, username, out_path):
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "T", parent=styles["Title"], fontSize=22, leading=26, alignment=0,
        textColor=colors.HexColor("#1a1a1a"), spaceAfter=2,
    )
    sub_style = ParagraphStyle(
        "S", parent=styles["Normal"], fontSize=9.5, leading=13,
        textColor=colors.HexColor("#555555"),
    )
    cell = ParagraphStyle("C", parent=styles["Normal"], fontSize=8.5, leading=11)
    cell_small = ParagraphStyle(
        "CS", parent=cell, fontSize=7.5, leading=9.5,
        textColor=colors.HexColor("#555555"),
    )
    head = ParagraphStyle(
        "H", parent=cell, fontName="Helvetica-Bold", textColor=colors.white
    )

    out_file = Path(out_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(out_file), pagesize=A4,
        leftMargin=15 * mm, rightMargin=15 * mm,
        topMargin=15 * mm, bottomMargin=18 * mm,
        title="LeetCode Solved Problems",
        author=username or "LeetCode",
    )
    story = []

    # ---- header -----------------------------------------------------------
    story.append(Paragraph("LeetCode Solved Problems", title_style))
    who = f"<b>{escape(username)}</b> &nbsp;|&nbsp; " if username else ""
    story.append(
        Paragraph(
            f"{who}Generated {dt.date.today():%d %b %Y} &nbsp;|&nbsp; "
            f"{len(problems)} problems solved",
            sub_style,
        )
    )
    story.append(Spacer(1, 6 * mm))

    # ---- summary ----------------------------------------------------------
    counts = {k: 0 for k in DIFF_ORDER}
    for p in problems:
        counts[p["difficulty"]] = counts.get(p["difficulty"], 0) + 1

    num_style = ParagraphStyle("n", parent=cell, alignment=1, leading=22)
    lbl_style = ParagraphStyle("l", parent=cell, alignment=1)
    stats = [
        ("Total", len(problems), "#1a1a1a"),
        ("Easy", counts["Easy"], DIFF_COLOR["Easy"]),
        ("Medium", counts["Medium"], DIFF_COLOR["Medium"]),
        ("Hard", counts["Hard"], DIFF_COLOR["Hard"]),
    ]
    summary = Table(
        [
            [Paragraph(f'<font size="18" color="{c}"><b>{v}</b></font>', num_style)
             for _, v, c in stats],
            [Paragraph(label, lbl_style) for label, _, _ in stats],
        ],
        colWidths=[(A4[0] - 30 * mm) / 4] * 4,
    )
    summary.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f5f6f8")),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#dddddd")),
                ("LINEAFTER", (0, 0), (-2, -1), 0.5, colors.HexColor("#dddddd")),
                ("TOPPADDING", (0, 0), (-1, 0), 8),
                ("BOTTOMPADDING", (0, 1), (-1, 1), 8),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    story.append(summary)
    story.append(Spacer(1, 7 * mm))

    # ---- problem table ----------------------------------------------------
    rows = [
        [
            Paragraph("#", head),
            Paragraph("Title", head),
            Paragraph("Difficulty", head),
            Paragraph("Topics", head),
            Paragraph("Acc.", head),
        ]
    ]
    for p in problems:
        url = f"https://leetcode.com/problems/{p['titleSlug']}/"
        title = escape(p["title"])
        lock = " (Premium)" if p.get("isPaidOnly") else ""
        tags = ", ".join(t["name"] for t in p.get("topicTags", []))
        diff = p["difficulty"]
        ac = p.get("acRate")
        rows.append(
            [
                Paragraph(escape(str(p["frontendQuestionId"])), cell),
                Paragraph(
                    f'<link href="{escape(url)}" color="#1a56db">{title}</link>{lock}',
                    cell,
                ),
                Paragraph(
                    f'<font color="{DIFF_COLOR.get(diff, "#333333")}"><b>{escape(diff)}</b></font>',
                    cell,
                ),
                Paragraph(escape(tags), cell_small),
                Paragraph(f"{ac:.1f}%" if isinstance(ac, (int, float)) else "-", cell),
            ]
        )

    table = Table(
        rows,
        colWidths=[14 * mm, 68 * mm, 22 * mm, 60 * mm, 16 * mm],
        repeatRows=1,
    )
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2d3748")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1),
                 [colors.white, colors.HexColor("#f7f8fa")]),
                ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#e2e5ea")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(table)

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def _load_dotenv():
    """Load KEY=VALUE pairs from .env without overriding existing env vars."""
    candidates = [Path.cwd() / ".env", Path(__file__).resolve().parent / ".env"]
    seen = set()
    for env_path in candidates:
        resolved = env_path.resolve()
        if resolved in seen or not resolved.is_file():
            continue
        seen.add(resolved)
        for raw_line in resolved.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("export "):
                line = line[len("export "):].lstrip()
            if "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip()
            if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
                val = val[1:-1]
            if key:
                os.environ.setdefault(key, val)


def _question_num_key(problem):
    """Sort numeric question IDs numerically, with non-numeric IDs after."""
    raw = str(problem.get("frontendQuestionId") or "").strip()
    try:
        return (0, int(raw), raw)
    except ValueError:
        return (1, 0, raw.lower())


def main():
    _load_dotenv()

    ap = argparse.ArgumentParser(
        description="Download your solved LeetCode problems as a PDF."
    )
    ap.add_argument("-o", "--output", default="leetcode_solved.pdf",
                    help="output PDF path (default: leetcode_solved.pdf)")
    ap.add_argument("--session", default=os.getenv("LEETCODE_SESSION"),
                    help="LEETCODE_SESSION cookie (or env var)")
    ap.add_argument("--csrf", default=os.getenv("LEETCODE_CSRF"),
                    help="csrftoken cookie (or env var LEETCODE_CSRF)")
    ap.add_argument("--difficulty", choices=["Easy", "Medium", "Hard"],
                    help="only include this difficulty")
    ap.add_argument("--sort", choices=["number", "difficulty", "title"],
                    default="number", help="sort order (default: number)")
    ap.add_argument("--demo", action="store_true",
                    help="build a PDF from sample data (no login needed)")
    args = ap.parse_args()

    if args.demo:
        problems, username = demo_data(), "demo_user"
    else:
        if not args.session or not args.csrf:
            sys.exit(
                "Missing credentials. Set LEETCODE_SESSION and LEETCODE_CSRF "
                "(see the instructions at the top of this file)."
            )
        session = make_session(args.session, args.csrf)
        username = fetch_username(session)
        print(f"Signed in as {username}. Fetching solved problems...")
        problems = fetch_solved(session)

    if args.difficulty:
        problems = [p for p in problems if p["difficulty"] == args.difficulty]

    key = {
        "number": _question_num_key,
        "difficulty": lambda p: (DIFF_ORDER.get(p["difficulty"], 9),
                                 _question_num_key(p)),
        "title": lambda p: p["title"].lower(),
    }[args.sort]
    problems.sort(key=key)

    if not problems:
        sys.exit("No solved problems found.")

    build_pdf(problems, username, args.output)
    print(f"Done: {len(problems)} problems -> {args.output}")


if __name__ == "__main__":
    main()
