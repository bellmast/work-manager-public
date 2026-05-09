# Work Manager

A lightweight personal work-management system that runs structured check-ins
(daily start, daily end, weekly plan, weekly wrap-up, monthly review) against
a small set of Google Docs and Sheets. The check-in conversation is driven
by an LLM — either standalone (`python main.py daily-start`) or via any
agent CLI (Claude Code, Cursor, Cline, Aider, Copilot CLI, …) that reads
[`AGENTS.md`](./AGENTS.md).

The system reads your strategy doc, milestone sheets, to-do list, and prior
check-in entries, and writes new entries back to dedicated output Docs. Over
time it builds an estimation-bias tracker so the assistant calibrates time
estimates against your actuals.

## What it does

| Flow | Reads | Produces |
| --- | --- | --- |
| Daily start | Today's to-dos, milestones, this week's plan, recent daily entries, estimation bias | A concrete task slate for today, appended to the Daily Log doc |
| Daily end | Today's plan | Per-task actuals logged to the Estimation Tracker; wrap-up appended to the Daily Log |
| Weekly plan | Milestones, monthly task backlog, last week's wrap-up | A weekly task slate appended to the Weekly Plan Log |
| Weekly wrap-up | This week's plan + daily entries | A wrap-up summary appended to the Weekly Wrap-up Log |
| Monthly review | Strategy doc, milestones, full backlog, last month's wrap-ups | A strategic review appended to the Monthly Review Log |

## Two ways to run

### 1. Via an agent CLI (recommended)

If you use [Claude Code](https://www.anthropic.com/claude-code), Cursor,
Cline, Aider, Copilot CLI, or any other AI coding-agent that supports a
project-level instruction file, simply:

1. Open this repo in the agent.
2. Tell it: `daily start check-in` (or `weekly plan check-in`, etc.).
3. The agent reads [`AGENTS.md`](./AGENTS.md), runs the right
   `scripts/load_context.py` command, proposes a plan, refines with you in
   chat, and saves the result via `scripts/save_artifact.py`.

This path doesn't need an Anthropic API key — the agent CLI handles the LLM
calls.

### 2. Standalone Python

```bash
python main.py daily-start
python main.py daily-end
python main.py weekly-plan
python main.py weekly-wrapup
python main.py monthly-review
```

The standalone path runs a multi-turn check-in directly in the terminal via
the Anthropic API (default). To swap providers, replace
[`agent/llm_client.py`](./agent/llm_client.py) — the rest of the project
only depends on its `run_checkin(system_prompt, opening_message)` signature.

## Setup

### 1. Install

```bash
git clone <this repo>
cd work-manager
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Google service account

The project reads/writes Google Docs and Sheets via a service account.

1. Go to the [Google Cloud Console](https://console.cloud.google.com),
   create (or pick) a project.
2. Enable the **Google Docs API**, **Google Sheets API**, and **Google
   Drive API**.
3. Create a service account, download its JSON key, and save it to
   `credentials/service-account.json`.
4. Create a Drive folder for this system. **Share the folder with the
   service account's email** (granting Editor access). Copy the folder ID
   from its URL.
5. Inside that folder, create your source documents (e.g. a strategy doc,
   a to-dos doc, milestone sheets). The output Docs/Sheets will be created
   automatically by `scripts/setup.py`.

### 3. Configure `.env`

```bash
cp .env.example .env
```

Fill in:

- `USER_NAME` — your name (used in assistant prompts).
- `ANTHROPIC_API_KEY` — only required for the standalone Python path.
- `GOOGLE_SERVICE_ACCOUNT_KEY` — path to the JSON key (defaults to
  `./credentials/service-account.json`).
- `SOURCE_FOLDER_ID` — the Drive folder ID from step 2.4.

### 4. Run setup

```bash
python scripts/setup.py
```

This lists the files in your Drive folder, creates the four output Docs
and the Estimation Tracker sheet, and prints a `.env` block with all the
new IDs. Paste it into `.env`.

If `setup.py` can't auto-match your source-doc filenames, edit the
`SOURCE_DOC_MAP` dict at the top of the script to match substrings of your
filenames, or copy the IDs by hand.

### 5. (Optional) Seed a master task backlog

If you want the assistant to pull from a structured task backlog (used by
the daily/weekly flows for prioritisation):

1. Create a new Google Sheet inside your Drive folder, share it with the
   service account, and add its ID to `.env` as `SHEET_ID_MASTER_BACKLOG`.
2. Edit `TASKS_RAW` in [`scripts/setup_backlog.py`](./scripts/setup_backlog.py)
   to your own tasks, then run `python scripts/setup_backlog.py`.
3. Update task status with
   `python scripts/update_task.py <task_id> "In Progress"`.

## Slack notifications (optional)

Slack reminders are entirely optional. The check-in flows themselves don't
need Slack — it's only for being pinged in your DMs at scheduled times.

To enable:

```bash
pip install -r requirements-slack.txt
```

Then either:

- **Locally**: set `SLACK_BOT_TOKEN` and `SLACK_USER_ID` in `.env` and run
  `python scripts/notify_slack.py daily-start` from any scheduler (cron,
  Task Scheduler, etc.).
- **GitHub Actions**: add `SLACK_BOT_TOKEN` and `SLACK_USER_ID` as repo
  secrets, then trigger the workflows in `.github/workflows/` via
  `workflow_dispatch` (e.g. from a cron-job.org webhook) or by adding a
  `schedule:` entry.

If either env var is unset, `scripts/notify_slack.py` exits silently —
safe to wire into a scheduler regardless.

To create a Slack bot: <https://api.slack.com/apps> → Create New App →
From scratch → add `chat:write` and `im:write` bot scopes → install to
your workspace → copy the bot token. `SLACK_USER_ID` is your own user ID
(in Slack: profile → ⋯ → Copy member ID).

## Project layout

```
.
├── AGENTS.md                  # Instructions for any AI agent CLI driving check-ins
├── main.py                    # Standalone entrypoint: python main.py <flow>
├── checkin.sh                 # Thin wrapper: bash checkin.sh <flow>
├── requirements.txt           # Core deps (no Slack)
├── requirements-slack.txt     # Optional: only if using Slack reminders
├── .env.example
├── agent/
│   ├── context_builder.py     # Assembles per-flow context from Docs/Sheets
│   ├── google_client.py       # Docs + Sheets read/write
│   ├── llm_client.py          # Anthropic-backed conversation loop (standalone path)
│   ├── slack_client.py        # Optional Slack DM sender
│   ├── estimation_tracker.py  # Logs and summarises actual vs. estimated hours
│   └── flows/                 # One module per check-in type
├── scripts/
│   ├── load_context.py        # Print context for a given flow (for agent CLIs)
│   ├── save_artifact.py       # Append text to a Google Doc
│   ├── log_task.py            # Log one completed task to the Estimation Tracker
│   ├── update_task.py         # Update a task's Status in the Master Backlog
│   ├── notify_slack.py        # Optional: send a Slack DM reminder
│   ├── setup.py               # One-time: list source files, create output docs
│   └── setup_backlog.py       # Optional: seed the Master Backlog sheet
└── .github/workflows/         # Optional: GitHub-Actions cron for Slack reminders
```

## License

MIT — see [LICENSE](./LICENSE).
