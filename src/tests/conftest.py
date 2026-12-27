
import json
import os
import time
from pathlib import Path

import pytest
from dotenv import load_dotenv

from tests.evals.reporting import (
    EvalReportCollector,
    build_summary,
    write_json_report,
    write_markdown_report,
)


load_dotenv()


# Skip live evaluations when the API key isn't available.
pytestmark = pytest.mark.skipif(
    not os.environ.get("GROQ_API_KEY"),
    reason="Live evaluations require GROQ_API_KEY",
)


def pytest_addoption(parser: pytest.Parser) -> None:
    group = parser.getgroup("eval-report", "Evaluation report export")
    group.addoption(
        "--eval-report-md",
        action="store",
        default="reports/eval-report.md",
        help="Path to write the Markdown evaluation report.",
    )
    group.addoption(
        "--eval-report-json",
        action="store",
        default="reports/eval-report.json",
        help="Path to write the JSON evaluation report.",
    )
    group.addoption(
        "--no-eval-report",
        action="store_true",
        default=False,
        help="Disable exporting evaluation report files.",
    )


def pytest_configure(config: pytest.Config) -> None:
    if config.getoption("--no-eval-report") or hasattr(config, "workerinput"):
        config._eval_report_collector = None
        return

    config._eval_report_collector = EvalReportCollector()
    config._eval_report_started_at = time.monotonic()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo):
    outcome = yield
    report = outcome.get_result()
    collector = getattr(item.config, "_eval_report_collector", None)
    if collector is not None:
        collector.record(report)


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    collector = getattr(session.config, "_eval_report_collector", None)
    if collector is None:
        return

    started_at = getattr(session.config, "_eval_report_started_at", time.monotonic())
    duration = time.monotonic() - started_at
    summary = build_summary(
        cases=collector.cases,
        exit_status=exitstatus,
        duration_seconds=duration,
    )

    md_path = session.config.getoption("--eval-report-md")
    json_path = session.config.getoption("--eval-report-json")

    if md_path:
        write_markdown_report(summary, Path(md_path))
    if json_path:
        write_json_report(summary, Path(json_path))


@pytest.fixture(scope="session")
def agent():
    """Initialize the Agno agent once per test session."""
    from bistrova.agent.agent import agent

    return agent


@pytest.fixture(scope="session")
def evaluator(agent):
    """Provide a shared evaluator instance."""
    from tests.evals.evaluator import AgentEvaluator

    return AgentEvaluator(agent)


@pytest.fixture(scope="session")
def decision_client():
    """Provide a shared Google GenAI client for decision model evaluations."""
    api_key = os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        pytest.skip("Decision model evaluations require GOOGLE_API_KEY")

    from google import genai

    return genai.Client(
        api_key=api_key,
        http_options={"api_version": "v1beta"},
    )


@pytest.fixture
def app_state():
    """Provide isolated application state for each test."""
    from bistrova.state import ApplicationState

    return ApplicationState()


@pytest.fixture
def load_dataset():
    """Load a JSON evaluation dataset."""

    def _load(filename: str):
        path = Path(__file__).parent / "evals" / "datasets" / filename

        with path.open(encoding="utf-8") as file:
            return json.load(file)

    return _load
