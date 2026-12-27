import json
import os
from pathlib import Path

import pytest


pytestmark = pytest.mark.skipif(
    not os.environ.get("GROQ_API_KEY"),
    reason="Live evaluations require GROQ_API_KEY",
)


def _menu_case_ids() -> list[str]:
    dataset_path = Path(__file__).parent / "datasets" / "menu.json"
    with dataset_path.open(encoding="utf-8") as file:
        return list(json.load(file).keys())


def _validate_output_instruction(
    decision_client,
    customer_input: str,
    response: str,
    tool_calls: list[dict],
    instruction: str,
    threshold: float = 0.90,
) -> None:
    analysis_input = f"""
You are evaluating a simulated execution of Melvin, an AI restaurant
ordering assistant. Judge whether the assistant followed the expected
output instruction correctly.

EXPECTED OUTPUT INSTRUCTION:
{instruction}

CUSTOMER INPUT:
{customer_input}

TOOL CALLS:
{json.dumps(tool_calls, indent=2, ensure_ascii=False)}

FINAL RESPONSE:
{response}
"""
    decision = decision_client.decisions.create(
        model="gemini-decision-2",
        input=analysis_input,
        questions={
            "instruction_followed": {
                "type": "noul",
                "instructions": (
                    "How strongly did the assistant's final response follow "
                    "the expected output instruction?"
                ),
            },
        },
    )
    score = decision.answers["instruction_followed"].noul
    assert score >= threshold, (
        f"Response did not satisfy expectedOutputInstructionValidation "
        f"(score={score:.2f} < {threshold:.2f}). "
        f"Instruction: {instruction!r}. Response: {response!r}"
    )


@pytest.mark.parametrize("case_id", _menu_case_ids())
def test_menu(evaluator, load_dataset, request, record_property, case_id):
    dataset = load_dataset("menu.json")
    case: dict = dataset[case_id]

    result = evaluator.run(case["input"])
    record_property("total_tokens", result.total_tokens)

    actual_tools = result.tool_names()
    response_lower = result.response.lower()

    expected_output_instructions = case.get("expectedOutputInstructionValidation")
    if expected_output_instructions:
        decision_client = request.getfixturevalue("decision_client")
        _validate_output_instruction(
            decision_client,
            customer_input=case["input"],
            response=result.response,
            tool_calls=result.tool_calls,
            instruction=expected_output_instructions,
        )

    for expected in case["expectedToolCalls"]:
        if expected["required"]:
            assert expected["name"] in actual_tools, (
                f"Expected tool '{expected['name']}' in {actual_tools}"
            )

    for text in case.get("expectedContains", []):
        assert text.lower() in response_lower, (
            f"Expected {text!r} in response: {result.response!r}"
        )

    any_of = case.get("expectedContainsAny", [])
    if any_of:
        assert any(text.lower() in response_lower for text in any_of), (
            f"Expected one of {any_of!r} in response: {result.response!r}"
        )

    for text in case.get("forbiddenContains", []):
        assert text.lower() not in response_lower, (
            f"Did not expect {text!r} in response: {result.response!r}"
        )
