"""
Assembles context strings from source Google Docs/Sheets for each flow type.
Truncates long docs to stay within reasonable prompt size.
"""
import os
from datetime import date, timedelta
from agent import google_client as gc

MAX_DOC_CHARS = 6000    # per source doc
MAX_SHEET_ROWS = 80     # per sheet


def _current_month_label() -> str:
    return date.today().strftime("%B %Y")


def _truncate(text: str, max_chars: int = MAX_DOC_CHARS) -> str:
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + f"\n... [truncated — {len(text) - max_chars} chars omitted]"


def _sheet_to_text(rows: list[list], label: str, max_rows: int = MAX_SHEET_ROWS) -> str:
    if not rows:
        return f"[{label}: empty]"
    header = rows[0]
    data = rows[1:max_rows]
    lines = [label, "  " + " | ".join(str(c) for c in header)]
    for row in data:
        lines.append("  " + " | ".join(str(c) for c in row))
    if len(rows) > max_rows:
        lines.append(f"  ... [{len(rows) - max_rows} more rows omitted]")
    return "\n".join(lines)


def build_daily_context() -> str:
    todos = _truncate(gc.read_doc(os.environ["DOC_ID_TODOS"]))
    milestones = _sheet_to_text(
        gc.read_sheet(os.environ["SHEET_ID_MILESTONES_PROJECT_MGMT"]),
        "Project-management milestones"
    )
    weekly_plan = _get_current_weekly_plan()
    # Cover all days since Monday of the current week
    days_since_monday = date.today().weekday() + 1  # Mon=0, so +1 includes today
    week_log = _get_recent_daily_log(days=days_since_monday)

    return (
        f"## Your current to-dos\n{todos}\n\n"
        f"## Active milestones\n{milestones}\n\n"
        f"## This week's plan\n{weekly_plan}\n\n"
        f"## Daily log so far this week\n{week_log}"
    )


def build_weekly_context() -> str:
    foundational = _sheet_to_text(
        gc.read_sheet(os.environ["SHEET_ID_MILESTONES_FOUNDATIONAL"]),
        "Foundational milestones"
    )
    project_mgmt = _sheet_to_text(
        gc.read_sheet(os.environ["SHEET_ID_MILESTONES_PROJECT_MGMT"]),
        "Project-management milestones"
    )
    monthly_tasks = _get_monthly_tasks(_current_month_label())
    last_wrapup = _get_last_weekly_wrapup()
    # Fall back to recent daily logs if no wrap-up exists yet
    recent_context_label = "Last week's wrap-up"
    if last_wrapup.startswith("(No weekly"):
        daily_fallback = _get_recent_daily_log(days=7)
        if not daily_fallback.startswith("(No recent"):
            last_wrapup = daily_fallback
            recent_context_label = "Recent daily logs (no wrap-up yet)"

    return (
        f"## {_current_month_label()} task backlog (open/in progress)\n{monthly_tasks}\n\n"
        f"## Foundational milestones\n{foundational}\n\n"
        f"## Project-level milestones\n{project_mgmt}\n\n"
        f"## {recent_context_label}\n{last_wrapup}"
    )


def build_monthly_context() -> str:
    strategy = _truncate(gc.read_doc(os.environ["DOC_ID_STRATEGY"]))
    foundational = _sheet_to_text(
        gc.read_sheet(os.environ["SHEET_ID_MILESTONES_FOUNDATIONAL"]),
        "Foundational milestones"
    )
    project_mgmt = _sheet_to_text(
        gc.read_sheet(os.environ["SHEET_ID_MILESTONES_PROJECT_MGMT"]),
        "Project-management milestones"
    )
    full_backlog = _get_full_backlog()
    last_month_weeklies = _get_last_month_weeklies()

    return (
        f"## Year strategy\n{strategy}\n\n"
        f"## Foundational milestones\n{foundational}\n\n"
        f"## Project-level milestones\n{project_mgmt}\n\n"
        f"## Master task backlog (all workstreams)\n{full_backlog}\n\n"
        f"## Last month's weekly wrap-ups\n{last_month_weeklies}"
    )


def _get_monthly_tasks(month_label: str) -> str:
    """Return open/in-progress tasks due this month, grouped by workstream.

    New column layout: ID=0, Workstream=1, Epic=2, Task=3, Est_hrs=4, Status=5, Need_By=6, Notes=7
    month_label is e.g. "April 2026" — matched against Need_By as YYYY-MM prefix (e.g. "2026-04").
    """
    try:
        rows = gc.read_sheet(os.environ["SHEET_ID_MASTER_BACKLOG"], sheet_name="Master Backlog")
    except Exception:
        return "(Master backlog not yet available.)"
    if not rows:
        return "(Master backlog is empty.)"
    # Derive YYYY-MM prefix from month_label (e.g. "April 2026" → "2026-04")
    from datetime import datetime
    try:
        dt = datetime.strptime(month_label, "%B %Y")
        month_prefix = dt.strftime("%Y-%m")
    except ValueError:
        month_prefix = None
    # Column layout: ID=0, Workstream=1, Epic=2, Task=3, Est_hrs=4, Value=5, VPH=6, Status=7, Need_By=8, Notes=9
    by_workstream: dict[str, list[str]] = {}
    for row in rows[1:]:
        if len(row) < 8:
            continue
        need_by = row[8] if len(row) > 8 else ""
        status = row[7] if len(row) > 7 else "Open"
        if month_prefix and not need_by.startswith(month_prefix):
            continue
        if status not in ("Open", "In Progress"):
            continue
        ws = row[1]
        epic = row[2] if len(row) > 2 else ""
        task = row[3] if len(row) > 3 else ""
        est = f" | {row[4]}h" if len(row) > 4 and row[4] else ""
        vph = f" vph={row[6]}" if len(row) > 6 and row[6] else ""
        line = f"  [{status}] {row[0]}{vph} | {epic} › {task}{est}"
        by_workstream.setdefault(ws, []).append(line)
    if not by_workstream:
        return f"(No open tasks for {month_label}.)"
    parts = []
    for ws, lines in by_workstream.items():
        parts.append(f"[{ws}]\n" + "\n".join(lines))
    return "\n\n".join(parts)


def _get_full_backlog() -> str:
    """Return the full master backlog grouped by workstream.

    Column layout: ID=0, Workstream=1, Epic=2, Task=3, Est_hrs=4, Value=5, VPH=6, Status=7, Need_By=8, Notes=9
    """
    try:
        rows = gc.read_sheet(os.environ["SHEET_ID_MASTER_BACKLOG"], sheet_name="Master Backlog")
    except Exception:
        return "(Master backlog not yet available.)"
    if not rows:
        return "(Master backlog is empty.)"
    by_workstream: dict[str, list[str]] = {}
    for row in rows[1:]:
        if len(row) < 4:
            continue
        ws = row[1] if len(row) > 1 else "Unknown"
        task_id = row[0]
        epic = row[2] if len(row) > 2 else ""
        task = row[3] if len(row) > 3 else ""
        est = f" | {row[4]}h" if len(row) > 4 and row[4] else ""
        vph = f" vph={row[6]}" if len(row) > 6 and row[6] else ""
        status = row[7] if len(row) > 7 else ""
        need_by = row[8] if len(row) > 8 else ""
        line = f"  [{status}] {task_id}{vph} | {epic} › {task}{est} | {need_by}"
        by_workstream.setdefault(ws, []).append(line)
    parts = []
    for ws, lines in by_workstream.items():
        parts.append(f"[{ws}]\n" + "\n".join(lines))
    return "\n\n".join(parts)


def _get_current_weekly_plan() -> str:
    try:
        doc = gc.read_doc(os.environ["DOC_ID_OUT_WEEKLY_PLAN"])
    except Exception:
        return "(No weekly plan yet.)"
    idx = doc.rfind("WEEKLY PLAN")
    if idx == -1:
        return "(No weekly plan yet.)"
    return _truncate(doc[idx:], max_chars=2000)


def _get_recent_daily_log(days: int = 2) -> str:
    try:
        log = gc.read_doc(os.environ["DOC_ID_OUT_DAILY_LOG"])
    except Exception:
        return "(Daily log not yet available.)"
    sections = []
    for i in range(days):
        day = date.today() - timedelta(days=i)
        # Support both "LABEL — DATE" and "LABEL DATE" formats
        for base in ("DAILY END", "DAILY START"):
            for label in (f"{base} — {day.isoformat()}", f"{base} {day.isoformat()}"):
                idx = log.find(label)
                if idx == -1:
                    continue
                end_idx = log.find("─" * 10, idx + len(label))
                sections.append(log[idx: end_idx if end_idx != -1 else idx + 1500].strip())
                break  # found one format, skip the other
    return "\n\n".join(sections) or "(No recent daily log entries.)"


def _get_last_weekly_wrapup() -> str:
    try:
        doc = gc.read_doc(os.environ["DOC_ID_OUT_WEEKLY_WRAPUP"])
    except Exception:
        return "(No weekly wrap-ups yet.)"
    idx = doc.rfind("WEEKLY WRAP-UP")
    if idx == -1:
        return "(No weekly wrap-ups yet.)"
    return _truncate(doc[idx:], max_chars=3000)


def _get_last_month_weeklies() -> str:
    try:
        doc = gc.read_doc(os.environ["DOC_ID_OUT_WEEKLY_WRAPUP"])
    except Exception:
        return "(No weekly wrap-ups yet.)"
    # Pull last ~4 entries
    entries = []
    search_from = len(doc)
    for _ in range(4):
        idx = doc.rfind("WEEKLY WRAP-UP", 0, search_from)
        if idx == -1:
            break
        end_idx = doc.find("─" * 10, idx + 14)
        entries.append(doc[idx: end_idx if end_idx != -1 else idx + 2000].strip())
        search_from = idx
    return "\n\n".join(reversed(entries)) or "(No weekly wrap-ups yet.)"
