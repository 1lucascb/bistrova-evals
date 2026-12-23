# Bistrova ordering assistant

An AI restaurant assistant that helps customers browse the menu, place orders, calculate totals, and send paid orders to the kitchen.

## Run locally

Requirements: Python 3.13+ and [uv](https://docs.astral.sh/uv/).

```powershell
uv sync
$env:GROQ_API_KEY = "your-groq-api-key"
uv run python src/main.py
```

Enter a message at the `You:` prompt. Type `quit` or `exit` to close the session. The assistant uses the configured Groq model and keeps conversation history for the duration of the process.

## Project layout

- `src/main.py`: terminal application entry point.
- `src/bistrova/domain/`: menu and order data models.
- `src/bistrova/services/`: order business logic.
- `src/bistrova/agent/`: assistant setup, prompt, and tool definitions.

The menu and order modules provide the application domain. Payment verification and kitchen notification still need integrations before orders can be processed end to end.

## Running evaluations

Set `GROQ_API_KEY` (and `GOOGLE_API_KEY` for decision-model judge tests in `test_decision.py`), then run:

```powershell
uv run pytest
```

Each run automatically exports:

- `reports/eval-report.md`: Markdown summary suitable for PR comments.
- `reports/eval-report.json`: structured JSON report with per-test status, duration, tokens, and failure details.

Customize output paths or disable report generation with `--eval-report-md`, `--eval-report-json`, or `--no-eval-report`.

### Pull request CI

The GitHub Actions workflow in `.github/workflows/evals.yml` runs on every PR targeting `main`, uploads both report files as workflow artifacts, and creates or updates a Markdown PR comment summarizing passed, failed, skipped, and errored cases. Configure `GROQ_API_KEY` and `GOOGLE_API_KEY` as repository secrets.
