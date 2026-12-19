import io
import json
import asyncio
import importlib.util
from pathlib import Path
from datetime import datetime, timezone

import pytest

from app import ecmwf_open_data as ecmwf


def _value(member, parameter, step, *, distance=4.0):
    return {
        "member_id": str(member), "parameter": parameter,
        "step_start_hours": 0, "step_end_hours": step,
        "step_range": f"0-{step}",
        "valid_at_utc": "2026-12-15T12:00:00+00:00",
        "value": 273.15, "units": "K",
        "grid_latitude": 42.75, "grid_longitude": -0.25,
        "grid_distance_km": distance,
        "spatial_support": "NEAREST_ECMWF_0P25_GRID_NODE_NO_INTERPOLATION",
        "level_type": "surface",
    }


def _bundle():
    cycle = "2026-12-15T00:00:00+00:00"
    runs = []
    for model, family, stream, product_type in (
        ("ifs", "IFS", "oper", "fc"),
        ("aifs-single", "AIFS", "oper", "fc"),
        ("ifs", "IFS", "enfo", "pf"),
    ):
        if stream == "enfo":
            rows = [
                _value(member, parameter, ecmwf.ENSEMBLE_STEP_HOURS)
                for parameter in ecmwf.ENSEMBLE_PARAMETERS
                for member in ecmwf.ENSEMBLE_MEMBERS
            ]
        else:
            rows = [
                _value("control", parameter, step)
                for parameter in ecmwf.DETERMINISTIC_PARAMETERS
                for step in (ecmwf.AIFS_STEPS_HOURS if model == "aifs-single" else ecmwf.DETERMINISTIC_STEPS_HOURS)
            ]
        runs.append({
            "source_id": ecmwf.SOURCE_ID, "model_id": model,
            "model_family": family, "stream": stream, "product_type": product_type,
            "dependence_group": "ECMWF", "transport_mirror": ecmwf.MIRROR_SOURCE, "run_issued_at_utc": cycle,
            "retrieved_at_utc": "2026-12-15T01:00:00+00:00",
            "grid_resolution_degrees": 0.25,
            "source_url": ecmwf.SOURCE_URL, "raw_sha256": "a" * 64,
            "raw_bytes": 100, "license_status": ecmwf.LICENCE_STATUS,
            "attribution": ecmwf.ATTRIBUTION, "values": rows,
        })
    return {
        "status": "AVAILABLE", "persistable": True, "source_id": ecmwf.SOURCE_ID,
        "coordinates": {"latitude": 42.77, "longitude": -0.36}, "transport_mirror": ecmwf.MIRROR_SOURCE,
        "run_issued_at_utc": cycle, "runs": runs,
    }


def test_validate_bundle_accepts_three_complete_same_cycle_products():
    bundle = _bundle()
    assert ecmwf.validate_ecmwf_bundle(bundle)["status"] == "AVAILABLE"


def test_validate_bundle_rejects_non_finite_values():
    bundle = _bundle()
    bundle["runs"][0]["values"][0]["value"] = float("nan")
    with pytest.raises(ValueError, match="non_finite"):
        ecmwf.validate_ecmwf_bundle(bundle)


def test_validate_bundle_rejects_duplicate_values():
    bundle = _bundle()
    bundle["runs"][0]["values"].append(dict(bundle["runs"][0]["values"][0]))
    with pytest.raises(ValueError, match="duplicate_forecast_value"):
        ecmwf.validate_ecmwf_bundle(bundle)


def test_validate_bundle_rejects_nearest_node_outside_support():
    bundle = _bundle()
    bundle["runs"][0]["values"][0]["grid_distance_km"] = 25.1
    with pytest.raises(ValueError, match="outside_spatial_support"):
        ecmwf.validate_ecmwf_bundle(bundle)


def test_validate_bundle_rejects_mixed_transport_mirrors():
    bundle = _bundle()
    bundle["runs"][1]["transport_mirror"] = "aws"
    with pytest.raises(ValueError, match="source_or_dependence_group_invalid"):
        ecmwf.validate_ecmwf_bundle(bundle)


def test_validate_bundle_rejects_mixed_forecast_cycles():
    bundle = _bundle()
    bundle["runs"][1]["run_issued_at_utc"] = "2026-12-15T06:00:00+00:00"
    with pytest.raises(ValueError, match="cycles_mixed"):
        ecmwf.validate_ecmwf_bundle(bundle)



def test_grib_nearest_decodes_ec_codes_five_array_return(tmp_path, monkeypatch):
    import sys

    class FakeEcCodes:
        def __init__(self):
            self.read_count = 0

        def codes_grib_new_from_file(self, stream):
            self.read_count += 1
            return object() if self.read_count == 1 else None

        def codes_get(self, handle, key):
            fields = {
                "shortName": "2t", "units": "K", "endStep": 24,
                "startStep": 0, "stepRange": "0-24", "typeOfLevel": "surface",
            }
            if key not in fields:
                raise KeyError(key)
            return fields[key]

        def codes_grib_find_nearest(self, handle, latitude, longitude, npoints=1):
            return ([42.75], [-0.25], [273.15], [4.0], [123])

        def codes_release(self, handle):
            return None

    fake = FakeEcCodes()
    monkeypatch.setitem(sys.modules, "eccodes", fake)
    path = tmp_path / "one.grib2"
    path.write_bytes(b"fixture")
    rows = ecmwf.decode_grib_nearest(
        path, latitude=42.77, longitude=-0.36,
        run_issued_at=datetime(2026, 12, 15, 0, tzinfo=timezone.utc),
        model_id="ifs", model_family="IFS", stream="oper", product_type="fc",
    )
    assert len(rows) == 1
    assert rows[0]["parameter"] == "2t"
    assert rows[0]["value"] == 273.15
    assert rows[0]["grid_distance_km"] == 4.0
    assert rows[0]["member_id"] == "control"


def test_ecmwf_open_data_licence_and_service_attribution_are_complete():
    assert "CC_BY_4_0_COMMERCIAL_REUSE_WITH_ATTRIBUTION_TERMS_TEXT_EXTRACT_CAPTURED" == ecmwf.LICENCE_STATUS
    assert "This service is based on data and products of the European Centre" in ecmwf.ATTRIBUTION
    assert "https://creativecommons.org/licenses/by/4.0/" in ecmwf.ATTRIBUTION
    assert "ECMWF does not accept any liability whatsoever" in ecmwf.ATTRIBUTION
    assert "Modified by NivoFusion-Pyrenees" in ecmwf.ATTRIBUTION



def test_default_client_uses_bounded_retry_policy_and_public_aws():
    import sys
    import types

    captured = {}

    class FakeClient:
        def __init__(self, **kwargs):
            captured.update(kwargs)

    package = types.ModuleType("ecmwf")
    package.__path__ = []
    module = types.ModuleType("ecmwf.opendata")
    module.Client = FakeClient
    sys.modules["ecmwf"] = package
    sys.modules["ecmwf.opendata"] = module
    try:
        ecmwf._default_client_factory("ifs")
    finally:
        sys.modules.pop("ecmwf.opendata", None)
        sys.modules.pop("ecmwf", None)

    assert captured == {
        "source": "google", "model": "ifs", "resol": "0p25",
        "maximum_retries": 3, "retry_after": (5, 30, 2),
        "use_server_retry_after": True,
    }


def test_naive_cycle_is_explicitly_interpreted_as_utc():
    result = ecmwf._utc_datetime(datetime(2026, 12, 15, 6), "cycle")
    assert result == datetime(2026, 12, 15, 6, tzinfo=timezone.utc)


def test_latest_cycles_select_common_older_cycle_without_mixing():
    cycle = datetime(2026, 12, 15, 0, tzinfo=timezone.utc)

    class Client:
        def __init__(self, model):
            self.model = model

        def latest(self, **request):
            return cycle.replace(hour=6) if self.model == "aifs-single" else cycle

        def retrieve(self, **request):
            with open(request["target"], "wb") as stream:
                stream.write(b"fixture-grib")

    def decoder(path, *, latitude, longitude, run_issued_at, model_id,
                model_family, stream, product_type):
        if stream == "enfo":
            return [
                _value(member, parameter, ecmwf.ENSEMBLE_STEP_HOURS)
                for parameter in ecmwf.ENSEMBLE_PARAMETERS
                for member in ecmwf.ENSEMBLE_MEMBERS
            ]
        return [
            _value("control", parameter, step)
            for parameter in ecmwf.DETERMINISTIC_PARAMETERS
            for step in (ecmwf.AIFS_STEPS_HOURS if model_id == "aifs-single" else ecmwf.DETERMINISTIC_STEPS_HOURS)
        ]

    result = asyncio.run(ecmwf.fetch_ecmwf_open_data(
        42.77, -0.36, client_factory=Client, decoder=decoder,
        now=cycle.replace(hour=7),
    ))
    assert result["status"] == "AVAILABLE"
    assert result["run_issued_at_utc"] == cycle.isoformat()
    assert len(set(run["run_issued_at_utc"] for run in result["runs"])) == 1
    assert "2026-12-15T06:00:00+00:00" in result["latest_cycles_utc"]


def test_same_cycle_fetches_ifs_aifs_and_full_50_member_ensemble():
    cycle = datetime(2026, 12, 15, 0, tzinfo=timezone.utc)
    requests = []

    class Client:
        def __init__(self, model):
            self.model = model

        def latest(self, **request):
            return cycle

        def retrieve(self, **request):
            requests.append({"model": self.model, **request})
            with open(request["target"], "wb") as stream:
                stream.write(b"fixture-grib")

    def decoder(path, *, latitude, longitude, run_issued_at, model_id,
                model_family, stream, product_type):
        if stream == "enfo":
            return [
                _value(member, parameter, ecmwf.ENSEMBLE_STEP_HOURS)
                for parameter in ecmwf.ENSEMBLE_PARAMETERS
                for member in ecmwf.ENSEMBLE_MEMBERS
            ]
        return [
            _value("control", parameter, step)
            for parameter in ecmwf.DETERMINISTIC_PARAMETERS
            for step in (ecmwf.AIFS_STEPS_HOURS if model_id == "aifs-single" else ecmwf.DETERMINISTIC_STEPS_HOURS)
        ]

    result = asyncio.run(ecmwf.fetch_ecmwf_open_data(
        42.77, -0.36, client_factory=Client, decoder=decoder,
        now=cycle.replace(hour=1),
    ))
    assert result["status"] == "AVAILABLE"
    assert len(result["runs"]) == 3
    assert {run["model_id"] for run in result["runs"]} == {"ifs", "aifs-single"}
    ensemble = next(run for run in result["runs"] if run["stream"] == "enfo")
    assert len(ensemble["values"]) == 150
    assert {row["member_id"] for row in ensemble["values"]} == {str(n) for n in range(1, 51)}
    assert len(requests) == 3
    aifs_request = next(item for item in requests if item["model"] == "aifs-single")
    assert aifs_request["step"] == list(ecmwf.AIFS_STEPS_HOURS)
    assert len(aifs_request["step"]) == 60 and aifs_request["step"][-1] == 360
    ensemble_request = next(item for item in requests if item["stream"] == "enfo")
    assert ensemble_request["type"] == "pf"
    assert ensemble_request["number"] == list(range(1, 51))
    assert all(item["date"] == "20261215" and item["time"] == 0 for item in requests)


def test_explicit_transport_mirror_is_used_in_client_and_provenance(monkeypatch):
    cycle = datetime(2026, 12, 15, 0, tzinfo=timezone.utc)
    selected = []

    class Client:
        def __init__(self, model, source):
            self.model = model
            self.source = source

        def latest(self, **request):
            return cycle

        def retrieve(self, **request):
            with open(request["target"], "wb") as stream:
                stream.write(b"fixture-grib")

    def factory(model_id, *, source=None):
        selected.append((model_id, source))
        return Client(model_id, source)

    monkeypatch.setattr(ecmwf, "_default_client_factory", factory)

    def decoder(path, *, latitude, longitude, run_issued_at, model_id,
                model_family, stream, product_type):
        if stream == "enfo":
            return [
                _value(member, parameter, ecmwf.ENSEMBLE_STEP_HOURS)
                for parameter in ecmwf.ENSEMBLE_PARAMETERS
                for member in ecmwf.ENSEMBLE_MEMBERS
            ]
        return [
            _value("control", parameter, step)
            for parameter in ecmwf.DETERMINISTIC_PARAMETERS
            for step in (ecmwf.AIFS_STEPS_HOURS if model_id == "aifs-single" else ecmwf.DETERMINISTIC_STEPS_HOURS)
        ]

    result = asyncio.run(ecmwf.fetch_ecmwf_open_data(
        42.77, -0.36, decoder=decoder, now=cycle.replace(hour=1),
        probe_only=True, transport_mirror="aws",
    ))
    assert result["status"] == "AVAILABLE"
    assert result["transport_mirror"] == "aws"
    assert {run["transport_mirror"] for run in result["runs"]} == {"aws"}
    assert selected and {source for _, source in selected} == {"aws"}


def test_invalid_coordinates_are_rejected_before_provider_access():
    class NeverClient:
        def __init__(self, model):
            raise AssertionError("provider must not be accessed")

    with pytest.raises(ValueError, match="latitude_out_of_range"):
        asyncio.run(ecmwf.fetch_ecmwf_open_data(91, -0.36, client_factory=NeverClient))


def test_lychee_connection_reset_is_unverified_not_a_broken_link():
    root = Path(__file__).resolve().parents[2]
    spec = importlib.util.spec_from_file_location(
        "classify_lychee_report", root / "scripts" / "classify_lychee_report.py"
    )
    classifier = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(classifier)
    report = {
        "total": 1,
        "error_map": {
            "docs/source.md": [{
                "url": "https://example.invalid/data",
                "status": {
                    "text": "Network error: Connection reset by peer (os error 104)",
                    "details": "Connection reset by peer",
                },
                "span": {"line": 10, "column": 4},
            }]
        },
        "timeout_map": {},
    }
    unverified, fatal = classifier.classify(
        report, request=lambda _url: None, sleep=lambda _seconds: None,
        clock=lambda: "2026-12-15T00:00:00+00:00",
    )
    assert fatal == []
    assert len(unverified) == 1
    assert unverified[0]["initial_reason"] == "NETWORK_ERROR"
    assert unverified[0]["initial_http_status"] is None
    assert len(unverified[0]["retry_results"]) == 3


def test_lychee_confirmed_http_404_remains_fatal():
    root = Path(__file__).resolve().parents[2]
    spec = importlib.util.spec_from_file_location(
        "classify_lychee_report", root / "scripts" / "classify_lychee_report.py"
    )
    classifier = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(classifier)
    report = {
        "total": 1,
        "error_map": {
            "docs/source.md": [{
                "url": "https://example.invalid/missing",
                "status": {"text": "404 Not Found", "code": 404},
            }]
        },
        "timeout_map": {},
    }
    unverified, fatal = classifier.classify(
        report, request=lambda _url: 404, sleep=lambda _seconds: None,
        clock=lambda: "2026-12-15T00:00:00+00:00",
    )
    assert unverified == []
    assert len(fatal) == 1
    assert fatal[0]["http_status"] == 404


def test_retrieve_product_archives_raw_grib_with_matching_size_and_sha(tmp_path):
    import hashlib
    import json

    cycle = datetime(2026, 12, 15, 6, tzinfo=timezone.utc)
    payload = b"actual-grib-payload-for-archive-integrity"

    class Client:
        def retrieve(self, **request):
            Path(request["target"]).write_bytes(payload)

    def decoder(path, **kwargs):
        assert Path(path).read_bytes() == payload
        return [_value("control", "2t", 24)]

    model = {
        "model_id": "ifs", "model_family": "IFS",
        "stream": "oper", "product_type": "fc",
    }
    run = ecmwf._retrieve_product(
        Client(), request={"param": "2t"}, model=model, cycle=cycle,
        latitude=42.77, longitude=-0.36, decoder=decoder,
        raw_archive_dir=tmp_path / "raw",
    )
    archived_files = list((tmp_path / "raw").glob("ifs-oper-fc-google-2026121506-*.grib2"))
    assert len(archived_files) == 1
    archived = archived_files[0]
    assert archived.is_file()
    assert archived.read_bytes() == payload
    assert run["raw_archive_file"] == archived.name
    assert run["raw_bytes"] == len(payload)
    expected_sha = hashlib.sha256(payload).hexdigest()
    assert run["raw_sha256"] == expected_sha
    manifest_path = archived.with_suffix(archived.suffix + ".json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["file"] == archived.name
    assert manifest["bytes"] == len(payload)
    assert manifest["sha256"] == expected_sha

def test_cycle_lag_hours_selects_older_exact_common_cycle():
    newest = datetime(2026, 12, 15, 0, tzinfo=timezone.utc)

    class Client:
        def __init__(self, model):
            self.model = model

        def latest(self, **request):
            return newest.replace(hour=6) if self.model == "aifs-single" else newest

        def retrieve(self, **request):
            with open(request["target"], "wb") as stream:
                stream.write(b"fixture-grib")

    def decoder(path, *, latitude, longitude, run_issued_at, model_id,
                model_family, stream, product_type):
        if stream == "enfo":
            return [
                _value(member, parameter, ecmwf.ENSEMBLE_STEP_HOURS)
                for parameter in ecmwf.ENSEMBLE_PARAMETERS
                for member in ecmwf.ENSEMBLE_MEMBERS
            ]
        return [
            _value("control", parameter, step)
            for parameter in ecmwf.DETERMINISTIC_PARAMETERS
            for step in (ecmwf.AIFS_STEPS_HOURS if model_id == "aifs-single" else ecmwf.DETERMINISTIC_STEPS_HOURS)
        ]

    result = asyncio.run(ecmwf.fetch_ecmwf_open_data(
        42.77, -0.36, client_factory=Client, decoder=decoder,
        now=newest.replace(hour=1), cycle_lag_hours=6, probe_only=True,
    ))
    expected = datetime(2026, 12, 14, 18, tzinfo=timezone.utc)
    assert result["status"] == "AVAILABLE"
    assert result["persistable"] is False
    assert result["probe_only"] is True
    assert result["run_issued_at_utc"] == expected.isoformat()
    assert result["cycle_lag_hours"] == 6
    assert result["cycle_selection_method"] == "OLDER_COMMON_CYCLE_PROBE"
    assert all(run["run_issued_at_utc"] == expected.isoformat() for run in result["runs"])


def test_older_ecmwf_cycle_requires_explicit_probe_only_mode():
    with pytest.raises(ValueError, match="requires_probe_only"):
        asyncio.run(ecmwf.fetch_ecmwf_open_data(
            42.77, -0.36, cycle_lag_hours=6, probe_only=False,
        ))


def test_invalid_ecmwf_cycle_lag_is_rejected_before_provider_access():
    class NeverClient:
        def __init__(self, model):
            raise AssertionError("provider_must_not_be_called_for_invalid_cycle_lag")

    for lag in (-6, 3, True, ecmwf.MAX_RUN_AGE_HOURS + 6):
        with pytest.raises(ValueError, match="cycle_lag_hours"):
            asyncio.run(ecmwf.fetch_ecmwf_open_data(
                42.77, -0.36, client_factory=NeverClient, cycle_lag_hours=lag,
            ))


def test_s3_archive_upload_and_readback_verifies_bytes_and_manifest(monkeypatch, tmp_path):
    class FakeS3:
        def __init__(self):
            self.objects = {}
            self.metadata = {}

        def head_object(self, Bucket, Key):
            if Key not in self.objects:
                error = RuntimeError("missing_object")
                error.response = {"Error": {"Code": "404"}}
                raise error
            return {"ContentLength": len(self.objects[Key]), "Metadata": self.metadata[Key]}

        def upload_file(self, filename, bucket, key, ExtraArgs):
            self.objects[key] = Path(filename).read_bytes()
            self.metadata[key] = ExtraArgs["Metadata"]

        def put_object(self, Bucket, Key, Body, ContentType, Metadata):
            self.objects[Key] = Body if isinstance(Body, bytes) else Body.read()
            self.metadata[Key] = Metadata

        def get_object(self, Bucket, Key):
            return {"Body": io.BytesIO(self.objects[Key])}

    client = FakeS3()
    monkeypatch.setattr(ecmwf, "_s3_client", lambda config: client)
    config = {"bucket": "nieve-test"}
    raw = tmp_path / "source.grib2"
    payload = b"immutable-grib-fixture"
    raw.write_bytes(payload)
    digest = __import__("hashlib").sha256(payload).hexdigest()
    model = {"model_id": "ifs", "stream": "oper", "product_type": "fc"}
    cycle = datetime(2026, 12, 15, 0, tzinfo=timezone.utc)
    key, manifest_key = ecmwf._s3_archive_keys(model, cycle, digest, "aws")
    manifest = {
        "source_id": ecmwf.SOURCE_ID, "model_id": "ifs",
        "model_family": "IFS", "stream": "oper", "product_type": "fc",
        "run_issued_at_utc": cycle.isoformat(), "retrieved_at_utc": cycle.isoformat(),
        "source_url": ecmwf.SOURCE_URL, "transport_mirror": "aws",
        "file": key, "manifest_file": manifest_key,
        "bytes": len(payload), "sha256": digest,
        "grid_resolution_degrees": 0.25, "license_status": ecmwf.LICENCE_STATUS,
        "attribution": ecmwf.ATTRIBUTION,
    }
    ecmwf._upload_s3_archive(
        raw, config=config, key=key, manifest_key=manifest_key,
        manifest=manifest, digest=digest, size=len(payload),
    )
    bundle = {"runs": [{
        "raw_archive_file": key, "raw_bytes": len(payload), "raw_sha256": digest,
        "transport_mirror": "aws",
    }]}
    ecmwf.verify_s3_archive_bundle(bundle, config)
    original_manifest = json.loads(client.objects[manifest_key])
    retry_manifest = dict(manifest, retrieved_at_utc="2026-12-15T02:00:00+00:00")
    ecmwf._upload_s3_archive(
        raw, config=config, key=key, manifest_key=manifest_key,
        manifest=retry_manifest, digest=digest, size=len(payload),
    )
    assert client.objects[key] == payload
    assert json.loads(client.objects[manifest_key]) == original_manifest


def test_s3_archive_readback_rejects_manifest_digest_mismatch(monkeypatch):
    class FakeS3:
        def head_object(self, Bucket, Key):
            return {"ContentLength": 10, "Metadata": {"sha256": "a" * 64}}

        def get_object(self, Bucket, Key):
            manifest = {
                "file": "ecmwf/2026/12/15/ifs-oper-fc-aws-2026121500-aaaaaaaaaaaa.grib2",
                "bytes": 10, "sha256": "b" * 64, "transport_mirror": "aws",
            }
            return {"Body": io.BytesIO(json.dumps(manifest).encode())}

    monkeypatch.setattr(ecmwf, "_s3_client", lambda config: FakeS3())
    key = "ecmwf/2026/12/15/ifs-oper-fc-aws-2026121500-aaaaaaaaaaaa.grib2"
    bundle = {"runs": [{
        "raw_archive_file": key, "raw_bytes": 10, "raw_sha256": "a" * 64,
        "transport_mirror": "aws",
    }]}
    with pytest.raises(RuntimeError, match="integrity_verification_failed"):
        ecmwf.verify_s3_archive_bundle(bundle, {"bucket": "nieve-test"})


def test_standalone_aifs_fetch_requests_exact_60_six_hour_steps():
    cycle = datetime(2026, 12, 19, 0, tzinfo=timezone.utc)
    requests = []
    units = {"2t":"K","tp":"m","sf":"m","ssrd":"J m**-2","10u":"m s**-1","10v":"m s**-1"}

    class Client:
        def latest(self, **request):
            return cycle
        def retrieve(self, **request):
            requests.append(request)
            Path(request["target"]).write_bytes(b"aifs-only-fixture")

    def decoder(path, *, latitude, longitude, run_issued_at, model_id,
                model_family, stream, product_type):
        rows = []
        for parameter, unit in units.items():
            for lead in ecmwf.AIFS_STEPS_HOURS:
                row = _value("control", parameter, lead)
                row["units"] = unit
                row["step_start_hours"] = lead - 6
                row["valid_at_utc"] = (run_issued_at + __import__("datetime").timedelta(hours=lead)).isoformat()
                rows.append(row)
        return rows

    result = asyncio.run(ecmwf.fetch_aifs_single(
        42.7625, -0.3927778, client_factory=lambda model: Client(),
        decoder=decoder, now=cycle.replace(hour=1),
    ))
    assert result["status"] == "AVAILABLE"
    assert result["run"]["model_id"] == "aifs-single"
    assert len(result["run"]["values"]) == 360
    assert len(requests) == 1
    assert requests[0]["step"] == list(ecmwf.AIFS_STEPS_HOURS)
    assert requests[0]["step"][-1] == 360
