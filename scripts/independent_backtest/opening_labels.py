"""Leakage-safe pairing of archived piste forecasts with operator-reported states."""
from __future__ import annotations
import csv, hashlib, json
from datetime import datetime, timedelta, timezone
from pathlib import Path

STATES = {"A": "OPEN", "C": "CLOSED", "PA": "PARTIALLY_OPEN", "EP": "IN_PROGRESS"}
REQUIRED = {"resort","piste_id","piste_name_source","state_source","valid_time_utc",
            "source_url","source_sha256","source_page","review_status"}

class LabelError(ValueError):
    pass

def parse_utc(value):
    if not isinstance(value, str) or not value.strip():
        raise LabelError("TIME_MISSING")
    try:
        dt = datetime.fromisoformat(value.strip().replace("Z","+00:00"))
    except ValueError as exc:
        raise LabelError("TIME_INVALID") from exc
    if dt.tzinfo is None:
        raise LabelError("TIMEZONE_MISSING")
    return dt.astimezone(timezone.utc)

def load_labels(path):
    labels, rejected = [], []
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        missing = REQUIRED - set(reader.fieldnames or [])
        if missing:
            raise LabelError("LABEL_COLUMNS_MISSING:" + ",".join(sorted(missing)))
        for n, row in enumerate(reader, 2):
            try:
                if row["review_status"].strip().upper() != "VERIFIED":
                    raise LabelError("LABEL_NOT_VERIFIED")
                raw = row["state_source"].strip().upper()
                if raw not in STATES:
                    raise LabelError("STATE_UNKNOWN:" + raw)
                digest = row["source_sha256"].strip().lower()
                if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
                    raise LabelError("SOURCE_SHA256_INVALID")
                if not row["source_url"].startswith("https://"):
                    raise LabelError("SOURCE_URL_INVALID")
                if not row["piste_id"].strip() or not row["resort"].strip():
                    raise LabelError("PISTE_ID_OR_RESORT_MISSING")
                labels.append({"resort":row["resort"].strip().lower(),"piste_id":row["piste_id"].strip(),
                    "piste_name_source":row["piste_name_source"].strip(),"state_raw":raw,"state":STATES[raw],
                    "valid_time":parse_utc(row["valid_time_utc"]),"source_url":row["source_url"].strip(),
                    "source_sha256":digest,"source_page":row["source_page"].strip(),"line":n})
            except (LabelError, KeyError) as exc:
                rejected.append({"line":n,"code":str(exc)})
    return labels, rejected

def pair_features(labels, features):
    label_index, feature_index, rejected = {}, {}, []
    for lab in labels:
        key=(lab["resort"],lab["piste_id"],lab["valid_time"])
        label_index.setdefault(key,[]).append(lab)
    for n, row in enumerate(features, 1):
        try:
            resort=str(row["resort"]).strip().lower(); piste=str(row["piste_id"]).strip()
            init=parse_utc(row["init_time_utc"]); valid=parse_utc(row["valid_time_utc"])
            archived=parse_utc(row["archived_at_utc"]); available=parse_utc(row["feature_available_at_utc"])
            if init >= valid: raise LabelError("FORECAST_INIT_NOT_BEFORE_VALID")
            if archived > init: raise LabelError("FORECAST_ARCHIVED_AFTER_INIT")
            if available > init: raise LabelError("FEATURE_AVAILABLE_AFTER_INIT")
            if valid-init != timedelta(hours=float(row["lead_hours"])):
                raise LabelError("LEAD_INCONSISTENT")
            digest=str(row["feature_manifest_sha256"]).lower()
            if len(digest)!=64 or any(c not in "0123456789abcdef" for c in digest):
                raise LabelError("FEATURE_MANIFEST_SHA256_INVALID")
            if not isinstance(row.get("features"),dict) or not row["features"]:
                raise LabelError("FEATURES_MISSING")
            key=(resort,piste,valid)
            feature_index.setdefault(key,[]).append({"row":row,"init":init,"valid":valid})
        except (KeyError,TypeError,ValueError,LabelError) as exc:
            rejected.append({"feature_record":n,"code":str(exc)})
    pairs=[]
    for key, candidates in feature_index.items():
        targets=label_index.get(key,[])
        if not targets: continue
        if len(targets)!=1:
            rejected.append({"key":[str(x) for x in key],"code":"AMBIGUOUS_LABEL_DUPLICATES"}); continue
        if len(candidates)!=1:
            rejected.append({"key":[str(x) for x in key],"code":"AMBIGUOUS_FEATURE_DUPLICATES"}); continue
        row=candidates[0]["row"]; lab=targets[0]
        pairs.append({"resort":key[0],"piste_id":key[1],"issue_time_utc":candidates[0]["init"].isoformat(),
          "valid_time_utc":candidates[0]["valid"].isoformat(),"lead_hours":float(row["lead_hours"]),
          "model_id":str(row["model_id"]),"features":row["features"],"target_state":lab["state"],
          "target_state_raw":lab["state_raw"],"label_source_url":lab["source_url"],
          "label_source_sha256":lab["source_sha256"],"label_source_page":lab["source_page"],
          "feature_manifest_sha256":row["feature_manifest_sha256"]})
    pairs.sort(key=lambda p:(p["resort"],p["piste_id"],p["valid_time_utc"],p["model_id"]))
    return pairs,rejected

def write_report(labels_path, features_path, out_path):
    labels, label_rej=load_labels(labels_path)
    features=[json.loads(x) for x in Path(features_path).read_text(encoding="utf-8").splitlines() if x.strip()]
    pairs, pair_rej=pair_features(labels,features)
    report={"schema_version":"piste-opening-pairs/1",
      "labels_file_sha256":hashlib.sha256(Path(labels_path).read_bytes()).hexdigest(),
      "features_file_sha256":hashlib.sha256(Path(features_path).read_bytes()).hexdigest(),
      "n_labels_verified":len(labels),"n_label_rejected":len(label_rej),"n_feature_records":len(features),
      "n_pairs":len(pairs),"n_pairs_by_state":{s:sum(p["target_state"]==s for p in pairs)
      for s in ("OPEN","CLOSED","PARTIALLY_OPEN","IN_PROGRESS")},
      "status":"PAIRED" if pairs else "NO_EVALUABLE","pairs":pairs,
      "rejections":label_rej+pair_rej,"calibration_status":"NOT_CALIBRATED",
      "notice":"Pairing is not calibration. Partial and in-progress states remain separate."}
    Path(out_path).write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    return report

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(); p.add_argument("--labels",required=True); p.add_argument("--features",required=True); p.add_argument("--out",required=True)
    a=p.parse_args(); r=write_report(a.labels,a.features,a.out); print(f"status={r['status']} n_pairs={r['n_pairs']}")
