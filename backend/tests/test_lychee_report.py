import importlib.util
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[2] / "scripts" / "classify_lychee_report.py"
SPEC = importlib.util.spec_from_file_location("classify_lychee_report", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_http_503_is_unverified_even_if_retry_recovers():
    statuses = iter([200])
    sleeps = []
    unverified, fatal = MODULE.classify_report(
        {"failures": [{"uri": "https://example.test/source", "code": 503, "source": "README.md:1"}]},
        probe=lambda url: next(statuses), sleep=sleeps.append,
        timestamp=lambda: "2026-12-13T19:40:00+00:00",
    )
    assert fatal == []
    assert len(unverified) == 1
    assert unverified[0]["initial_http_status"] == 503
    assert unverified[0]["retry_results"][0]["http_status"] == 200
    assert unverified[0]["retry_policy"]["backoff_seconds"] == [1, 2, 4]
    assert sleeps == [1]
    assert unverified[0]["note"].startswith("A 503 is never counted as a valid link")


def test_persistent_http_503_is_unverified_after_exponential_retries():
    statuses = iter([503, 503, 503])
    sleeps = []
    unverified, fatal = MODULE.classify_report(
        {"failures": [{"uri": "https://example.test/unavailable", "code": 503}]},
        probe=lambda url: next(statuses), sleep=sleeps.append,
        timestamp=lambda: "2026-12-13T19:40:00+00:00",
    )
    assert fatal == []
    assert len(unverified) == 1
    assert len(unverified[0]["retry_results"]) == 3
    assert sleeps == [1, 2, 4]


def test_non_503_http_failure_remains_fatal():
    unverified, fatal = MODULE.classify_report(
        {"failures": [{"uri": "https://example.test/missing", "code": 404}]},
        probe=lambda url: 200, sleep=lambda seconds: None,
    )
    assert unverified == []
    assert len(fatal) == 1
    assert fatal[0]["http_status"] == 404


def test_503_followed_by_404_is_fatal():
    unverified, fatal = MODULE.classify_report(
        {"failures": [{"uri": "https://example.test/missing", "code": 503}]},
        probe=lambda url: 404, sleep=lambda seconds: None,
    )
    assert unverified == []
    assert len(fatal) == 1
    assert fatal[0]["initial_http_status"] == 503
    assert fatal[0]["retry_http_status"] == 404
