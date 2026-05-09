"""
Daily end check-in.

1. Reads today's planned tasks from the Daily Log
2. Assistant asks the user what actually got done and how long each task took
3. Logs actuals to the Estimation Tracker
4. Appends wrap-up to the Daily Log
"""
import os
from datetime import date
from agent import google_client as gc
from agent.estimation_tracker import log_task
from agent.llm_client import run_checkin
import re


def run() -> None:
    print("Loading today's plan...")
    daily_log = gc.read_doc(os.environ["DOC_ID_OUT_DAILY_LOG"])

    # Pull the most recent DAILY START entry
    today_str = date.today().isoformat()
    todays_plan = _extract_todays_plan(daily_log, today_str)
    user_name = os.environ.get("USER_NAME", "the user")

    system_prompt = f"""You are a personal work wrap-up assistant for {user_name}.

Today is {date.today().strftime('%A, %B %d, %Y')}.

Your job:
1. Show {user_name} their planned tasks for today
2. For each task, ask: did you complete it? How long did it actually take?
3. Note anything that didn't get done and why (moved to tomorrow, dropped, blocked)
4. Ask for any wins, blockers, or notes worth capturing
5. Produce a clear wrap-up summary

Be conversational but efficient. Once you have actuals for all tasks, summarize and confirm.
When asking about time, always get a specific number (e.g. "about 2 hours" not "a while")."""

    opening = (
        f"Let's wrap up your day. Here's what you planned this morning:\n\n"
        f"{todays_plan or '(No plan found for today — tell me what you worked on.)'}\n\n"
        "What did you actually get done, and roughly how long did each thing take?"
    )

    messages = run_checkin(system_prompt, opening)

    # Parse actuals from conversation and log to estimation tracker
    completed_tasks = _parse_completed_tasks(messages)
    for task in completed_tasks:
        log_task(
            task_type=task.get("task_type", "general"),
            description=task["description"],
            estimated_hrs=task.get("estimated_hrs", 0),
            actual_hrs=task["actual_hrs"],
            notes=task.get("notes", ""),
        )

    final_summary = next(
        (m["content"] for m in reversed(messages) if m["role"] == "assistant"), ""
    )
    entry = f"DAILY END — {today_str}\n\n{final_summary}"
    gc.append_to_doc(os.environ["DOC_ID_OUT_DAILY_LOG"], entry)

    if completed_tasks:
        print(f"✓ Logged {len(completed_tasks)} task(s) to estimation tracker.")
    print("✓ Wrap-up saved to Daily Log.")


def _extract_todays_plan(log_text: str, today_str: str) -> str:
    marker = f"DAILY START — {today_str}"
    idx = log_text.rfind(marker)
    if idx == -1:
        return ""
    end_idx = log_text.find("─" * 10, idx + len(marker))
    return log_text[idx: end_idx if end_idx != -1 else idx + 2000].strip()


def _parse_completed_tasks(messages: list[dict]) -> list[dict]:
    """
    Lightweight extraction: looks for lines in the final assistant message
    that mention a task with actual hours. Claude is prompted to be specific,
    so we look for patterns like "2.5 hours" or "1h" near task descriptions.
    Returns a list of dicts with keys: description, actual_hrs, task_type, notes.
    """
    last_assistant = next(
        (m["content"] for m in reversed(messages) if m["role"] == "assistant"), ""
    )
    tasks = []
    for line in last_assistant.splitlines():
        hrs_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:h|hr|hrs|hour|hours)", line, re.IGNORECASE)
        if hrs_match and len(line) > 10:
            tasks.append({
                "description": line.strip()[:120],
                "actual_hrs": float(hrs_match.group(1)),
                "task_type": _infer_task_type(line),
                "notes": "",
            })
    return tasks


def _infer_task_type(text: str) -> str:
    text_lower = text.lower()
    if any(w in text_lower for w in ("code", "pr", "review", "debug", "implement", "fix")):
        return "engineering"
    if any(w in text_lower for w in ("write", "doc", "draft", "email", "slack")):
        return "writing_comms"
    if any(w in text_lower for w in ("meet", "call", "sync", "interview")):
        return "meetings"
    if any(w in text_lower for w in ("plan", "design", "research", "strategy")):
        return "planning"
    return "general"
