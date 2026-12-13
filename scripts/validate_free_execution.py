"""Fail-closed policy check for the zero-cost GitHub Actions workflow.

Uses only the Python standard library. It validates the workflow contract; it
does not execute deployments, contact external services, or read credentials.
"""
from pathlib import Path
import sys

WORKFLOW = Path(".github/workflows/free-execution.yml")
FORBIDDEN = (
    "secrets.",
    "ANTHROPIC_API_KEY",
    "OPENAI_API_KEY",
    "RAILWAY_TOKEN",
    "RAILWAY_API_TOKEN",
    "railway up",
    "railway deploy",
    "environment:",
    "schedule:",
)
ALLOWED_ACTIONS = {"actions/checkout@v4"}
PRODUCTION_WORKFLOW = Path(".github/workflows/tests.yml")
PRODUCTION_PROBES = ("nieve-production.up.railway.app", "railway-readonly-health")
TEST_WORKFLOW = Path(".github/workflows/tests.yml")


def main() -> int:
    if not WORKFLOW.is_file():
        print(f"FAIL: missing {WORKFLOW}")
        return 1
    text = WORKFLOW.read_text(encoding="utf-8")
    errors = []
    for token in FORBIDDEN:
        if token.lower() in text.lower():
            errors.append(f"forbidden workflow token: {token}")
    if "permissions:\n  contents: read" not in text:
        errors.append("workflow must grant only contents: read")
    if "runs-on: ubuntu-latest" not in text:
        errors.append("workflow must use the standard ubuntu-latest runner")
    if "timeout-minutes: 5" not in text:
        errors.append("workflow must set timeout-minutes: 5")
    if "concurrency:" not in text or "cancel-in-progress: true" not in text:
        errors.append("workflow must cancel superseded runs")
    actions = {
        line.strip().split("uses:", 1)[1].strip()
        for line in text.splitlines()
        if "uses:" in line
    }
    unexpected = actions - ALLOWED_ACTIONS
    if unexpected:
        errors.append("unapproved actions: " + ", ".join(sorted(unexpected)))
    if errors:
        for error in errors:
            print(f"FAIL: {error}")
        return 1
    if "push:\\n    branches: [main]" not in text or "  pull_request:" not in text:
        errors.append("free policy workflow must run on pull requests and main pushes only")
    if TEST_WORKFLOW.is_file():
        test_text = TEST_WORKFLOW.read_text(encoding="utf-8")
        if "on: [push, pull_request]" in test_text or "push:\\n  pull_request:" in test_text:
            errors.append("tests workflow must not run twice for every pull request branch push")
    if PRODUCTION_WORKFLOW.is_file():
        production_text = PRODUCTION_WORKFLOW.read_text(encoding="utf-8").lower()
        for token in PRODUCTION_PROBES:
            if token in production_text:
                errors.append(f"production probe found in automated CI: {token}")
    if errors:
        for error in errors:
            print(f"FAIL: {error}")
        return 1
    print("PASS: free workflow is bounded; automated CI contains no Railway production health probes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
