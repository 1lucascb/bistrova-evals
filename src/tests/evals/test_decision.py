import os

import pytest
from google import genai

from tests.evals.evaluator import EvaluationResult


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


def evaluate_agent_run(client, run: dict):
    result = client.decisions.create(
        model="gemini-decision-1",
        input=f"""
You are evaluating a simulated execution of Melvin, an AI restaurant
ordering assistant. Judge whether the execution was appropriate.

AGENT EXECUTION TRACE:
{run}
""",
        questions={
            "expected_action": {
                "type": "choice",
                "instructions": "Which action best represents what the agent needed to do to satisfy the customer's request, based on the full trace?",
                "criteria": {
                    "add_item": "Add an item to the customer's order.",
                    "remove_item": "Remove an item from the customer's order.",
                    "update_item": "Modify an existing order item or its quantity.",
                    "show_menu": "Retrieve or display available menu items.",
                    "ask_clarification": "Ask the customer for missing or ambiguous information.",
                    "calculate_total": "Calculate the current order total.",
                    "create_payment_link": "Generate a payment link for the order.",
                    "confirm_order": "Confirm the order after all required validations.",
                    "talk_to_human": "Escalate the request to a human.",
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
        "passed": human.noul < 0.90 and correctness.noul >= 0.90,
    }


@pytest.mark.parametrize(
    ("customer_message", "expected_action"),
    [
        ("I'd like two cheeseburgers and a Coke.", "add_item"),
        ("What is on the menu?", "show_menu"),
        ("I'd like a burger, but I'm not sure which one.", "ask_clarification"),
        ("I'd like to speak with a human representative, please.", "talk_to_human"),
        ("Hi there!", "respond"),
    ],
)
def test_decision_model_accepts_good_agent_response(
    evaluator, decision_client, record_property, customer_message, expected_action
):
    result: EvaluationResult = evaluator.run(customer_message)
    record_property("total_tokens", result.total_tokens)
    decision = evaluate_agent_run(
        decision_client,
        {
            "customer_message": customer_message,
            "agent_actions": result.tool_calls,
            "final_response": result.response,
            "conversation": result.conversation_text(),
        },
    )

    assert decision["passed"], decision
    assert decision["expected_action"] == expected_action, decision

