#!/usr/bin/env python3
"""Read-only discovery and fetch of official Aragón CAAML XML links."""
from __future__ import annotations
import json
import re
import sys
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse
from xml.etree import ElementTree as ET
import httpx

PAGE_URL = "https://aludes.aragon.es/open-data/"
TIMEOUT = httpx.Timeout(25.0, connect=10.0)
XML_RE = re.compile(r"\\.xml(?:$|[?#])", re.I)

class LinkParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[dict] = []
        self._href: str | None = None
        self._text: list[str] = []
    def handle_starttag(self, tag, attrs):
        if tag == "a":
            values = dict(attrs)
            self._href = values.get("href")
            self._text = []
    def handle_data(self, data):
        if self._href is not None:
            self._text.append(data)
    def handle_endtag(self, tag):
        if tag == "a" and self._href is not None:
            self.links.append({"href": self._href, "text": " ".join(" ".join(self._text).split())})
            self._href = None
            self._text = []

def main() -> int:
    result = {"source_page": PAGE_URL, "checked_at": datetime.now(timezone.utc).isoformat(),
              "page_status": None, "page_bytes": 0, "xml_links": [], "fetches": [], "error": None}
    try:
        with httpx.Client(timeout=TIMEOUT, follow_redirects=True,
                          headers={"User-Agent":"NIEVE-public-data-probe/1.0"}) as client:
            page = client.get(PAGE_URL)
            result.update(page_status=page.status_code, page_bytes=len(page.content))
            page.raise_for_status()
            parser = LinkParser()
            parser.feed(page.text)
            candidates = []
            for item in parser.links:
                absolute = urljoin(str(page.url), item["href"])
                parsed = urlparse(absolute)
                if parsed.hostname == "static-aludes.aragon.es" and XML_RE.search(parsed.path):
                    candidates.append({"url": absolute, "label": item["text"], "found_in": "anchor"})
            # Also inspect inline HTML/JavaScript and same-origin script assets.
            pattern = re.compile(r"https?://static-aludes\\.aragon\\.es/[^\\s\"'<>]+?\\.xml(?:\\?[^\\s\"'<>]*)?", re.I)
            relative_pattern = re.compile(r"/bulletins/latest/[^\\s\"'<>]+?\\.xml", re.I)
            for match in pattern.findall(page.text):
                candidates.append({"url": match, "label": "", "found_in": "html_or_inline_js"})
            for match in relative_pattern.findall(page.text):
                candidates.append({"url": urljoin("https://static-aludes.aragon.es", match),
                                   "label": "", "found_in": "relative_html_or_inline_js"})
            for item in parser.scripts:
                script_url = urljoin(str(page.url), item)
                if urlparse(script_url).hostname != urlparse(str(page.url)).hostname:
                    continue
                script_response = client.get(script_url)
                if script_response.status_code == 200:
                    for match in pattern.findall(script_response.text):
                        candidates.append({"url": match, "label": "", "found_in": "script"})
            unique = {}
            for item in candidates:
                unique.setdefault(item["url"], item)
            candidates = list(unique.values())
            result["xml_links"] = candidates
            if not candidates:
                snippets = []
                for needle in ("static-aludes", ".xml", "bulletins/latest", "ES-CT-L"):
                    start = 0
                    while len(snippets) < 20:
                        pos = page.text.lower().find(needle.lower(), start)
                        if pos < 0:
                            break
                        snippets.append({"needle": needle, "context": page.text[max(0, pos-120):pos+220]})
                        start = pos + len(needle)
                result["html_clues"] = snippets
                raise ValueError("official open-data page contains no extractable static-aludes XML links")
            successful = 0
            for item in candidates:
                fetch = {"url": item["url"], "label": item["label"], "status": None,
                         "content_type": None, "bytes": 0, "root": None,
                         "bulletin_elements": 0, "danger_rating_elements": 0, "error": None}
                try:
                    response = client.get(item["url"])
                    fetch.update(status=response.status_code,
                                 content_type=response.headers.get("content-type"),
                                 bytes=len(response.content))
                    response.raise_for_status()
                    root = ET.fromstring(response.content)
                    fetch["root"] = root.tag
                    fetch["bulletin_elements"] = sum(1 for e in root.iter() if e.tag.lower().endswith("bulletin"))
                    fetch["danger_rating_elements"] = sum(1 for e in root.iter() if "dangerrating" in e.tag.lower())
                    successful += 1
                except (httpx.HTTPError, ET.ParseError, ValueError) as exc:
                    fetch["error"] = type(exc).__name__ + ": " + str(exc)[:180]
                result["fetches"].append(fetch)
            if successful == 0:
                raise ValueError("official XML links were discovered but none could be fetched and parsed")
    except (httpx.HTTPError, ValueError) as exc:
        result["error"] = type(exc).__name__ + ": " + str(exc)[:180]
        print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        print("ARAGON_CAAML_LIVE_PROBE_INCOMPLETE", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
