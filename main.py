"""
Entry point for the work manager agent.

Usage:
  python main.py daily-start
  python main.py daily-end
  python main.py weekly-plan
  python main.py weekly-wrapup
  python main.py monthly-review
"""
import sys
from dotenv import load_dotenv

load_dotenv()

FLOWS = {
    "daily-start": "agent.flows.daily_start",
    "daily-end": "agent.flows.daily_end",
    "weekly-plan": "agent.flows.weekly_plan",
    "weekly-wrapup": "agent.flows.weekly_wrapup",
    "monthly-review": "agent.flows.monthly_review",
}


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in FLOWS:
        print(f"Usage: python main.py [{' | '.join(FLOWS)}]")
        sys.exit(1)

    flow_name = sys.argv[1]
    module = __import__(FLOWS[flow_name], fromlist=["run"])
    module.run()


if __name__ == "__main__":
    main()
