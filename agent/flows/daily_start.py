"""
Daily start check-in.

1. Reads context: to-dos, milestones, recent daily log entries, estimation bias
2. Assistant proposes a task list for today with time estimates
3. User refines via conversation
4. Appends final plan to the Daily Log Google Doc
"""
import os
from datetime import date
from agent import google_client as gc
from agent.estimation_tracker import get_bias_summary
from agent.llm_client import run_checkin
from agent import context_builder


def run() -> None:
    print("Loading your context...")
    ctx = context_builder.build_daily_context()
    bias = get_bias_summary()
    user_name = os.environ.get("USER_NAME", "the user")

    system_prompt = f"""You are a personal work planning assistant for {user_name}.

Today is {date.today().strftime('%A, %B %d, %Y')}.

Your job in this check-in:
1. Review {user_name}'s current to-dos, active milestones, and what happened yesterday
2. Propose a realistic task list for today with a time estimate for each task
3. Ask {user_name} to confirm, adjust, or reprioritize
4. Finalize the plan

Time estimation guidance — use this to calibrate your estimates:
{bias}

Be concrete and specific. For each task include: description, task type, and estimated hours.
Keep the total realistic for a working day (typically 6-8 productive hours).
Format the final agreed plan clearly with a numbered list."""

    opening = (
        f"Good morning! Let me pull up what's on your plate.\n\n"
        f"{ctx}\n\n"
        "Based on this, here's what I'd suggest for today — let me work up a plan for you."
    )

    messages = run_checkin(system_prompt, opening)

    # Extract the last assistant message as the final plan
    final_plan = next(
        (m["content"] for m in reversed(messages) if m["role"] == "assistant"), ""
    )

    entry = f"DAILY START — {date.today().isoformat()}\n\n{final_plan}"
    gc.append_to_doc(os.environ["DOC_ID_OUT_DAILY_LOG"], entry)
    print(f"✓ Plan saved to Daily Log.")
