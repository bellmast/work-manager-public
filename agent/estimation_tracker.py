"""
Reads and writes the estimation tracker Google Sheet.

Schema (one header row, then data):
  date | task_type | description | estimated_hrs | actual_hrs | delta | notes

Provides:
  - log_task(): append a completed task row
  - get_bias_summary(): string summary of systematic over/under-estimation by task type,
    for inclusion in Claude prompts when generating new estimates
"""
import os
from datetime import date
from collections import defaultdict
from agent.google_client import read_sheet, append_to_sheet

SHEET_ID = lambda: os.environ["SHEET_ID_ESTIMATION_TRACKER"]
SHEET_NAME = "Tracker"
HEADER = ["date", "task_type", "description", "estimated_hrs", "actual_hrs", "delta", "notes"]


def log_task(
    task_type: str,
    description: str,
    estimated_hrs: float,
    actual_hrs: float,
    notes: str = "",
) -> None:
    delta = actual_hrs - estimated_hrs
    row = [
        str(date.today()),
        task_type,
        description,
        estimated_hrs,
        actual_hrs,
        round(delta, 2),
        notes,
    ]
    append_to_sheet(SHEET_ID(), [row], sheet_name=SHEET_NAME)


def get_bias_summary() -> str:
    """
    Returns a plain-text summary of estimation bias by task type.
    Included verbatim in Claude prompts to improve time estimates.
    """
    rows = read_sheet(SHEET_ID(), range_=f"{SHEET_NAME}!A1:G1000")
    if len(rows) <= 1:
        return "No estimation history yet — use your best judgment for time estimates."

    header = rows[0]
    try:
        type_col = header.index("task_type")
        est_col = header.index("estimated_hrs")
        act_col = header.index("actual_hrs")
        delta_col = header.index("delta")
    except ValueError:
        return "Estimation tracker header not recognized."

    by_type = defaultdict(list)
    for row in rows[1:]:
        if len(row) <= max(type_col, est_col, act_col, delta_col):
            continue
        try:
            task_type = row[type_col]
            delta = float(row[delta_col])
            by_type[task_type].append(delta)
        except (ValueError, IndexError):
            continue

    if not by_type:
        return "No completed tasks in estimation tracker yet."

    lines = ["Estimation bias by task type (actual − estimated hours, + means took longer):"]
    for task_type, deltas in sorted(by_type.items()):
        avg = sum(deltas) / len(deltas)
        direction = "over by" if avg > 0 else "under by"
        lines.append(
            f"  {task_type}: avg {direction} {abs(avg):.1f}h across {len(deltas)} tasks"
        )
    lines.append("Adjust your time estimates for today's tasks accordingly.")
    return "\n".join(lines)
