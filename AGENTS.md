# Work Manager — Agent Instructions

This file is read by AI coding-agent CLIs (Claude Code, Cursor, Cline, Aider,
Copilot CLI, etc.) when the user asks for a check-in. It tells the agent how
to drive the daily/weekly/monthly planning flows by calling the helper
scripts in `scripts/`.

> If you are running this project standalone via `python main.py <flow>`,
> ignore this file — `main.py` runs the flows directly without an external
> agent driver.

## Planning rules (apply to all flows)

- **The proposed slate is authoritative.** When `scripts/load_context.py`
  outputs a "Proposed slate" or "Proposed tasks today" section, treat that
  as the starting point. Don't drop tasks from it or add tasks not in it
  without the user's explicit instruction.
- **Use hours from context output verbatim.** Don't re-estimate or round.
  For in-progress tasks the output shows `remaining=Xh` — use that. For
  open tasks it shows `est=Xh` — use that.
- **Only suggest tasks from the backlog output.** Milestone-sheet tasks
  are progress-tracking artifacts and can be stale. The master backlog is
  the authoritative task source.
- **Notes field contains scheduling constraints.** If a task line includes
  `NOTE:`, read it before including the task. Apply judgment: e.g.
  `month-end` means don't schedule until the last ~3 days of the month;
  `triggered on revenue` means don't schedule until revenue exists.
- **After daily-end check-ins**, update `Remaining_Hrs` in the master
  backlog for any in-progress tasks based on actuals logged.

## Running scripts

All scripts assume the project root is the working directory and the
package dependencies in `requirements.txt` are importable. Set this up
once with a virtualenv:

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Then run scripts as:

```bash
python scripts/<script>.py [args]
```

---

## Daily Start Check-in
Triggered by: "daily start check-in" or "start of day check-in" or similar

1. Run `scripts/load_context.py daily-start` and read the output.
2. Using the estimation bias + context, propose a concrete task list for
   today:
   - Each task: description, task_type, estimated hours
   - Total should be realistic (6–8 productive hours)
   - Reference estimation bias to adjust estimates
3. Discuss and refine with the user until the plan is agreed.
4. Save the final plan:
   `scripts/save_artifact.py DOC_ID_OUT_DAILY_LOG "DAILY START — YYYY-MM-DD\n\n<plan text>"`

## Daily End Check-in
Triggered by: "daily end check-in" or "end of day check-in" or similar

1. Run `scripts/load_context.py daily-end` (includes today's plan).
2. Ask the user what got done and how long each task actually took (get
   specific hours).
3. For each completed task:
   `scripts/log_task.py <task_type> "<description>" <est_hrs> <actual_hrs> "<notes>"`
4. Note anything not completed and why.
5. Save wrap-up:
   `scripts/save_artifact.py DOC_ID_OUT_DAILY_LOG "DAILY END — YYYY-MM-DD\n\n<summary>"`

## Weekly Plan Check-in
Triggered by: "weekly plan check-in" or "plan my week" or similar

1. Run `scripts/load_context.py weekly-plan`.
2. Identify milestone progress and upcoming deadlines.
3. Propose a task slate for the week mapped to milestones, with hours per
   task and a weekly total.
4. Refine with the user.
5. Save:
   `scripts/save_artifact.py DOC_ID_OUT_WEEKLY_PLAN "WEEKLY PLAN — Week of YYYY-MM-DD\n\n<plan>"`

## Weekly Wrap-up Check-in
Triggered by: "weekly wrap-up" or "week wrap-up" or similar

1. Run `scripts/load_context.py weekly-wrapup`.
2. Review planned vs. actual from the week's daily logs.
3. Discuss wins, gaps, blockers.
4. Log any remaining task actuals via `scripts/log_task.py`.
5. Save:
   `scripts/save_artifact.py DOC_ID_OUT_WEEKLY_WRAPUP "WEEKLY WRAP-UP — Week of YYYY-MM-DD\n\n<summary>"`

## Monthly Review Check-in
Triggered by: "monthly review" or "monthly check-in" or similar

1. Run `scripts/load_context.py monthly-review`.
2. Synthesize last month vs. plan; identify learnings and strategic
   adjustments.
3. Propose milestone priorities and any goal changes for the coming
   month.
4. Refine with the user.
5. Save:
   `scripts/save_artifact.py DOC_ID_OUT_MONTHLY_REVIEW "MONTHLY REVIEW — Month YYYY\n\n<summary>"`
