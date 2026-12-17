#!/usr/bin/env python3
"""Read-only discovery of the official SAIH Ebro historical graph/export portal.

No login, form submission, data download or endpoint guessing is performed.
The report contains only public same-origin paths and form field names.
"""
from __future__ import annotations

import json
import re
import sys
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

import httpx

URLS = (
    "https://www.saihebro.com/datos/graficas",
    "https://saihebro.com/datos/graficas",
    "https://find.saihebro.com/datos/informes",
)
TIMEOUT = httpx.Timeout(20.0, connect=8.0)
PATH_RE = re.compile(r"""(?:"|')((?:/|https?://)[^"'<> ]{1,240})(?:"|')""", re.I)
KEY_RE = re.compile(r"(?:api|ajax|export|histor|graf|datos|csv|excel|xlsx|descarg)", re.I)


class PortalParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.forms: list[dict] = []
        self.scripts: list[str] = []
        self._form: dict | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        if tag == "form":
            self._form = {"action": values.get("action") or "", "method": (values.get("method") or "get").lower(), "fields": []}
            self.forms.append(self._form)
        elif tag in {"input", "select", "textarea", "button"} and self._form is not None:
            name = values.get("name")
            if name:
                self._form["fields"].append({"tag": tag, "name": name, "type": values.get("type")})
        elif tag == "script" and values.get("src"):
            self.scripts.append(values["src"])


def same_origin_path(url: str, origin: str) -> str | None:
    absolute = urljoin(origin, url)
    parsed = urlparse(absolute)
    base = urlparse(origin)
    if parsed.scheme not in {"http", "https"} or parsed.netloc != base.netloc:
        return None
    return parsed.path


def main() -> int:
    report = {"source": "SAIH_EBRO_HISTORICAL_GRAPH_EXPORT_PORTAL", "checked_at": None, "targets": []}
    successes = 0
    with httpx.Client(timeout=TIMEOUT, follow_redirects=True, headers={
        "User-Agent": "NIEVE-public-data-discovery/1.0 (+https://github.com/DrRomanSalvador/NIEVE)"
    }) as client:
        for url in URLS:
            item = {"url": url, "status": None, "final_url": None, "content_type": None,
                    "bytes": 0, "forms": [], "scripts": [], "candidate_paths": [], "error": None}
            try:
                response = client.get(url)
                item.update(status=response.status_code, final_url=str(response.url),
                            content_type=response.headers.get("content-type"), bytes=len(response.content))
                if response.status_code != 200 or "html" not in response.headers.get("content-type", "").lower():
                    report["targets"].append(item)
                    continue
                parser = PortalParser()
                parser.feed(response.text)
                item["forms"] = parser.forms
                item["scripts"] = [same_origin_path(src, str(response.url)) for src in parser.scripts]
                item["scripts"] = [path for path in item["scripts"] if path]
                candidates: set[str] = set()
                for path in item["scripts"]:
                    script_response = client.get(urljoin(str(response.url), path))
                    if script_response.status_code != 200:
                        continue
                    for match in PATH_RE.findall(script_response.text):
                        candidate = same_origin_path(match, str(response.url))
                        if candidate and KEY_RE.search(candidate):
                            candidates.add(candidate)
                item["candidate_paths"] = sorted(candidates)[:100]
                successes += 1
            except httpx.HTTPError as exc:
                item["error"] = type(exc).__name__
            report["targets"].append(item)
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    if successes == 0:
        print("SAIH_PORTAL_DISCOVERY_BLOCKED: no official HTML portal could be read", file=sys.stderr)
        return 2
    if not any(item["forms"] or item["candidate_paths"] for item in report["targets"]):
        print("SAIH_PORTAL_DISCOVERY_INCOMPLETE: HTML available but no form or export path found", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
