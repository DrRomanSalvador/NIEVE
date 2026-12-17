import csv
from datetime import datetime, timezone
from scripts.independent_backtest.opening_labels import LabelError, load_labels, pair_features, parse_utc

H="a"*64
def lab(**kw):
 d={"resort":"formigal","piste_id":"for-001","piste_name_source":"Pista Uno","state_source":"PA",
 "valid_time_utc":"2026-12-01T12:00:00Z","source_url":"https://example.org/report.pdf",
 "source_sha256":H,"source_page":"1","review_status":"VERIFIED"}; d.update(kw); return d
def feat(**kw):
 d={"resort":"formigal","piste_id":"for-001","init_time_utc":"2026-12-01T06:00:00Z",
 "valid_time_utc":"2026-12-01T12:00:00Z","lead_hours":6,"archived_at_utc":"2026-12-01T06:05:00Z",
 "feature_available_at_utc":"2026-12-01T05:55:00Z","feature_manifest_sha256":H,
 "model_id":"ECMWF","features":{"snow_depth_cm":45}}; d.update(kw); return d
def normalized():
 return {"resort":"formigal","piste_id":"for-001","valid_time":datetime(2026,12,1,12,tzinfo=timezone.utc),
 "state":"PARTIALLY_OPEN","state_raw":"PA","source_url":"https://example.org/report.pdf",
 "source_sha256":H,"source_page":"1"}
def test_preserves_partial_state():
 pairs,rej=pair_features([normalized()],[feat()])
 assert len(pairs)==1 and pairs[0]["target_state"]=="PARTIALLY_OPEN" and pairs[0]["target_state_raw"]=="PA" and not rej
def test_rejects_late_archive_and_feature():
 pairs,rej=pair_features([normalized()],[feat(archived_at_utc="2026-12-01T07:00:00Z")])
 assert not pairs and rej[0]["code"]=="FORECAST_ARCHIVED_AFTER_INIT"
 pairs,rej=pair_features([normalized()],[feat(feature_available_at_utc="2026-12-01T07:00:00Z")])
 assert not pairs and rej[0]["code"]=="FEATURE_AVAILABLE_AFTER_INIT"
def test_rejects_init_after_valid():
 pairs,rej=pair_features([normalized()],[feat(init_time_utc="2026-12-01T12:00:00Z")])
 assert not pairs and rej[0]["code"]=="FORECAST_INIT_NOT_BEFORE_VALID"
def test_duplicate_labels_and_features_are_ambiguous():
 pairs,rej=pair_features([normalized(),normalized()],[feat()])
 assert not pairs and any(x["code"]=="AMBIGUOUS_LABEL_DUPLICATES" for x in rej)
 pairs,rej=pair_features([normalized()],[feat(),feat()])
 assert not pairs and any(x["code"]=="AMBIGUOUS_FEATURE_DUPLICATES" for x in rej)
def test_unverified_label_rejected(tmp_path):
 p=tmp_path/"labels.csv"; row=lab(review_status="UNVERIFIED")
 with p.open("w",newline="",encoding="utf-8") as f:
  w=csv.DictWriter(f,fieldnames=row.keys()); w.writeheader(); w.writerow(row)
 labels,rej=load_labels(p); assert not labels and rej[0]["code"]=="LABEL_NOT_VERIFIED"
def test_naive_time_rejected():
 try: parse_utc("2026-12-01T12:00:00")
 except LabelError as e: assert str(e)=="TIMEZONE_MISSING"
 else: raise AssertionError("naive time accepted")
