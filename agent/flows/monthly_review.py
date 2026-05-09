"""
Monthly strategic review (1st of each month).

1. Reads all source docs + last month's weekly logs
2. Claude synthesizes what happened last month vs. plan
3. Proposes strategic adjustments for the coming month
4. User refines via conversation
5. Appends to Monthly Review Log
"""
import os
from datetime import date
from calendar import month_name
from agent import google_client as gc
from agent.llm_client import run_checkin
from agent import context_builder


def run() -> None:
    print("Loading monthly context...")
    ctx = context_builder.build_monthly_context()

    today = date.today()
    last_month = today.month - 1 if today.month > 1 else 12
    last_month_year = today.year if today.month > 1 else today.year - 1
    last_month_name = f"{month_name[last_month]} {last_month_year}"
    this_month_name = f"{month_name[today.month]} {today.year}"
    user_name = os.environ.get("USER_NAME", "the user")

    system_prompt = f"""You are a personal strategic review assistant for {user_name}.

Today is {today.strftime('%A, %B %d, %Y')} — start of a new month.

Your job:
1. Summarize what {user_name} accomplished in {last_month_name} relative to the year plan and milestones
2. Identify what was planned but not delivered, and why
3. Highlight any new information, learnings, or shifts in thinking that emerged
4. Propose concrete strategic adjustments for {this_month_name}:
   - Which milestones to prioritize
   - Any goals to defer, accelerate, or drop
   - Resource or focus changes needed
5. Confirm the adjusted plan with {user_name}

Be strategic and honest. Surface tensions between what was planned and what reality showed.
This is a monthly strategy document, not a to-do list — stay at the milestone/initiative level."""

    opening = (
        f"Good morning — time for your monthly review.\n\n"
        f"{ctx}\n\n"
        f"Let me give you a picture of how {last_month_name} went and what I'd suggest for {this_month_name}."
    )

    messages = run_checkin(system_prompt, opening)

    final_summary = next(
        (m["content"] for m in reversed(messages) if m["role"] == "assistant"), ""
    )

    entry = f"MONTHLY REVIEW — {this_month_name}\n\n{final_summary}"
    gc.append_to_doc(os.environ["DOC_ID_OUT_MONTHLY_REVIEW"], entry)
    print("✓ Monthly review saved.")
