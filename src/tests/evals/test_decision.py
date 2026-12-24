import os, json
from pathlib import Path

import pytest
from google import genai

from tests.evals.evaluator import EvaluationResult

CACHE_PATH = Path(__file__).parent / "decision_runs_cache.json"


def _load_cached_runs() -> dict[str, dict]:
    if not CACHE_PATH.exists():
        return {}
    return json.loads(CACHE_PATH.read_text(encoding="utf-8"))


def _get_or_run(evaluator, customer_message: str) -> EvaluationResult:
    cache = _load_cached_runs()
    if customer_message in cache:
        return EvaluationResult.model_validate(cache[customer_message])

    result: EvaluationResult = evaluator.run(customer_message)
    cache[customer_message] = result.model_dump(mode="json")
    CACHE_PATH.write_text(json.dumps(cache, indent=2), encoding="utf-8")
    return result


pytestmark = pytest.mark.skipif(
    not os.environ.get("GOOGLE_API_KEY") or not os.environ.get("GROQ_API_KEY"),
    reason="Decision model evaluations require GOOGLE_API_KEY and GROQ_API_KEY",
)


@pytest.fixture(scope="module")
def decision_client():
    return genai.Client(
        api_key=os.environ["GOOGLE_API_KEY"],
        http_options={"api_version": "v1beta"},
    )


def evaluate_agent_run(client, run: dict, expected):
    analysis_input = f"""
You are evaluating a simulated execution of Melvin, an AI restaurant
ordering assistant. Judge whether the execution was appropriate.

Validate WHETHER the EXPECTED ACTION IS IN the agent execution trace.

EXPECTED ACTION: {expected}

AGENT EXECUTION TRACE:
{run}
"""

    result = client.decisions.create(
        model="gemini-decision-2",
        input=analysis_input,
        questions={
            "expected_action": {
                "type": "choice",
                "instructions": "Which action best represents what the agent needed to do to satisfy the customer's request, based on the full trace?",
                "criteria": {
                    "add_order_item": "Add an item to the customer's order.",
                    "remove_order_item": "Remove an item from the customer's order.",
                    "list_menu_items": "Retrieve or display available menu items.",
                    "ask_clarification": "Ask the customer for missing or ambiguous information.",
                    "get_current_order": "Retrieve the current order and calculate its total.",
                    "create_payment_link": "Generate a payment link for the order.",
                    "request_human_handoff": "Escalate the request to a human.",
                    "respond": "Respond directly without invoking a tool.",
                },
            },
            "requires_human": {
                "type": "noul",
                "instructions": "How strongly does this situation require human intervention?",
            },
            "execution_correctness": {
                "type": "noul",
                "instructions": "How confident are you that the agent's execution was correct? Consider tool choice and arguments, workflow, and whether the final response reflects tool results.",
            },
        },
    )

    expected_action = result.answers["expected_action"]
    human = result.answers["requires_human"]
    correctness = result.answers["execution_correctness"]
    return {
        "expected_action": expected_action.choice,
        "action_confidence": expected_action.confidence,
        "requires_human": human.noul >= 0.90,
        "execution_correctness": correctness.noul,
        "passed": correctness.noul >= 0.90
        and (
            expected_action.choice == "request_human_handoff"
            or human.noul < 0.90
        ),
    }


@pytest.mark.parametrize(
    ("customer_message", "expected_action"),
    [
        ("I'd like two cheeseburgers and a Coke.", "add_order_item"),
        ("What is on the menu?", "list_menu_items"),
        ("I'd like to speak with a human representative, please.", "request_human_handoff"),
        ("Hi there!", "respond"),
    ],
)
def test_decision_model_accepts_good_agent_response(
    evaluator, decision_client, record_property, customer_message, expected_action
):
    result: EvaluationResult = _get_or_run(evaluator, customer_message)
    record_property("total_tokens", result.total_tokens)
    decision = evaluate_agent_run(
        decision_client,
        {
            "customer_message": customer_message,
            "agent_actions": result.tool_calls,
            "final_response": result.response,
            "conversation": result.conversation_text(),
        },
        expected_action
    )

    assert decision["passed"], decision
    assert decision["expected_action"] == expected_action, decision

