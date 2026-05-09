"""
LLM wrapper used by the standalone Python entrypoint (`python main.py <flow>`)
to run a multi-turn check-in conversation in the terminal.

Default implementation calls the Anthropic API. To swap providers, replace
the contents of `run_checkin` — the rest of the project only depends on the
function signature.

If you drive check-ins through an external agent CLI (Claude Code, Cursor,
Cline, etc.) by reading AGENTS.md, this module is unused.
"""
import os
import anthropic

MODEL = os.environ.get("LLM_MODEL", "claude-opus-4-6")
MAX_TOKENS = 4096


def run_checkin(system_prompt: str, opening_message: str) -> list[dict]:
    """
    Starts a terminal conversation with the LLM using the given system prompt.
    The assistant opens with `opening_message`, then the user types replies.
    Returns the full message history when the user types 'done' or 'exit'.
    """
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    messages = []

    print("\n" + "=" * 60)
    print(f"Assistant: {opening_message}")
    print("=" * 60)
    print("(Type your response. Type 'done' or 'exit' when finished.)\n")

    messages.append({"role": "assistant", "content": opening_message})

    while True:
        user_input = input("You: ").strip()
        if not user_input:
            continue
        if user_input.lower() in ("done", "exit", "quit"):
            print("\nAssistant: Got it — wrapping up and saving your check-in.\n")
            break

        messages.append({"role": "user", "content": user_input})

        response = client.messages.create(
            model=MODEL,
            max_tokens=MAX_TOKENS,
            system=system_prompt,
            messages=messages,
        )
        reply = response.content[0].text
        messages.append({"role": "assistant", "content": reply})
        print(f"\nAssistant: {reply}\n")

    return messages
