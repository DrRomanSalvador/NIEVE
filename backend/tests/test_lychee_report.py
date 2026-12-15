import importlib.util
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[2] / "scripts" / "classify_lychee_report.py"
SPEC = importlib.util.spec_from_file_location("classify_lychee_report", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def sample_report():
    return {
        "total": 15,
        "errors": 4,
        "error_map": {
            "docs/PHASE5_COVERAGE_REPORT.md": [
                {"url": "https://land.copernicus.eu/en/products/snow", "status": {"text": "Rejected status code: 503 Service Unavailable", "code": 503}, "span": {"line": 16, "column": 590}},
                {"url": "https://land.copernicus.eu/en/faq/products", "status": {"text": "Rejected status code: 503 Service Unavailable", "code": 503}, "span": {"line": 16, "column": 545}},
            ],
            "docs/PHASE5_DATA_REQUEST.md": [
                {"url": "https://land.copernicus.eu/en/products/snow", "status": {"text": "Rejected status code: 503 Service Unavailable", "code": 503}, "span": {"line": 61, "column": 512}},
                {"url": "https://land.copernicus.eu/en/faq/products", "status": {"text": "Rejected status code: 503 Service Unavailable", "code": 503}, "span": {"line": 61, "column": 580}},
            ],
        },
        "timeout_map": {},
    }


def test_503_recovered_by_retry_remains_unverified():
    statuses = iter([200, 503, 503, 503])
    sleeps = []
    unverified, fatal = MODULE.classify(
        sample_report(), request=lambda url: next(statuses), sleep=sleeps.append,
        clock=lambda: "2026-12-13T20:00:00+00:00",
    )
    assert fatal == []
    assert len(unverified) == 2
    assert unverified[0]["initial_http_status"] == 503
    assert unverified[0]["retry_results"][0]["http_status"] == 200
    assert unverified[0]["occurrences"] == 2
    assert sleeps == [1, 1, 2, 4]


def test_persistent_503_is_unverified_and_retries_with_backoff():
    report = {"total": 1, "error_map": {"docs/x.md": [
        {"url": "https://example.test/x", "status": {"code": 503, "text": "503"}}
    ]}, "timeout_map": {}}
    statuses = iter([503, 503, 503])
    sleeps = []
    unverified, fatal = MODULE.classify(report, request=lambda url: next(statuses), sleep=sleeps.append,
                                        clock=lambda: "2026-12-13T20:00:00+00:00")
    assert fatal == []
    assert len(unverified) == 1
    assert sleeps == [1, 2, 4]
    assert len(unverified[0]["retry_results"]) == 3


def test_503_followed_by_404_is_fatal():
    report = {"total": 1, "error_map": {"docs/x.md": [
        {"url": "https://example.test/x", "status": {"code": 503, "text": "503"}}
    ]}, "timeout_map": {}}
    unverified, fatal = MODULE.classify(report, request=lambda url: 404, sleep=lambda _: None)
    assert unverified == []
    assert len(fatal) == 1
    assert fatal[0]["retry_http_status"] == 404


def test_non_503_error_is_fatal():
    report = {"total": 1, "error_map": {"README.md": [
        {"url": "https://example.test/missing", "status": {"code": 404, "text": "404"}}
    ]}, "timeout_map": {}}
    unverified, fatal = MODULE.classify(report, sleep=lambda _: None)
    assert unverified == []
    assert len(fatal) == 1
    assert fatal[0]["http_status"] == 404


def test_timeout_is_unverified_after_bounded_retries():
    report = {"total": 1, "error_map": {}, "timeout_map": {
        "docs/x.md": [{"url": "https://example.test/slow", "status": {"text": "timeout"}}]
    }}
    sleeps = []
    unverified, fatal = MODULE.classify(
        report, request=lambda _: None, sleep=sleeps.append,
        clock=lambda: "2026-12-15T00:00:00Z",
    )
    assert fatal == []
    assert len(unverified) == 1
    assert unverified[0]["initial_reason"] == "NETWORK_TIMEOUT"
    assert [attempt["http_status"] for attempt in unverified[0]["retry_results"]] == [None, None, None]
    assert sleeps == [1, 2, 4]


def test_empty_lychee_report_fails_closed():
    try:
        MODULE.classify({"total": 0, "error_map": {}, "timeout_map": {}})
    except ValueError as exc:
        assert "checked no links" in str(exc)
    else:
        raise AssertionError("empty link report must fail")


def test_transient_502_and_504_are_unverified_not_valid():
    report = {"total": 2, "error_map": {
        "docs/x.md": [
            {"url": "https://example.test/502", "status": {"code": 502, "text": "502"}},
            {"url": "https://example.test/504", "status": {"code": 504, "text": "504"}},
        ]
    }, "timeout_map": {}}
    responses = {
        "https://example.test/502": iter([200]),
        "https://example.test/504": iter([504, None, 504]),
    }
    unverified, fatal = MODULE.classify(
        report, request=lambda url: next(responses[url]), sleep=lambda _: None,
        clock=lambda: "2026-12-15T00:00:00Z",
    )
    assert fatal == []
    assert {item["url"] for item in unverified} == {
        "https://example.test/502", "https://example.test/504"
    }


def test_empty_lychee_report_fails_closed():
    try:
        MODULE.classify({"total": 0, "error_map": {}, "timeout_map": {}})
    except ValueError as exc:
        assert "checked no links" in str(exc)
    else:
        raise AssertionError("empty link report must fail")
