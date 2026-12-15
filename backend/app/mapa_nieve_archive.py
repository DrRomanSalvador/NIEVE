"""Respectful discovery of the public MAPA snow-report bibliography.

Only indexes publicly linked article pages. It checks robots.txt before crawling,
limits concurrency and does not download the PDFs.
"""
from __future__ import annotations

import asyncio
import copy
import re
import time
import unicodedata
from datetime import date
from html.parser import HTMLParser
from urllib.parse import parse_qs, urljoin, urlparse
from urllib.robotparser import RobotFileParser

import httpx

BASE = "https://www.mapa.gob.es"
LIST_URL = BASE + "/biblioteca/articulos/art_lista.asp"
ROBOTS_URL = BASE + "/robots.txt"
USER_AGENT = "NivoFusion-Pyrenees/0.6.1 (public ERHIN bibliography indexer)"
MAX_PAGES = 60
MAX_PAGE_BYTES = 2 * 1024 * 1024
TIMEOUT = httpx.Timeout(12.0, connect=5.0)
CACHE_TTL_SECONDS = 86400
_cache: dict[str, tuple[float, dict]] = {}
_lock = asyncio.Lock()


class _Anchors(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.items: list[tuple[str, str]] = []
        self.href: str | None = None
        self.text: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "a":
            self.href = dict(attrs).get("href")
            self.text = []

    def handle_data(self, data):
        if self.href and data.strip():
            self.text.append(data.strip())

    def handle_endtag(self, tag):
        if tag.lower() == "a" and self.href:
            self.items.append((self.href, " ".join(self.text)))
            self.href = None
            self.text = []


def _normalise(value: str) -> str:
    text = unicodedata.normalize("NFD", value.casefold())
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    return re.sub(r"\s+", " ", text).strip()


def parse_mapa_archive_page(html: str, page_number: int) -> list[dict]:
    parser = _Anchors()
    parser.feed(html)
    articles = []
    for href, title in parser.items:
        absolute = urljoin(LIST_URL, href)
        parsed = urlparse(absolute)
        query = parse_qs(parsed.query)
        if parsed.netloc.casefold() not in {"www.mapa.gob.es", "mapa.gob.es"}:
            continue
        if not parsed.path.casefold().endswith("/art_datos.asp"):
            continue
        article_id = (query.get("articuloid") or [None])[0]
        journal = (query.get("codrevista") or [None])[0]
        if not article_id or not journal:
            continue
        normalized_title = _normalise(title)
        if "ebro" not in normalized_title:
            continue
        if not any(term in normalized_title for term in ("mediciones nivales", "teledeteccion", "cubierta nival")):
            continue
        kind = "FIELD_MEASUREMENTS" if "mediciones nivales" in normalized_title else "REMOTE_SENSING"
        date_match = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", normalized_title)
        report_date = None
        if date_match:
            day, month, year = map(int, date_match.groups())
            try:
                report_date = date(year, month, day).isoformat()
            except ValueError:
                report_date = None
        articles.append({
            "article_id": str(article_id),
            "journal_code": str(journal),
            "title": title,
            "article_url": absolute,
            "page_found": page_number,
            "report_type": kind,
            "report_date": report_date,
            "pdf_url": None,
            "extraction_status": "DISCOVERED_NOT_DIGITIZED",
        })
    unique = {item["article_url"]: item for item in articles}
    return list(unique.values())


def parse_mapa_article_pdf_url(html: str, article_url: str) -> str | None:
    parser = _Anchors()
    parser.feed(html)
    for href, title in parser.items:
        absolute = urljoin(article_url, href)
        parsed = urlparse(absolute)
        if parsed.netloc.casefold() not in {"www.mapa.gob.es", "mapa.gob.es"}:
            continue
        path = parsed.path.casefold()
        if path.endswith(".pdf") and "/ministerio/pags/biblioteca/revistas/" in path:
            return absolute
    return None


def _robots_allowed(robots_text: str, url: str) -> bool:
    parser = RobotFileParser()
    parser.set_url(ROBOTS_URL)
    parser.parse(robots_text.splitlines())
    return parser.can_fetch(USER_AGENT, url)


async def discover_mapa_nieve_archive(*, max_pages: int = MAX_PAGES, resolve_pdf: bool = True, force_refresh: bool = False) -> dict:
    if not isinstance(max_pages, int) or max_pages < 1 or max_pages > MAX_PAGES:
        raise ValueError("max_pages must be between 1 and 60")
    cache_key = f"{max_pages}:{int(resolve_pdf)}"
    now = time.monotonic()
    cached = _cache.get(cache_key)
    if not force_refresh and cached and now < cached[0]:
        result = copy.deepcopy(cached[1])
        result["served_from_cache"] = True
        return result
    async with _lock:
        now = time.monotonic()
        cached = _cache.get(cache_key)
        if not force_refresh and cached and now < cached[0]:
            result = copy.deepcopy(cached[1])
            result["served_from_cache"] = True
            return result
        async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True,
                                     headers={"User-Agent": USER_AGENT}) as client:
            try:
                robots_response = await client.get(ROBOTS_URL)
                robots_response.raise_for_status()
            except httpx.HTTPError:
                return {"status":"ROBOTS_UNVERIFIED","source_id":"MAPA_NIEVE_ARCHIVE","articles":[],"notice":"robots.txt could not be verified; crawl not started."}
            robots_text = robots_response.text
            first_url = LIST_URL + "?materia=Nieve&page=1&tipo=materia"
            if not _robots_allowed(robots_text, first_url):
                return {"status":"ROBOTS_DISALLOW","source_id":"MAPA_NIEVE_ARCHIVE","articles":[],"notice":"MAPA robots.txt disallows the bibliography path for this user agent."}

            semaphore = asyncio.Semaphore(4)
            errors = []
            async def fetch_page(page: int):
                url = LIST_URL + f"?materia=Nieve&page={page}&tipo=materia"
                if not _robots_allowed(robots_text, url):
                    return page, [], "ROBOTS_DISALLOW"
                async with semaphore:
                    await asyncio.sleep(0.15)
                    try:
                        response = await client.get(url)
                        response.raise_for_status()
                        if len(response.content) > MAX_PAGE_BYTES:
                            return page, [], "PAGE_TOO_LARGE"
                        return page, parse_mapa_archive_page(response.text, page), None
                    except httpx.HTTPError as exc:
                        return page, [], type(exc).__name__

            results = await asyncio.gather(*(fetch_page(page) for page in range(1, max_pages + 1)))
            articles_by_url = {}
            for page, articles, error in results:
                if error:
                    errors.append({"page":page,"error":error})
                for article in articles:
                    articles_by_url[article["article_url"]] = article
            articles = list(articles_by_url.values())

            if resolve_pdf and articles:
                article_semaphore = asyncio.Semaphore(2)
                async def resolve(article: dict):
                    if not _robots_allowed(robots_text, article["article_url"]):
                        article["pdf_resolution_status"] = "ROBOTS_DISALLOW"
                        return
                    try:
                        async with article_semaphore:
                            await asyncio.sleep(0.15)
                            response = await client.get(article["article_url"])
                        response.raise_for_status()
                        article["pdf_url"] = parse_mapa_article_pdf_url(response.text, article["article_url"])
                        article["pdf_resolution_status"] = "RESOLVED" if article["pdf_url"] else "PDF_LINK_NOT_FOUND"
                    except httpx.HTTPError as exc:
                        article["pdf_resolution_status"] = type(exc).__name__
                await asyncio.gather(*(resolve(article) for article in articles))

        articles.sort(key=lambda item: (item["report_date"] or "0000-00-00", item["journal_code"], item["article_id"]))
        status = "COMPLETE_CATALOG_SCAN" if max_pages == MAX_PAGES and not errors else ("PARTIAL" if articles else "UNAVAILABLE")
        result = {
            "status": status,
            "source_id": "MAPA_NIEVE_ARCHIVE",
            "source_owner": "Ministerio de Agricultura, Pesca y Alimentación / Programa ERHIN",
            "source_url": LIST_URL + "?materia=Nieve&page=1&tipo=materia",
            "robots_checked": True,
            "pages_scanned": max_pages,
            "articles_found": len(articles),
            "articles": articles,
            "page_errors": errors,
            "pdfs_downloaded": 0,
            "notice": "This is bibliography discovery only. PDF links are resolved but PDFs are not downloaded or digitized. Public access does not establish commercial reuse rights.",
            "served_from_cache": False,
        }
        if articles and not errors:
            _cache[cache_key] = (time.monotonic() + CACHE_TTL_SECONDS, copy.deepcopy(result))
        return result
