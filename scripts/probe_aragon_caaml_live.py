#!/usr/bin/env python3
"""Read-only live probe for the official Aragón CAAML avalanche bulletin."""
from __future__ import annotations
import json
import sys
from datetime import datetime, timezone
from xml.etree import ElementTree as ET
import httpx

URL = "https://static-aludes.aragon.es/bulletins/latest/ES-CT-L_es.xml"

def main() -> int:
    result = {"source_url": URL, "checked_at": datetime.now(timezone.utc).isoformat(),
              "status": None, "content_type": None, "bytes": 0, "root": None,
              "bulletin_elements": 0, "danger_rating_elements": 0, "error": None}
    try:
        response = httpx.get(URL, timeout=httpx.Timeout(25.0, connect=10.0),
                             follow_redirects=True,
                             headers={"User-Agent": "NIEVE-public-data-probe/1.0"})
        result.update(status=response.status_code,
                      content_type=response.headers.get("content-type"),
                      bytes=len(response.content))
        response.raise_for_status()
        root = ET.fromstring(response.content)
        result["root"] = root.tag
        result["bulletin_elements"] = sum(1 for e in root.iter() if e.tag.lower().endswith("bulletin"))
        result["danger_rating_elements"] = sum(1 for e in root.iter() if "dangerrating" in e.tag.lower())
        if result["bulletin_elements"] == 0:
            raise ValueError("valid XML but no Bulletin elements found")
    except (httpx.HTTPError, ET.ParseError, ValueError) as exc:
        result["error"] = type(exc).__name__ + ": " + str(exc)[:180]
        print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        print("ARAGON_CAAML_LIVE_PROBE_FAILED", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
