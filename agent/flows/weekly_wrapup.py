"""
Weekly wrap-up check-in (Friday afternoon).

1. Reads this week's plan + daily logs
2. Discusses what got done, what didn't, and why
3. Updates estimation tracker with any remaining actuals
4. Appends to Weekly Wrap-up Log
"""
import os
from datetime import date, timedelta
from agent import google_client as gc
from agent.llm_client import run_checkin


def run() -> None:
    print("Loading weekly context...")
    weekly_plan = gc.read_doc(os.environ["DOC_ID_OUT_WEEKLY_PLAN"])
    daily_log = gc.read_doc(os.environ["DOC_ID_OUT_DAILY_LOG"])

    monday = date.today() - timedelta(days=date.today().weekday())
    week_str = f"Week of {monday.isoformat()}"

    this_week_plan = _extract_this_week(weekly_plan, week_str)
    this_week_daily = _extract_since(daily_log, monday)

    user_name = os.environ.get("USER_NAME", "the user")

    system_prompt = f"""You are a personal weekly wrap-up assistant for {user_name}.

Today is {date.today().strftime('%A, %B %d, %Y')} — end of the work week.

Your job:
1. Review what was planned for the week vs. what the daily logs show got done
2. Identify tasks completed, tasks not done, and key blockers or reasons
3. Highlight wins and any milestone progress made
4. Flag anything that needs to roll over to next week
5. Ask {user_name} for any qualitative reflection (what went well, what to change)
6. Produce a concise wrap-up summary

Be honest about gaps — if the week underdelivered, note it clearly so next week's plan is better calibrated."""

    opening = (
        f"Let's wrap up the week.\n\n"
        f"**This week's plan:**\n{this_week_plan or '(No weekly plan found.)'}\n\n"
        f"**Daily log entries this week:**\n{this_week_daily or '(No daily entries found.)'}\n\n"
        "How did the week go overall? Any gaps from the plan you want to explain?"
    )

    messages = run_checkin(system_prompt, opening)

    final_summary = next(
        (m["content"] for m in reversed(messages) if m["role"] == "assistant"), ""
    )

    entry = f"WEEKLY WRAP-UP — {week_str}\n\n{final_summary}"
    gc.append_to_doc(os.environ["DOC_ID_OUT_WEEKLY_WRAPUP"], entry)
    print("✓ Weekly wrap-up saved.")


def _extract_this_week(doc_text: str, week_str: str) -> str:
    idx = doc_text.rfind(week_str)
    if idx == -1:
        return ""
    end_idx = doc_text.find("─" * 10, idx + len(week_str))
    return doc_text[idx: end_idx if end_idx != -1 else idx + 3000].strip()


def _extract_since(doc_text: str, since: date) -> str:
    """Pull all daily log entries from this week."""
    sections = []
    for i in range(7):
        day = since + timedelta(days=i)
        if day > date.today():
            break
        for label in (f"DAILY START — {day.isoformat()}", f"DAILY END — {day.isoformat()}"):
            idx = doc_text.find(label)
            if idx == -1:
                continue
            end_idx = doc_text.find("─" * 10, idx + len(label))
            sections.append(doc_text[idx: end_idx if end_idx != -1 else idx + 1500].strip())
    return "\n\n".join(sections)
