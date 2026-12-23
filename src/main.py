import os, json
from uuid import uuid4

from agno.agent import RunEvent
from bistrova.agent.agent import agent


def main() -> None:
    """Start a single customer session in the terminal."""
    if not os.environ.get("GROQ_API_KEY"):
        raise SystemExit(
            "GROQ_API_KEY is not set. Add it to your environment before starting the app."
        )

    # Import after checking configuration because the agent is initialized at import time.

    session_id = str(uuid4())
    print("Bistrova ordering assistant. Type 'quit' or 'exit' to end the session.")

    while True:
        try:
            message = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nSession ended.")
            return

        if message.lower() in {"quit", "exit"}:
            print("Session ended.")
            return
        if not message:
            continue

        try:
            stream = agent.run(
                message,
                stream=True,
                stream_events=True,
                user_id="customer",
                session_id=session_id
            )

            for event in stream:
                if event.event == RunEvent.tool_call_started:
                    print(f"\n[TOOL CALL] {event.tool.tool_name}")
                    print(f"Arguments: {event.tool.tool_args}")

                elif event.event == RunEvent.tool_call_completed:
                    print(f"[TOOL RESULT] {event.tool.tool_name}")
                    print(f"Result: {event.tool.result}")

                elif event.event == RunEvent.tool_call_error:
                    print(f"[TOOL ERROR] {event.tool.tool_name}")
                    print(f"Error: {event.tool.result}")

                elif event.event == RunEvent.run_content:
                    if event.content:
                        print(event.content, end="", flush=True)
                elif event.event == RunEvent.run_completed:
                    metrics = event.metrics

                    usage = {
                        "input_tokens": metrics.input_tokens if metrics else None,
                        "output_tokens": metrics.output_tokens if metrics else None,
                        "total_tokens": metrics.total_tokens if metrics else None,
                    }

                    print("\n\n[TOKEN USAGE]")
                    print(json.dumps(usage, indent=2))
        except Exception as exc:
            print(f"Assistant error: {exc}")
            continue

if __name__ == "__main__":
    main()
