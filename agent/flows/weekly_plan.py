"""
Weekly planning check-in (Monday morning).

1. Reads milestone sheets + strategy doc + recent daily logs
2. Assistant proposes the week's task slate to hit milestone targets
3. User refines via conversation
4. Appends to Weekly Plan Log
"""
import os
from datetime import date
from agent import google_client as gc
from agent.estimation_tracker import get_bias_summary
from agent.llm_client import run_checkin
from agent import context_builder


def run() -> None:
    print("Loading weekly context...")
    ctx = context_builder.build_weekly_context()
    bias = get_bias_summary()
    user_name = os.environ.get("USER_NAME", "the user")

    system_prompt = f"""You are a personal weekly planning assistant for {user_name}.

Today is {date.today().strftime('%A, %B %d, %Y')} — start of the work week.

Your job:
1. Review {user_name}'s milestones, strategy, and recent progress
2. Identify which milestones have upcoming deadlines or need focus this week
3. Propose a concrete task slate for the week — specific tasks mapped to milestones,
   with estimated hours per task and a total weekly hour budget
4. Discuss trade-offs and priorities with {user_name}
5. Finalize and confirm the week's plan

Estimation calibration:
{bias}

Be specific: name the milestone, name the task, give a number.
A typical productive week is ~30 focused hours. Flag if the proposed slate exceeds that."""

    opening = (
        f"Good morning — let's plan your week.\n\n"
        f"{ctx}\n\n"
        "Here's what I'm seeing in terms of where you stand against your milestones "
        "and what I'd suggest focusing on this week:"
    )

    messages = run_checkin(system_prompt, opening)

    final_plan = next(
        (m["content"] for m in reversed(messages) if m["role"] == "assistant"), ""
    )

    week_str = f"Week of {date.today().isoformat()}"
    entry = f"WEEKLY PLAN — {week_str}\n\n{final_plan}"
    gc.append_to_doc(os.environ["DOC_ID_OUT_WEEKLY_PLAN"], entry)
    print("✓ Weekly plan saved.")
