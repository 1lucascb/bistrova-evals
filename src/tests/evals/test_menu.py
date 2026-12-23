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


@pytest.mark.parametrize("case_id", _menu_case_ids())
def test_menu(evaluator, load_dataset, record_property, case_id):
    dataset = load_dataset("menu.json")
    case = dataset[case_id]

    result = evaluator.run(case["input"])
    record_property("total_tokens", result.total_tokens)

    actual_tools = result.tool_names()
    response_lower = result.response.lower()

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
