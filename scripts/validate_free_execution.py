"""Fail-closed policy check for workflows kept manual to protect the free quota.

This validator is offline and uses only the Python standard library. Automated
push, pull-request and scheduled execution are intentionally disabled; CI can
be started explicitly by an authorized maintainer when quota is available.
"""
from pathlib import Path
import sys

FREE_WORKFLOW = Path(".github/workflows/free-execution.yml")
TEST_WORKFLOW = Path(".github/workflows/tests.yml")
MVP_WORKFLOW = Path(".github/workflows/mvp.yml")
FORBIDDEN = (
    "secrets.",
    "ANTHROPIC_API_KEY",
    "OPENAI_API_KEY",
    "RAILWAY_TOKEN",
    "RAILWAY_API_TOKEN",
    "railway up",
    "railway deploy",
    "schedule:",
)
ALLOWED_ACTIONS = {"actions/checkout@v4"}


def manual_only(path: Path, text: str, errors: list[str]) -> None:
    if not path.is_file():
        errors.append(f"missing workflow: {path}")
        return
    lines = [line.rstrip() for line in text.splitlines()]
    if "workflow_dispatch:" not in lines:
        errors.append(f"{path}: workflow_dispatch must be enabled")
    for trigger in ("  push:", "  pull_request:", "  schedule:"):
        if trigger in lines:
            errors.append(f"{path}: automatic trigger is not permitted: {trigger.strip()}")


def main() -> int:
    errors = []
    if not FREE_WORKFLOW.is_file():
        print(f"FAIL: missing {FREE_WORKFLOW}")
        return 1
    free = FREE_WORKFLOW.read_text(encoding="utf-8")
    tests = TEST_WORKFLOW.read_text(encoding="utf-8") if TEST_WORKFLOW.is_file() else ""
    mvp = MVP_WORKFLOW.read_text(encoding="utf-8") if MVP_WORKFLOW.is_file() else ""

    manual_only(FREE_WORKFLOW, free, errors)
    manual_only(TEST_WORKFLOW, tests, errors)
    manual_only(MVP_WORKFLOW, mvp, errors)

    free_lines = [line.rstrip() for line in free.splitlines()]
    for token in FORBIDDEN:
        if token.lower() in free.lower():
            errors.append(f"free workflow contains forbidden token: {token}")
    if "permissions:" not in free_lines or "  contents: read" not in free_lines:
        errors.append("free workflow must grant only contents: read")
    if "runs-on: ubuntu-latest" not in free_lines:
        errors.append("free workflow must use ubuntu-latest")
    if "timeout-minutes: 5" not in free_lines:
        errors.append("free workflow must set a five-minute timeout")
    if "concurrency:" not in free_lines or "  cancel-in-progress: true" not in free_lines:
        errors.append("free workflow must cancel superseded runs")

    actions = {
        line.strip().split("uses:", 1)[1].strip()
        for line in free.splitlines()
        if "uses:" in line
    }
    unexpected = actions - ALLOWED_ACTIONS
    if unexpected:
        errors.append("unapproved actions: " + ", ".join(sorted(unexpected)))

    for token in ("nieve-production.up.railway.app", "railway-readonly-health"):
        if token in tests.lower() or token in mvp.lower():
            errors.append(f"automated validation references production infrastructure: {token}")

    if errors:
        for error in errors:
            print(f"FAIL: {error}")
        return 1
    print("PASS: workflows are manual-only, zero-cost by default, and cannot deploy or probe production automatically")
    return 0


if __name__ == "__main__":
    sys.exit(main())
