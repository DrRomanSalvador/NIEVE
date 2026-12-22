from app import realtime_situation


def test_stale_source_is_not_collapsed_into_down_or_live(monkeypatch):
    monkeypatch.setenv("INGESTION_SCHEDULER_ENABLED", "true")
    monkeypatch.setattr(
        realtime_situation.continuous_store,
        "snapshot",
        lambda: {"aemet_mountain_bulletin": {"status": "STALE", "fetched_at": "2026-12-20T09:00:00+00:00", "has_payload": True}},
    )

    result = realtime_situation.build_realtime_situation()

    assert result["sources"]["aemet_mountain_bulletin"]["class"] == "STALE"
    assert result["counts"]["stale"] == 1
    assert result["counts"]["down"] == 0
    assert result["overall"] == "PARTIAL"
