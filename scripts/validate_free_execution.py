"""Fail-closed policy check for free CI and narrowly allowlisted production health GETs.

Uses only the Python standard library. The free workflow itself cannot deploy,
read credentials, or contact production. The main-push tests workflow may make
only the exact read-only /api/health and /ready GET probes defined below.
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
CI_WORKFLOW = Path(".github/workflows/tests.yml")
PRODUCTION_PROBES = ("nieve-production.up.railway.app", "railway-readonly-health")
ALLOWED_PRODUCTION_HEALTH_STEP = """      - name: Production read-only readiness and build SHA (main push only)
        if: github.event_name == 'push' && github.ref == 'refs/heads/main'
        shell: bash
        run: |
          set -euo pipefail
          base_url="https://nieve-production.up.railway.app"
          expected_sha="${GITHUB_SHA}"
          for attempt in $(seq 1 60); do
            health="$(curl --silent --show-error --fail --max-time 10 "${base_url}/api/health" 2>/dev/null || true)"
            ready="$(curl --silent --show-error --fail --max-time 10 "${base_url}/ready" 2>/dev/null || true)"
            metadata="$(curl --silent --show-error --fail --max-time 10 "${base_url}/api/metadata" 2>/dev/null || true)"
            actual_sha="$(printf '%s' "${health}" | jq -r '.build_sha // empty' 2>/dev/null || true)"
            ready_status="$(printf '%s' "${ready}" | jq -r '.status // empty' 2>/dev/null || true)"
            auto_init="$(printf '%s' "${health}" | jq -r 'if .persistence.auto_init == null then "missing" else (.persistence.auto_init | tostring) end' 2>/dev/null || true)"
            forecast_mode="$(printf '%s' "${metadata}" | jq -r '.forecast_mode // empty' 2>/dev/null || true)"
            scheduler_enabled="$(printf '%s' "${metadata}" | jq -r 'if .ingestion_scheduler_enabled == null then "missing" else (.ingestion_scheduler_enabled | tostring) end' 2>/dev/null || true)"
            geospatial_enabled="$(printf '%s' "${metadata}" | jq -r 'if .geoprocessing_api_enabled == null then "missing" else (.geoprocessing_api_enabled | tostring) end' 2>/dev/null || true)"
            commercial_configured="$(printf '%s' "${metadata}" | jq -r 'if .commercial_forecast_configured == null then "false" else (.commercial_forecast_configured | tostring) end' 2>/dev/null || true)"
            if [ "${actual_sha}" = "${expected_sha}" ] && [ "${ready_status}" = "ready" ] && [ "${auto_init}" = "false" ] && [ "${forecast_mode}" = "public" ] && [ "${commercial_configured}" = "false" ] && [ "${scheduler_enabled}" = "true" ] && [ "${geospatial_enabled}" = "false" ]; then
              echo "production_readiness=ready"
              echo "production_build_sha=${actual_sha}"
              echo "persistence_auto_init=${auto_init}"
              echo "forecast_mode=${forecast_mode}"
              echo "ingestion_scheduler_enabled=${scheduler_enabled}"
              echo "geoprocessing_api_enabled=${geospatial_enabled}"
              echo "commercial_forecast_configured=${commercial_configured}"
              exit 0
            fi
            sleep 5
          done
          echo "production_readiness_or_release_scope_not_verified" >&2
          echo "expected_sha=${expected_sha}" >&2
          echo "actual_sha=${actual_sha:-missing}" >&2
          echo "ready_status=${ready_status:-missing}" >&2
          echo "persistence_auto_init=${auto_init:-missing}" >&2
          echo "forecast_mode=${forecast_mode:-missing}" >&2
          echo "ingestion_scheduler_enabled=${scheduler_enabled:-missing}" >&2
          echo "geoprocessing_api_enabled=${geospatial_enabled:-missing}" >&2
          echo "commercial_forecast_configured=${commercial_configured:-missing}" >&2
          exit 1
"""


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
    if "push:\n    branches: [main]" not in text or "  pull_request:" not in text:
        errors.append("free policy workflow must run on pull requests and main pushes only")
    if CI_WORKFLOW.is_file():
        production_text = CI_WORKFLOW.read_text(encoding="utf-8")
        if "  push:\n    branches: [main]" not in production_text:
            errors.append("tests workflow must restrict push runs to main")
        if "concurrency:" not in production_text or "cancel-in-progress: true" not in production_text:
            errors.append("tests workflow must cancel superseded runs")
        if production_text.count(ALLOWED_PRODUCTION_HEALTH_STEP) != 1:
            errors.append("tests workflow must contain exactly one allowlisted main-push health GET step")
        production_text = production_text.replace(ALLOWED_PRODUCTION_HEALTH_STEP, "").lower()
        for token in PRODUCTION_PROBES:
            if token in production_text:
                errors.append(f"unapproved production probe found in automated CI: {token}")
    if errors:
        for error in errors:
            print(f"FAIL: {error}")
        return 1
    print("PASS: free workflow is bounded; tests CI permits only the exact main-push read-only health GET allowlist")
    return 0


if __name__ == "__main__":
    sys.exit(main())
