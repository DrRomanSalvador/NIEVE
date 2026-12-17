#!/usr/bin/env python3
"""Read-only discovery probe for public SAIH Ebro historical snow data."""
from __future__ import annotations
import asyncio, json, re
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse
import httpx

HOSTS = ("www.saihebro.com", "desktop2.saihebro.com", "webapp.1.saihebro.com")
PATHS = {
    "historical_chart_ui": "/datos/graficas",
    "bachimana_station": "/tiempo-real/estacion-telenivometros-N004-bachimana",
    "canal_roya_station": "/tiempo-real/estacion-telenivometros-N003-canal-roya",
}
MAX_PAGE_BYTES = 2 * 1024 * 1024
MAX_SCRIPT_BYTES = 2 * 1024 * 1024
USER_AGENT = "NivoFusion-Pyrenees-public-source-audit/1.0"

class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title, self.in_title, self.scripts, self.links, self.forms, self._text = [], False, [], [], [], []
        self._form = None
    def handle_starttag(self, tag, attrs):
        attrs, tag = dict(attrs), tag.lower()
        if tag == "title": self.in_title = True
        elif tag == "script" and attrs.get("src"): self.scripts.append(attrs["src"])
        elif tag == "a" and attrs.get("href"): self.links.append({"href": attrs["href"], "text": ""})
        elif tag == "form":
            self._form = {"action": attrs.get("action"), "method": attrs.get("method", "get")}
            self.forms.append(self._form)
    def handle_data(self, data):
        if self.in_title: self.title.append(data)
        if data and data.strip(): self._text.append(data.strip())
    def handle_endtag(self, tag):
        if tag.lower() == "title": self.in_title = False
        elif tag.lower() == "form": self._form = None

async def main():
    output = Path("artifacts/saih-public-history-probe.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    result = {
        "status": "DISCOVERY_ONLY", "source": "SAIH_EBRO",
        "fetched_at_utc": datetime.now(timezone.utc).isoformat(),
        "pages": {}, "discovered_endpoints": [],
        "notice": "Read-only anonymous GET probe. No login, cookies, account creation, POST or data writes.",
    }
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(8.0, connect=4.0), follow_redirects=True,
        headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/javascript,*/*"},
    ) as client:
        for name, path in PATHS.items():
            variants = []
            for host in HOSTS:
                url = f"https://{host}{path}"
                try:
                    response = await client.get(url)
                    body = response.content[:MAX_PAGE_BYTES]
                    page_text = body.decode(response.encoding or "utf-8", errors="replace")
                    parser = PageParser()
                    parser.feed(page_text)
                    item = {
                        "requested_url": url, "final_url": str(response.url),
                        "http_status": response.status_code,
                        "content_type": response.headers.get("content-type"),
                        "bytes_read": len(body), "title": " ".join(parser.title).strip(),
                        "script_urls": [urljoin(str(response.url), src) for src in parser.scripts[:15]],
                        "forms": parser.forms[:20],
                        "links": [{"url": urljoin(str(response.url), x["href"]), "text": x["text"]} for x in parser.links[:100]],
                        "text_excerpt": " ".join(parser._text)[:4000],
                    }
                    variants.append(item)
                    if response.status_code == 200:
                        result["pages"][name] = item
                        if name == "historical_chart_ui":
                            for script_url in item["script_urls"]:
                                parsed = urlparse(script_url)
                                if parsed.scheme not in {"https", "http"} or not parsed.netloc:
                                    continue
                                try:
                                    js_response = await client.get(script_url)
                                    js = js_response.content[:MAX_SCRIPT_BYTES].decode(js_response.encoding or "utf-8", errors="replace")
                                    paths = sorted(set(re.findall(
                                        r"""["']((?:https?://[^"']+|/[^"']*(?:api|datos|graf|histor|senal|estac)[^"']*|[^"']*(?:api|datos|graf|histor|senal|estac)[^"']*))["']""",
                                        js, flags=re.I,
                                    )))
                                    if paths:
                                        result["discovered_endpoints"].append({
                                            "script_url": script_url, "http_status": js_response.status_code,
                                            "candidate_paths": paths[:100],
                                        })
                                except httpx.HTTPError as exc:
                                    result["discovered_endpoints"].append({"script_url": script_url, "error": type(exc).__name__})
                        break
                except httpx.HTTPError as exc:
                    variants.append({"requested_url": url, "error": type(exc).__name__, "detail": str(exc)[:300]})
            else:
                result["pages"][name] = {"variants": variants}
    result["status"] = "DISCOVERY_COMPLETED" if result["pages"] else "UNAVAILABLE"
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": result["status"],
        "pages": {name: {"http_status": item.get("http_status"), "final_url": item.get("final_url"),
                         "title": item.get("title"), "script_count": len(item.get("script_urls", [])),
                         "form_count": len(item.get("forms", []))}
                  for name, item in result["pages"].items()},
        "candidate_endpoint_count": sum(len(x.get("candidate_paths", [])) for x in result["discovered_endpoints"]),
        "output": str(output),
    }, ensure_ascii=False))

if __name__ == "__main__":
    asyncio.run(main())
