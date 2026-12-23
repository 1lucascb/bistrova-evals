"""Export pytest evaluation results as JSON and Markdown reports."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPORT_MARKER = "<!-- bistrova-eval-report -->"
MAX_ERROR_CHARS = 1500

STATUS_BADGES = {
    "passed": "✅ Passed",
    "failed": "❌ Failed",
    "skipped": "⏭️ Skipped",
    "error": "💥 Error",
}


@dataclass
class TestCaseReport:
    nodeid: str
    file: str
    name: str
    status: str
    duration_seconds: float
    total_tokens: int | None = None
    error: str | None = None
    skip_reason: str | None = None


@dataclass
class EvalReportSummary:
    generated_at: str
    exit_status: int
    total: int
    passed: int
    failed: int
    skipped: int
    errors: int
    pass_rate: float
    duration_seconds: float
    total_tokens: int
    cases: list[TestCaseReport] = field(default_factory=list)


def _truncate(text: str, limit: int = MAX_ERROR_CHARS) -> str:
    text = text.strip()
    if len(text) <= limit:
        return text
    return f"{text[:limit].rstrip()}\n... (truncated)"


def _escape_md_cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def build_summary(
    cases: list[TestCaseReport],
    exit_status: int,
    duration_seconds: float,
) -> EvalReportSummary:
    counts = {"passed": 0, "failed": 0, "skipped": 0, "error": 0}
    total_tokens = 0

    for case in cases:
        if case.status in counts:
            counts[case.status] += 1
        if case.total_tokens:
            total_tokens += case.total_tokens

    executed = counts["passed"] + counts["failed"] + counts["error"]
    pass_rate = (counts["passed"] / executed * 100.0) if executed > 0 else 0.0

    return EvalReportSummary(
        generated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        exit_status=int(exit_status),
        total=len(cases),
        passed=counts["passed"],
        failed=counts["failed"],
        skipped=counts["skipped"],
        errors=counts["error"],
        pass_rate=round(pass_rate, 1),
        duration_seconds=round(duration_seconds, 2),
        total_tokens=total_tokens,
        cases=cases,
    )


def render_markdown(summary: EvalReportSummary) -> str:
    if summary.failed > 0 or summary.errors > 0:
        headline = "❌ Evaluation Report — Failed"
    elif summary.passed > 0:
        headline = "✅ Evaluation Report — Passed"
    elif summary.skipped > 0:
        headline = "⏭️ Evaluation Report — All Tests Skipped"
    else:
        headline = "⚠️ Evaluation Report — No Tests Executed"

    lines = [
        REPORT_MARKER,
        f"## {headline}",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        f"| Total | {summary.total} |",
        f"| Passed | {summary.passed} |",
        f"| Failed | {summary.failed} |",
        f"| Skipped | {summary.skipped} |",
        f"| Errors | {summary.errors} |",
        f"| Pass rate | {summary.pass_rate:.1f}% |",
        f"| Duration | {summary.duration_seconds:.2f}s |",
    ]

    if summary.total_tokens > 0:
        lines.append(f"| Total tokens | {summary.total_tokens:,} |")

    lines.extend(["", "### Test Cases", ""])

    if not summary.cases:
        lines.append("_No test cases were collected._")
    else:
        show_tokens = summary.total_tokens > 0
        if show_tokens:
            lines.append("| Status | Suite | Test | Duration | Tokens | Note |")
            lines.append("| --- | --- | --- | --- | --- | --- |")
        else:
            lines.append("| Status | Suite | Test | Duration | Note |")
            lines.append("| --- | --- | --- | --- | --- |")

        for case in summary.cases:
            badge = STATUS_BADGES.get(case.status, case.status)
            note = ""
            if case.skip_reason:
                note = _escape_md_cell(case.skip_reason)
            elif case.error:
                note_line = _extract_error_summary(case.error)
                if len(note_line) > 100:
                    note_line = note_line[:97] + "..."
                note = _escape_md_cell(note_line)

            row = [
                badge,
                f"`{_escape_md_cell(case.file)}`",
                f"`{_escape_md_cell(case.name)}`",
                f"{case.duration_seconds:.2f}s",
            ]
            if show_tokens:
                row.append(
                    f"{case.total_tokens:,}" if case.total_tokens is not None else "—"
                )
            row.append(note or "—")
            lines.append(f"| {' | '.join(row)} |")

    failures = [case for case in summary.cases if case.status in {"failed", "error"}]
    if failures:
        lines.extend(["", "### Failure Details", ""])
        for case in failures:
            error_text = _truncate(case.error or "No error details captured.")
            lines.extend(
                [
                    "<details>",
                    f"<summary>{STATUS_BADGES[case.status]} <code>{_escape_md_cell(case.nodeid)}</code></summary>",
                    "",
                    "```text",
                    error_text,
                    "```",
                    "",
                    "</details>",
                    "",
                ]
            )

    lines.extend(["", f"_Generated at {summary.generated_at} UTC_"])
    return "\n".join(lines).rstrip() + "\n"


def write_json_report(summary: EvalReportSummary, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(asdict(summary), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def write_markdown_report(summary: EvalReportSummary, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_markdown(summary), encoding="utf-8")


class EvalReportCollector:
    """Tracks pytest outcomes across setup, call, and teardown phases."""

    def __init__(self) -> None:
        self._cases: dict[str, TestCaseReport] = {}

    def record(self, report: Any) -> None:
        nodeid: str = report.nodeid
        file_part, _, test_name = nodeid.partition("::")
        file_name = Path(file_part).name
        duration = float(getattr(report, "duration", 0.0) or 0.0)

        existing = self._cases.get(nodeid)
        tokens = _extract_tokens(getattr(report, "user_properties", None))

        if report.when == "setup":
            if report.failed:
                self._cases[nodeid] = TestCaseReport(
                    nodeid=nodeid,
                    file=file_name,
                    name=test_name or nodeid,
                    status="error",
                    duration_seconds=duration,
                    total_tokens=tokens,
                    error=_extract_error_details(report.longrepr),
                )
            elif report.skipped:
                self._cases[nodeid] = TestCaseReport(
                    nodeid=nodeid,
                    file=file_name,
                    name=test_name or nodeid,
                    status="skipped",
                    duration_seconds=duration,
                    total_tokens=tokens,
                    skip_reason=_extract_skip_reason(report.longrepr),
                )
            return

        if report.when == "call":
            if report.passed:
                status = "passed"
                error = None
                skip_reason = None
            elif report.failed:
                status = "failed"
                error = _extract_error_details(report.longrepr)
                skip_reason = None
            else:
                status = "skipped"
                error = None
                skip_reason = _extract_skip_reason(report.longrepr)

            self._cases[nodeid] = TestCaseReport(
                nodeid=nodeid,
                file=file_name,
                name=test_name or nodeid,
                status=status,
                duration_seconds=duration,
                total_tokens=tokens,
                error=error,
                skip_reason=skip_reason,
            )
            return

        if report.when == "teardown":
            if existing is None:
                return
            existing.duration_seconds += duration
            if tokens is not None:
                existing.total_tokens = tokens
            if report.failed and existing.status == "passed":
                existing.status = "error"
                existing.error = _extract_error_details(report.longrepr)

    @property
    def cases(self) -> list[TestCaseReport]:
        return list(self._cases.values())


def _extract_error_details(longrepr: Any) -> str:
    """Extract the failure message without test source code or local dumps."""
    reprcrash = getattr(longrepr, "reprcrash", None)
    message = getattr(reprcrash, "message", None)
    if isinstance(message, str) and message.strip():
        return _truncate(message)

    text = str(longrepr)
    error_lines = [
        stripped[2:].strip()
        for line in text.splitlines()
        if (stripped := line.strip()).startswith("E ")
    ]
    if error_lines:
        return _truncate("\n".join(error_lines))

    return _truncate(text)


def _extract_error_summary(error_text: str) -> str:
    lines = [ln.strip() for ln in error_text.splitlines() if ln.strip()]
    for line in lines:
        if line.startswith("E "):
            return line[2:].strip()
    return lines[0] if lines else ""


def _extract_tokens(user_properties: Any) -> int | None:
    if not user_properties:
        return None
    for key, value in user_properties:
        if key == "total_tokens" and isinstance(value, int):
            return value
    return None


def _extract_skip_reason(longrepr: Any) -> str:
    if isinstance(longrepr, tuple) and len(longrepr) == 3:
        return str(longrepr[2]).removeprefix("Skipped: ").strip()
    return str(longrepr).removeprefix("Skipped: ").strip()
