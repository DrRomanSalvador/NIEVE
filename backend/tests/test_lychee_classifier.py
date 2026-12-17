from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[2] / "scripts" / "classify_lychee_report.py"
SPEC = spec_from_file_location("classify_lychee_report", MODULE_PATH)
MODULE = module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


def test_transient_503_and_timeout_are_unverified_not_broken():
    report = {
        "total": 2,
        "error_map": {"docs/a.md": [{"url": "https://example.test/a", "status": {"code": 503, "text": "503"}}]},
        "timeout_map": {"docs/b.md": [{"url": "https://example.test/b"}]},
    }
    responses = {
        "https://example.test/a": iter([503, 503, 200]),
        "https://example.test/b": iter([None, 504, None]),
    }

    def request(url):
        return next(responses[url])

    unverified, fatal = MODULE.classify(
        report, request=request, sleep=lambda _: None, clock=lambda: "2026-12-15T00:00:00Z"
    )
    assert not fatal
    assert {item["url"] for item in unverified} == {"https://example.test/a", "https://example.test/b"}
    assert all(item["classification"] == "AUSENTE / NO VERIFICADO" for item in unverified)


def test_permanent_404_still_fails_after_transient_retry():
    report = {
        "total": 1,
        "error_map": {"docs/a.md": [{"url": "https://example.test/missing", "status": {"code": 503, "text": "503"}}]},
        "timeout_map": {},
    }
    unverified, fatal = MODULE.classify(
        report, request=lambda _: 404, sleep=lambda _: None, clock=lambda: "2026-12-15T00:00:00Z"
    )
    assert not unverified
    assert fatal[0]["retry_http_status"] == 404


def test_non_http_lychee_errors_remain_fatal():
    report = {
        "total": 1,
        "error_map": {"docs/a.md": [{"url": "file:///missing.md", "status": {"code": 404, "text": "Not Found"}}]},
        "timeout_map": {},
    }
    unverified, fatal = MODULE.classify(report, request=lambda _: 200, sleep=lambda _: None)
    assert not unverified
    assert fatal[0]["http_status"] == 404



def test_connection_reset_with_lychee_status_zero_is_unverified_not_broken():
    report = {
        "total": 1,
        "error_map": {
            "README.md": [{
                "url": "https://icearagon.aragon.es/portal/descargas.jsp",
                "status": {"code": 0, "text": "Network error: Connection reset by peer (os error 104)"},
                "span": {"line": 113, "column": 45},
            }]
        },
        "timeout_map": {},
    }
    unverified, fatal = MODULE.classify(
        report,
        request=lambda _url: 200,
        sleep=lambda _seconds: None,
        clock=lambda: "2026-12-15T00:00:00+00:00",
    )
    assert fatal == []
    assert len(unverified) == 1
    assert unverified[0]["classification"] == "AUSENTE / NO VERIFICADO"
    assert unverified[0]["initial_reason"] == "NETWORK_ERROR"
    assert unverified[0]["retry_results"][-1]["http_status"] == 200
