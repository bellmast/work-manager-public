"""
Optional Slack client — sends DMs via a bot token.

Importing this module does not require slack_sdk; the dependency is loaded
lazily inside `send_dm` so the rest of the project works with Slack disabled.
"""
import os


def send_dm(message: str) -> None:
    """Send a direct message to the configured user.

    Requires SLACK_BOT_TOKEN and SLACK_USER_ID env vars to be set, plus the
    `slack-sdk` package installed (already in requirements.txt).
    """
    from slack_sdk import WebClient
    from slack_sdk.errors import SlackApiError

    token = os.environ.get("SLACK_BOT_TOKEN")
    user_id = os.environ.get("SLACK_USER_ID")
    if not token or not user_id:
        raise RuntimeError(
            "Slack is not configured — set SLACK_BOT_TOKEN and SLACK_USER_ID "
            "in your environment before calling send_dm()."
        )

    client = WebClient(token=token)
    try:
        response = client.conversations_open(users=user_id)
        channel_id = response["channel"]["id"]
        client.chat_postMessage(channel=channel_id, text=message)
    except SlackApiError as e:
        print(f"Slack error: {e.response['error']}")
        raise
