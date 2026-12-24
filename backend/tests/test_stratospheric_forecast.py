import asyncio
from datetime import datetime, timedelta, timezone
import math
import pytest

from app import stratospheric_forecast as sf


def _global_row(value_fn, n=1440):
    lats = [60.0] * n
    lons = [i * 360.0 / n for i in range(n)]
    values = [value_fn(lon) for lon in lons]
    return lats, lons, values


def test_zonal_mean_and_wave_numbers_use_full_global_latitude_circle():
    lats, lons, vals = _global_row(
        lambda lon: 12.0 + 4.0 * math.cos(math.radians(lon))
        + 2.0 * math.cos(math.radians(2 * lon))
    )
    result = sf.zonal_row_diagnostics(lats, lons, vals)
    assert result["zonal_mean"] == pytest.approx(12.0, abs=1e-8)
    assert result["wave1_amplitude"] == pytest.approx(4.0, abs=1e-8)
    assert result["wave2_amplitude"] == pytest.approx(2.0, abs=1e-8)
    assert result["n_grid_points"] == 1440
    assert result["longitude_coverage_deg"] > 359.0


def test_zonal_mean_rejects_partial_or_duplicate_longitude_coverage():
    lats, lons, vals = _global_row(lambda _: 10.0)
    with pytest.raises(ValueError, match="global_zonal_coverage"):
        sf.zonal_row_diagnostics(lats[:100], lons[:100], vals[:100])
    with pytest.raises(ValueError, match="duplicate_longitude"):
        sf.zonal_row_diagnostics(lats, [0.0] * len(lons), vals)


def test_zonal_mean_rejects_wrong_latitude():
    with pytest.raises(ValueError, match="target_latitude"):
        sf.zonal_row_diagnostics([55.0] * 1440, [i*0.25 for i in range(1440)],
                                 [1.0] * 1440)


def test_wind_reversal_is_labelled_as_forecast_signal_only():
    assert sf.classify_wind_reversal(-1.2) == "FORECAST_EASTERLY_WIND_REVERSAL_SIGNAL"
    assert sf.classify_wind_reversal(8.0) == "FORECAST_WESTERLY_WIND"


def test_bundle_requires_all_leads_and_global_support():
    values = []
    for step in sf.STEPS_HOURS:
        for param in ("u", "t", "z", "z_wave2"):
            units = {"u": "m s**-1", "t": "K", "z": "m", "z_wave2": "m"}[param]
            diagnostic = {
                "u": "ZONAL_MEAN_U_WIND_60N_10HPA",
                "t": "ZONAL_MEAN_TEMPERATURE_60N_10HPA",
                "z": "WAVE1_GEOPOTENTIAL_HEIGHT_AMPLITUDE_60N_10HPA",
                "z_wave2": "WAVE2_GEOPOTENTIAL_HEIGHT_AMPLITUDE_60N_10HPA",
            }[param]
            values.append({
                "lead_hours": step, "parameter": param, "latitude_deg": 60.0,
                "n_grid_points": 1440, "longitude_coverage_deg": 359.75,
                "value": 2.0, "units": units, "diagnostic": diagnostic,
                "valid_at_utc": (datetime.fromisoformat("2026-12-24T12:00:00+00:00")
                                 + timedelta(hours=step)).isoformat(),
            })
    bundle = {
        "status":"AVAILABLE","persistable":True,"source_id":sf.SOURCE_ID,
        "model_id":"gfs","stream":"pgrb2_0p25","product_type":"forecast",
        "run_issued_at_utc":"2026-12-24T12:00:00+00:00",
        "retrieved_at_utc":"2026-12-24T20:00:00+00:00","raw_sha256":"a"*64,"raw_bytes":123,
        "source_url":sf.SOURCE_URL,"transport_mirror":"nomads",
        "license_status":sf.LICENSE_STATUS,"attribution":sf.ATTRIBUTION,
        "spatial_support":"GLOBAL_ZONAL_CIRCLE_60N_10HPA","level_hpa":10,
        "values":values,
    }
    assert sf.validate_bundle(bundle) is bundle
    bundle["values"].pop()
    with pytest.raises(ValueError, match="fields_incomplete"):
        sf.validate_bundle(bundle)


def test_gfs_cycle_selection_uses_latest_cycle_with_publication_lag():
    now = datetime(2026, 12, 24, 21, 0, tzinfo=timezone.utc)
    candidates = sf._gfs_cycle_candidates(now)
    assert candidates[0] == datetime(2026, 12, 24, 12, tzinfo=timezone.utc)
    assert all(candidates[i] > candidates[i + 1] for i in range(len(candidates) - 1))


def test_noaa_gfs_fetch_downloads_10mb_global_fields_and_validates_bundle():
    class Response:
        content = b"GRIB" + (b"x" * 256)
        def raise_for_status(self):
            return None

    class FakeClient:
        def __init__(self):
            self.calls = []
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            return None
        async def get(self, url, params):
            self.calls.append((url, dict(params)))
            return Response()

    fake = FakeClient()
    def factory(**kwargs):
        assert kwargs["follow_redirects"] is True
        return fake

    def fake_decoder(path, *, run_issued_at):
        step = int(path.stem.rsplit("f", 1)[1])
        valid_at = (run_issued_at + timedelta(hours=step)).isoformat()
        fields = []
        for parameter, units, value, diagnostic in (
            ("u", "m s**-1", 8.0, "ZONAL_MEAN_U_WIND_60N_10HPA"),
            ("t", "K", 220.0, "ZONAL_MEAN_TEMPERATURE_60N_10HPA"),
            ("z", "m", 100.0, "WAVE1_GEOPOTENTIAL_HEIGHT_AMPLITUDE_60N_10HPA"),
            ("z_wave2", "m", 50.0, "WAVE2_GEOPOTENTIAL_HEIGHT_AMPLITUDE_60N_10HPA"),
        ):
            fields.append({
                "parameter": parameter, "lead_hours": step, "valid_at_utc": valid_at,
                "value": value, "units": units, "diagnostic": diagnostic,
                "latitude_deg": 60.0, "n_grid_points": 1440,
                "longitude_coverage_deg": 359.75,
            })
        return fields

    bundle = asyncio.run(sf.fetch_stratospheric_forecast(
        decoder=fake_decoder,
        now=datetime(2026, 12, 24, 21, 0, tzinfo=timezone.utc),
        client_factory=factory,
        request_pause_seconds=0,
    ))
    assert bundle["status"] == "AVAILABLE"
    assert bundle["model_id"] == "gfs"
    assert bundle["run_issued_at_utc"] == "2026-12-24T12:00:00+00:00"
    assert len(bundle["values"]) == len(sf.STEPS_HOURS) * 4
    assert len(fake.calls) == len(sf.STEPS_HOURS)
    first_url, first_params = fake.calls[0]
    assert "filter_gfs_0p25b.pl" in first_url
    assert first_params["file"] == "gfs.t12z.pgrb2b.0p25.f024"
    assert first_params["lev_10_mb"] == "on"
    assert first_params["subregion"] == ""
    assert first_params["var_UGRD"] == "on"
    assert first_params["var_TMP"] == "on"
    assert first_params["var_HGT"] == "on"


def test_noaa_gfs_filter_error_preserves_html_response_preview():
    class Response:
        status_code = 200
        content = b"<html><body>File not found for requested cycle</body></html>"
        headers = {"content-type": "text/html"}
        def raise_for_status(self):
            return None

    class FakeClient:
        async def get(self, url, params):
            return Response()

    with pytest.raises(ValueError, match="http_status=200"):
        asyncio.run(sf._download_gfs_step(
            FakeClient(), datetime(2026, 12, 24, 12, tzinfo=timezone.utc), 24
        ))


def test_nomads_filter_requests_respect_ten_second_server_pacing():
    import inspect
    assert inspect.signature(sf.fetch_stratospheric_forecast).parameters[
        "request_pause_seconds"
    ].default == 10.0


def test_nomads_cycle_fallback_and_forecast_steps_are_all_paced(monkeypatch):
    sleep_calls = []
    downloads = []

    async def fake_sleep(seconds):
        sleep_calls.append(seconds)

    async def fake_download(client, cycle, step):
        downloads.append((cycle, step))
        if len(downloads) == 1:
            raise ValueError("first_cycle_not_published")
        return b"GRIB" + b"x" * 200

    def fake_decoder(path, *, run_issued_at):
        step = int(path.stem.rsplit("f", 1)[1])
        valid_at = (run_issued_at + timedelta(hours=step)).isoformat()
        fields = []
        for parameter, units, diagnostic in (
            ("u", "m s**-1", "ZONAL_MEAN_U_WIND_60N_10HPA"),
            ("t", "K", "ZONAL_MEAN_TEMPERATURE_60N_10HPA"),
            ("z", "m", "WAVE1_GEOPOTENTIAL_HEIGHT_AMPLITUDE_60N_10HPA"),
            ("z_wave2", "m", "WAVE2_GEOPOTENTIAL_HEIGHT_AMPLITUDE_60N_10HPA"),
        ):
            fields.append({
                "parameter": parameter, "lead_hours": step, "valid_at_utc": valid_at,
                "value": 1.0, "units": units, "diagnostic": diagnostic,
                "latitude_deg": 60.0, "n_grid_points": 1440,
                "longitude_coverage_deg": 359.75,
            })
        return fields

    class FakeClient:
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            return None

    monkeypatch.setattr(sf.asyncio, "sleep", fake_sleep)
    monkeypatch.setattr(sf, "_download_gfs_step", fake_download)

    bundle = asyncio.run(sf.fetch_stratospheric_forecast(
        decoder=fake_decoder,
        now=datetime(2026, 12, 24, 22, 0, tzinfo=timezone.utc),
        client_factory=lambda **kwargs: FakeClient(),
        request_pause_seconds=10.0,
    ))

    assert bundle["status"] == "AVAILABLE"
    assert len(downloads) == 1 + len(sf.STEPS_HOURS)
    assert len(sleep_calls) == len(sf.STEPS_HOURS)
    assert all(value == 10.0 for value in sleep_calls)



def test_noaa_gfs_filter_empty_http_200_reports_bytes_headers_and_url():
    class Response:
        status_code = 200
        content = b""
        headers = {
            "content-type": "application/octet-stream",
            "content-length": "0",
            "date": "Thu, 24 Dec 2026 22:15:53 GMT",
        }
        url = "https://nomads.ncep.noaa.gov/cgi-bin/filter_gfs_0p25b.pl?test=1"

        def raise_for_status(self):
            return None

    class FakeClient:
        async def get(self, url, params):
            return Response()

    with pytest.raises(ValueError) as error:
        asyncio.run(sf._download_gfs_step(
            FakeClient(), datetime(2026, 12, 24, 12, tzinfo=timezone.utc), 24
        ))

    message = str(error.value)
    assert "http_status=200" in message
    assert "bytes=0" in message
    assert "content_length=0" in message
    assert "content_type=application/octet-stream" in message
    assert "server_date=Thu, 24 Dec 2026 22:15:53 GMT" in message
    assert "filter_gfs_0p25b.pl" in message



def test_parse_gfs_idx_selects_only_global_10hpa_fields():
    index_text = (
        "1:0:d=2026122412:UGRD:10 mb:anl:\n"
        "2:100:d=2026122412:TMP:10 mb:anl:\n"
        "3:300:d=2026122412:HGT:10 mb:anl:\n"
        "4:600:d=2026122412:TMP:7 mb:anl:\n"
    )
    assert sf.parse_gfs_idx_10hpa(index_text, object_size=1000) == {
        "UGRD": (0, 99),
        "TMP": (100, 299),
        "HGT": (300, 599),
    }


def test_parse_gfs_idx_rejects_missing_10hpa_field():
    index_text = (
        "1:0:d=2026122412:UGRD:10 mb:anl:\n"
        "2:100:d=2026122412:TMP:10 mb:anl:\n"
        "3:300:d=2026122412:HGT:7 mb:anl:\n"
    )
    with pytest.raises(ValueError, match="missing_10hpa_fields:HGT"):
        sf.parse_gfs_idx_10hpa(index_text, object_size=1000)


def test_noaa_public_s3_download_uses_verified_byte_ranges():
    index_text = (
        "1:0:d=2026122412:UGRD:10 mb:anl:\n"
        "2:100:d=2026122412:TMP:10 mb:anl:\n"
        "3:300:d=2026122412:HGT:10 mb:anl:\n"
        "4:600:d=2026122412:TMP:7 mb:anl:\n"
    )

    class Response:
        def __init__(self, content=b"", status_code=200, headers=None, url=""):
            self.content = content
            self.status_code = status_code
            self.headers = headers or {}
            self.url = url

        def raise_for_status(self):
            if self.status_code >= 400:
                raise RuntimeError(f"http_{self.status_code}")

    class FakeClient:
        def __init__(self):
            self.ranges = []

        async def get(self, url, headers=None):
            if url.endswith(".idx"):
                return Response(index_text.encode(), url=url)
            value = headers["Range"]
            start, end = [int(x) for x in value.replace("bytes=", "").split("-")]
            self.ranges.append((start, end))
            payload = b"GRIB" + b"x" * (end - start - 3)
            return Response(
                payload, status_code=206,
                headers={"content-range": f"bytes {start}-{end}/1000"}, url=url,
            )

        async def head(self, url):
            return Response(headers={"content-length": "1000"}, url=url)

    client = FakeClient()
    payload = asyncio.run(sf._download_gfs_step_from_s3(
        client, datetime(2026, 12, 24, 12, tzinfo=timezone.utc), 24
    ))
    assert payload.startswith(b"GRIB")
    assert len(payload) == 600
    assert client.ranges == [(0, 99), (100, 299), (300, 599)]


def test_stratospheric_fetch_falls_back_to_noaa_public_s3_after_nomads_failure(monkeypatch):
    monkeypatch.setattr(sf, "STEPS_HOURS", (24,))

    async def nomads_unavailable(client, cycle, step):
        raise ValueError("nomads_empty_response")

    async def s3_available(client, cycle, step):
        return b"GRIB" + b"x" * 100

    monkeypatch.setattr(sf, "_download_gfs_step", nomads_unavailable)
    monkeypatch.setattr(sf, "_download_gfs_step_from_s3", s3_available)

    def fake_decoder(path, *, run_issued_at):
        valid_at = (run_issued_at + timedelta(hours=24)).isoformat()
        return [
            {"parameter": "u", "lead_hours": 24, "valid_at_utc": valid_at,
             "value": 10.0, "units": "m s**-1", "diagnostic": "ZONAL_MEAN_U_WIND_60N_10HPA",
             "latitude_deg": 60.0, "n_grid_points": 1440, "longitude_coverage_deg": 359.75},
            {"parameter": "t", "lead_hours": 24, "valid_at_utc": valid_at,
             "value": 220.0, "units": "K", "diagnostic": "ZONAL_MEAN_TEMPERATURE_60N_10HPA",
             "latitude_deg": 60.0, "n_grid_points": 1440, "longitude_coverage_deg": 359.75},
            {"parameter": "z", "lead_hours": 24, "valid_at_utc": valid_at,
             "value": 100.0, "units": "m", "diagnostic": "WAVE1_GEOPOTENTIAL_HEIGHT_AMPLITUDE_60N_10HPA",
             "latitude_deg": 60.0, "n_grid_points": 1440, "longitude_coverage_deg": 359.75},
            {"parameter": "z_wave2", "lead_hours": 24, "valid_at_utc": valid_at,
             "value": 50.0, "units": "m", "diagnostic": "WAVE2_GEOPOTENTIAL_HEIGHT_AMPLITUDE_60N_10HPA",
             "latitude_deg": 60.0, "n_grid_points": 1440, "longitude_coverage_deg": 359.75},
        ]

    class FakeClient:
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            return None

    bundle = asyncio.run(sf.fetch_stratospheric_forecast(
        decoder=fake_decoder,
        now=datetime(2026, 12, 24, 22, 0, tzinfo=timezone.utc),
        client_factory=lambda **kwargs: FakeClient(),
        request_pause_seconds=0,
    ))
    assert bundle["status"] == "AVAILABLE"
    assert bundle["transport_mirror"] == "aws_s3"
    assert bundle["source_url"].startswith(sf.AWS_S3_BASE_URL + "/gfs.20261224/18/atmos/")
