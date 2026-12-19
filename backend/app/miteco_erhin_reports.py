"""Fetch and parse public MITECO/ERHIN weekly Ebro basin snow-resource reports."""
from __future__ import annotations

import asyncio
import copy
import hashlib
import re
import time
import unicodedata
from datetime import datetime, timezone
from html.parser import HTMLParser
from io import BytesIO
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser
from zipfile import BadZipFile, ZipFile

import httpx
from pypdf import PdfReader

ROOT_INDEX_URL = "https://www.miteco.gob.es/es/agua/temas/evaluacion-de-los-recursos-hidricos/erhin/datos-interes.html"
INDEX_URL = "https://www.miteco.gob.es/es/agua/temas/evaluacion-de-los-recursos-hidricos/erhin/datos-interes/erhin-informes-evolucion-recursos-nivales-2025-2026.html"
ARCHIVE_PATH_PREFIX = "/content/dam/miteco/es/agua/temas/evaluacion-de-los-recursos-hidricos/ERHIN/datos-interes/"
LEGACY_ARCHIVE_PATH_PREFIX = "/content/dam/miteco/es/agua/temas/evaluacion-de-los-recursos-hidricos/informesnivales"
LEGACY_PORTAL_URL = "https://origin.miteco.gob.es/app/publicaciones/rev_numero.asp?codrevista=ERNE"
LEGACY_ROBOTS_URL = "https://origin.miteco.gob.es/robots.txt"
ROBOTS_URL = "https://www.miteco.gob.es/robots.txt"
USER_AGENT = "NivoFusion-Pyrenees/0.6.1 (public MITECO ERHIN reports)"
ARCHIVE_PAGE_PATH_PREFIX = "/es/agua/temas/evaluacion-de-los-recursos-hidricos/erhin/datos-interes/"
ARCHIVE_PAGE_PATTERN = re.compile(r"erhin-informes-evolucion-recursos-nivales-(\d{4}-\d{4})\.html$", re.I)
TIMEOUT = httpx.Timeout(18.0, connect=6.0)
MAX_INDEX_BYTES = 2 * 1024 * 1024
MAX_PDF_BYTES = 18 * 1024 * 1024
MAX_ARCHIVE_BYTES = 100 * 1024 * 1024
MAX_ARCHIVE_MEMBERS = 100
MAX_ARCHIVE_UNCOMPRESSED_BYTES = 120 * 1024 * 1024
MAX_REPORTS = 300
CACHE_TTL = 86400
_cache: dict[object, tuple[float, dict]] = {}
_legacy_parse_cache: dict[int, tuple[float, dict]] = {}
_lock = asyncio.Lock()

BASINS = (
    "ARAGON EN EMBALSE DE YESA",
    "GALLEGO EN EMBALSE DE BUBAL",
    "GALLEGO EN SABINANIGO",
    "ARA EN BOLTANA",
)


class _PdfLinks(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hrefs: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() != "a":
            return
        href = dict(attrs).get("href")
        if href:
            self.hrefs.append(href)


class _LegacyAnchorLinks(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links: list[dict] = []
        self._current: dict | None = None

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "a":
            href = dict(attrs).get("href")
            if href:
                self._current = {"href": href, "text": ""}

    def handle_data(self, data):
        if self._current is not None:
            self._current["text"] += data

    def handle_endtag(self, tag):
        if tag.lower() == "a" and self._current is not None:
            self._current["text"] = re.sub(r"\s+", " ", self._current["text"]).strip()
            self.links.append(self._current)
            self._current = None


def _normalise(value: str) -> str:
    value = value.replace("²", "2").replace("³", "3")
    value = unicodedata.normalize("NFD", value.casefold())
    value = "".join(ch for ch in value if unicodedata.category(ch) != "Mn")
    return re.sub(r"\s+", " ", value).strip()


def _number(text: str | None) -> float | None:
    if not text:
        return None
    raw = text.strip()
    if not raw or raw.casefold() in {"dato no disponible", "nd", "n/d", "-"}:
        return None
    if "," in raw:
        raw = raw.replace(".", "").replace(",", ".")
    try:
        return float(raw)
    except ValueError:
        return None


def parse_miteco_erhin_ebro_text(text: str) -> dict:
    normalized = _normalise(text)
    records_with_positions = []
    report_date = None
    date_match = re.search(r"fecha del informe\s*:\s*(\d{2}/\d{2}/\d{4})", normalized)
    if date_match:
        try:
            report_date = datetime.strptime(date_match.group(1), "%d/%m/%Y").date().isoformat()
        except ValueError:
            pass
    fields = {
        "snowline_elevation_m": r"cota de inicio de nieve\s*\(m\)\s*:\s*([\d.,]+|dato no disponible)",
        "snow_covered_area_km2": r"superficie total innivada\s*\(km2\)\s*:\s*([\d.,]+)",
        "mean_water_equivalent_mm": r"altura equivalente de agua media\s*\(mm\)\s*:\s*([\d.,]+)",
        "vafn_hm3": r"volumen de agua en forma de nieve\s*\(hm3\)\s*:\s*([\d.,]+)",
    }
    basin_positions = sorted(
        (position, basin_name)
        for basin_name in BASINS
        if (position := normalized.find(_normalise(basin_name))) >= 0
    )
    for index, (position, basin_name) in enumerate(basin_positions):
        next_position = basin_positions[index + 1][0] if index + 1 < len(basin_positions) else len(normalized)
        block = normalized[position:next_position]
        local_date_match = re.search(r"fecha\s*:\s*(\d{2}/\d{2}/\d{4})", block)
        local_date = None
        if local_date_match:
            try:
                local_date = datetime.strptime(local_date_match.group(1), "%d/%m/%Y").date().isoformat()
            except ValueError:
                pass
        values = {key:_number(match.group(1)) if (match:=re.search(pattern,block)) else None
                  for key,pattern in fields.items()}
        if not any(value is not None for value in values.values()):
            continue
        records_with_positions.append((position, {
            "basin": basin_name.title(),
            "report_date": local_date or report_date,
            **values,
            "support":"BASIN_SCALE_ASTER_HYDROLOGICAL_MODEL",
            "measurement_scale":"BASIN",
        }))
    records = [item for _, item in sorted(records_with_positions, key=lambda pair: pair[0])]

    return {
        "status":"PARSED" if records else "REVIEW_REQUIRED",
        "report_date":report_date,
        "basin_summaries":records,
        "method":"ASTER hydrological model, as identified by the official MITECO report",
        "notice":"Provisional basin-scale model outputs. Not direct snow-depth measurements, not piste-level observations, and not a substitute for field measurements.",
    }


def parse_miteco_erhin_ebro_pdf(pdf_bytes: bytes) -> dict:
    if not pdf_bytes or len(pdf_bytes) > MAX_PDF_BYTES or not pdf_bytes.startswith(b"%PDF"):
        raise ValueError("invalid_or_oversized_miteco_erhin_pdf")
    reader = PdfReader(BytesIO(pdf_bytes), strict=True)
    text = "\n".join(page.extract_text(extraction_mode="layout") or page.extract_text() or "" for page in reader.pages)
    if not text.strip():
        raise ValueError("miteco_erhin_pdf_has_no_extractable_text_ocr_not_attempted")
    result = parse_miteco_erhin_ebro_text(text)
    result["pdf_page_count"] = len(reader.pages)
    result["pdf_sha256"] = hashlib.sha256(pdf_bytes).hexdigest()
    return result


def _robots_allowed(robots: RobotFileParser, url: str) -> bool:
    return robots.can_fetch(USER_AGENT, url)


def discover_miteco_erhin_season_pages(html: str, *, root_url: str = ROOT_INDEX_URL) -> list[dict]:
    """Resolve only official MITECO ERHIN season pages from the public archive index."""
    parser = _PdfLinks()
    parser.feed(html)
    pages = []
    for href in parser.hrefs:
        url = urljoin(root_url, href)
        parsed = urlparse(url)
        match = ARCHIVE_PAGE_PATTERN.search(parsed.path)
        if (parsed.scheme == "https" and parsed.hostname == "www.miteco.gob.es"
            and parsed.path.startswith(ARCHIVE_PAGE_PATH_PREFIX) and match):
            pages.append({"hydrological_year": match.group(1), "url": url})
    unique = {item["url"]: item for item in pages}
    return sorted(unique.values(), key=lambda item: int(item["hydrological_year"][:4]), reverse=True)


def discover_miteco_erhin_archive_urls(html: str, *, page_url: str) -> list[str]:
    """Resolve ZIP/PDF report archives only under the official MITECO ERHIN data path."""
    parser = _PdfLinks()
    parser.feed(html)
    urls = []
    for href in parser.hrefs:
        url = urljoin(page_url, href)
        parsed = urlparse(url)
        if (parsed.scheme == "https" and parsed.hostname == "www.miteco.gob.es"
            and parsed.path.startswith((ARCHIVE_PATH_PREFIX, LEGACY_ARCHIVE_PATH_PREFIX))
            and parsed.path.casefold().endswith((".zip", ".pdf"))):
            urls.append(url)
    return list(dict.fromkeys(urls))


def parse_miteco_erhin_ebro_zip(zip_bytes: bytes) -> dict:
    """Parse Ebro basin PDF reports contained in a MITECO weekly ZIP without extracting to disk."""
    if not zip_bytes or len(zip_bytes) > MAX_ARCHIVE_BYTES or not zip_bytes.startswith(b"PK"):
        raise ValueError("invalid_or_oversized_miteco_erhin_zip")
    reports = []
    total_uncompressed = 0
    try:
        with ZipFile(BytesIO(zip_bytes)) as archive:
            members = archive.infolist()
            if len(members) > MAX_ARCHIVE_MEMBERS:
                raise ValueError("miteco_erhin_zip_member_count_exceeded")
            for info in members:
                if info.is_dir() or not info.filename.casefold().endswith(".pdf"):
                    continue
                if info.filename.startswith(("/", "\\\\")) or ".." in info.filename.replace("\\\\", "/").split("/"):
                    raise ValueError("miteco_erhin_zip_unsafe_member_path")
                if info.file_size < 1 or info.file_size > MAX_PDF_BYTES:
                    reports.append({"member": info.filename, "status": "UNPARSED", "error_code": "pdf_member_size_out_of_bounds"})
                    continue
                total_uncompressed += info.file_size
                if total_uncompressed > MAX_ARCHIVE_UNCOMPRESSED_BYTES:
                    raise ValueError("miteco_erhin_zip_uncompressed_size_exceeded")
                payload = archive.read(info)
                try:
                    parsed = parse_miteco_erhin_ebro_pdf(payload)
                    if parsed.get("basin_summaries"):
                        reports.append({
                            "member": info.filename,
                            "pdf_sha256": parsed.get("pdf_sha256"),
                            **parsed,
                        })
                except Exception as exc:
                    reports.append({"member": info.filename, "status": "UNPARSED", "error_code": type(exc).__name__})
    except BadZipFile as exc:
        raise ValueError("invalid_miteco_erhin_zip") from exc
    parsed = [item for item in reports if item.get("status") == "PARSED"]
    basin_summaries = [summary for item in parsed for summary in item.get("basin_summaries", [])]
    return {
        "status": "PARSED" if basin_summaries else "REVIEW_REQUIRED",
        "archive_sha256": hashlib.sha256(zip_bytes).hexdigest(),
        "pdf_members_seen": len(reports),
        "pdf_reports_parsed": len(parsed),
        "reports": reports,
        "basin_summaries": basin_summaries,
        "support": "BASIN_SCALE_ASTER_HYDROLOGICAL_MODEL",
        "measurement_scale": "BASIN",
        "notice": "Only extractable Ebro basin summaries are returned. ZIP member PDFs for other basins are not treated as Ebro observations; OCR is not attempted.",
    }


async def discover_miteco_erhin_legacy_archive(*, force_refresh: bool = False) -> dict:
    """Discover the official 2011–2014 ERHIN portal without bypassing robots or access controls."""
    cache_key = "legacy_2011_2014"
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
                robots_response = await client.get(LEGACY_ROBOTS_URL)
                robots_response.raise_for_status()
                robots = RobotFileParser()
                robots.set_url(LEGACY_ROBOTS_URL)
                robots.parse(robots_response.text.splitlines())
            except httpx.HTTPError:
                return {"status":"ROBOTS_UNVERIFIED","source_id":"MITECO_ERHIN_WEEKLY_ARCHIVE_2011_2014",
                        "portal_url":LEGACY_PORTAL_URL,"links":[],"direct_report_files":[]}
            if not _robots_allowed(robots, LEGACY_PORTAL_URL):
                return {"status":"ROBOTS_DISALLOW","source_id":"MITECO_ERHIN_WEEKLY_ARCHIVE_2011_2014",
                        "portal_url":LEGACY_PORTAL_URL,"links":[],"direct_report_files":[]}
            try:
                response = await client.get(LEGACY_PORTAL_URL)
                response.raise_for_status()
                if len(response.content) > MAX_INDEX_BYTES:
                    raise ValueError("miteco_legacy_archive_page_oversized")
                final_host = urlparse(str(response.url)).hostname
                if final_host not in {"origin.miteco.gob.es", "www.miteco.gob.es"}:
                    raise ValueError("miteco_legacy_archive_redirected_outside_official_host")
                parser = _LegacyAnchorLinks()
                parser.feed(response.text)
            except (httpx.HTTPError, ValueError):
                return {"status":"UNAVAILABLE","source_id":"MITECO_ERHIN_WEEKLY_ARCHIVE_2011_2014",
                        "portal_url":LEGACY_PORTAL_URL,"links":[],"direct_report_files":[]}
        links = []
        for item in parser.links:
            url = urljoin(str(response.url), item["href"])
            parsed = urlparse(url)
            if parsed.scheme != "https" or parsed.hostname not in {"origin.miteco.gob.es", "www.miteco.gob.es"}:
                continue
            if not (parsed.path.startswith("/app/publicaciones/") or
                    parsed.path.startswith("/content/dam/miteco/")):
                continue
            links.append({"title":item["text"],"url":url,"kind":"DIRECT_REPORT" if parsed.path.casefold().endswith((".pdf",".zip")) else "PORTAL_PAGE"})
        links_discovered_total = len(links)
        direct_files_discovered_total = sum(item["kind"] == "DIRECT_REPORT" for item in links)
        links = links[:100]
        direct = [item for item in links if item["kind"] == "DIRECT_REPORT"]
        result = {
            "status":"AVAILABLE" if direct else ("PORTAL_ONLY" if links else "NO_LINKS"),
            "source_id":"MITECO_ERHIN_WEEKLY_ARCHIVE_2011_2014",
            "portal_url":LEGACY_PORTAL_URL,
            "links":links,
            "direct_report_files":direct,
            "links_found":links_discovered_total,
            "links_returned":len(links),
            "links_truncated":links_discovered_total > len(links),
            "direct_report_files_found":direct_files_discovered_total,
            "direct_report_files_returned":len(direct),
            "direct_report_files_truncated":direct_files_discovered_total > len(direct),
            "notice":"Only links advertised by the official portal are returned. No login, cookie challenge, captcha or access restriction is bypassed; direct files are not treated as parsed observations.",
            "retrieved_at_utc":datetime.now(timezone.utc).isoformat(),
            "served_from_cache":False,
        }
        _cache[cache_key] = (time.monotonic() + CACHE_TTL, copy.deepcopy(result))
        return result


async def fetch_miteco_erhin_legacy_historicals(*, max_reports: int = 100, force_refresh: bool = False) -> dict:
    """Discover, fetch and parse public 2011-2014 ERHIN PDF/ZIP files under robots.txt policy."""
    if not isinstance(max_reports, int) or max_reports < 1 or max_reports > 100:
        raise ValueError("max_reports must be between 1 and 100")
    now = time.monotonic()
    cached = _legacy_parse_cache.get(max_reports)
    if not force_refresh and cached and now < cached[0]:
        result = copy.deepcopy(cached[1])
        result["served_from_cache"] = True
        return result

    discovery = await discover_miteco_erhin_legacy_archive(force_refresh=force_refresh)
    if discovery.get("status") not in {"AVAILABLE", "PORTAL_ONLY"}:
        return {
            "status": discovery.get("status", "UNAVAILABLE"),
            "source_id": "MITECO_ERHIN_WEEKLY_ARCHIVE_2011_2014",
            "discovery": discovery,
            "reports": [],
            "basin_summaries": [],
            "notice": "Legacy ERHIN portal discovery did not return usable public report links; no download was attempted.",
        }

    all_files = discovery.get("direct_report_files") or []
    files_discovered = int(discovery.get("direct_report_files_found") or len(all_files))
    selected = all_files[:max_reports]
    not_selected = max(0, files_discovered - len(selected))

    try:
        async with httpx.AsyncClient(
            timeout=TIMEOUT,
            follow_redirects=False,
            headers={"User-Agent": USER_AGENT},
        ) as client:
            robots_response = await client.get(LEGACY_ROBOTS_URL)
            robots_response.raise_for_status()
            robots = RobotFileParser()
            robots.parse(robots_response.text.splitlines())

            semaphore = asyncio.Semaphore(2)

            async def process(item: dict) -> dict:
                url = str(item.get("url") or "")
                parsed_url = urlparse(url)
                if parsed_url.scheme != "https" or parsed_url.hostname not in {"origin.miteco.gob.es", "www.miteco.gob.es"}:
                    return {"url": url, "status": "REJECTED_URL", "basin_summaries": []}
                if not _robots_allowed(robots, url):
                    return {"url": url, "status": "ROBOTS_DISALLOW", "basin_summaries": []}
                async with semaphore:
                    try:
                        response = await client.get(url)
                        response.raise_for_status()
                        payload = response.content
                        if parsed_url.path.casefold().endswith(".zip"):
                            if len(payload) > MAX_ARCHIVE_BYTES:
                                raise ValueError("legacy_archive_oversized")
                            parsed = parse_miteco_erhin_ebro_zip(payload)
                        elif parsed_url.path.casefold().endswith(".pdf"):
                            if len(payload) > MAX_PDF_BYTES:
                                raise ValueError("legacy_pdf_oversized")
                            parsed = parse_miteco_erhin_ebro_pdf(payload)
                        else:
                            return {"url": url, "status": "UNSUPPORTED_FORMAT", "basin_summaries": []}
                        return {
                            "title": item.get("title"),
                            "url": url,
                            "format": "ZIP" if parsed_url.path.casefold().endswith(".zip") else "PDF",
                            "status": parsed.get("status", "UNPARSED"),
                            "content_bytes": len(payload),
                            "sha256": hashlib.sha256(payload).hexdigest(),
                            "basin_summaries": parsed.get("basin_summaries", []),
                            "reports": parsed.get("reports", []),
                            "report_count": len(parsed.get("reports", [])),
                            "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
                            "source_semantics": "HISTORICAL_ERHIN_REPORT_EXTRACTED_BASIN_SUMMARY",
                        }
                    except (httpx.HTTPError, ValueError, BadZipFile) as exc:
                        return {
                            "title": item.get("title"),
                            "url": url,
                            "status": "UNPARSED",
                            "error_code": type(exc).__name__,
                            "basin_summaries": [],
                        }

            reports = await asyncio.gather(*(process(item) for item in selected))
    except httpx.HTTPError as exc:
        return {
            "status": "ROBOTS_UNVERIFIED",
            "source_id": "MITECO_ERHIN_WEEKLY_ARCHIVE_2011_2014",
            "error_code": type(exc).__name__,
            "reports": [],
            "basin_summaries": [],
            "notice": "Legacy ERHIN robots.txt could not be verified; no report files were downloaded.",
        }

    parsed_count = sum(item.get("status") == "PARSED" for item in reports)
    blocked_count = sum(item.get("status") == "ROBOTS_DISALLOW" for item in reports)
    unparsed_count = sum(item.get("status") in {"UNPARSED", "REVIEW_REQUIRED"} for item in reports)
    basin_summaries = [
        {**summary, "archive_url": report.get("url"), "archive_sha256": report.get("sha256")}
        for report in reports for summary in report.get("basin_summaries", [])
    ]
    status = (
        "AVAILABLE" if parsed_count == len(reports) and not not_selected and not blocked_count and not unparsed_count
        else "PARTIAL" if parsed_count or reports else "NO_PARSED_REPORTS"
    )
    result = {
        "status": status,
        "source_id": "MITECO_ERHIN_WEEKLY_ARCHIVE_2011_2014",
        "source_owner": "MITECO / Programa ERHIN",
        "portal_url": LEGACY_PORTAL_URL,
        "files_discovered": files_discovered,
        "files_selected": len(selected),
        "files_not_selected_due_to_limit": not_selected,
        "files_processed": len(reports),
        "files_parsed": parsed_count,
        "files_blocked_by_robots": blocked_count,
        "files_unparsed": unparsed_count,
        "reports": reports,
        "basin_summaries": basin_summaries,
        "links": discovery.get("links", []),
        "license_status": "PUBLIC_ACCESS_CONFIRMED_DOCUMENT_REUSE_TERMS_TO_VALIDATE",
        "commercial_use_permitted": False,
        "notice": "Only public MITECO ERHIN reports linked by the official portal are fetched. robots.txt is checked before each request. At most 100 direct files are processed per request. Parsed values are basin summaries, not piste-level observations; unextractable files remain unparsed and OCR is not attempted.",
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "served_from_cache": False,
    }
    _legacy_parse_cache[max_reports] = (time.monotonic() + CACHE_TTL, copy.deepcopy(result))
    return result


async def fetch_miteco_erhin_ebro_weekly_reports(*, max_reports: int = 300, force_refresh: bool = False) -> dict:
    """Discover and parse official weekly ZIP/PDF archives across all public MITECO seasons."""
    if not isinstance(max_reports, int) or max_reports < 1 or max_reports > MAX_REPORTS:
        raise ValueError("max_reports must be between 1 and 300")
    now = time.monotonic()
    cached = _cache.get(max_reports)
    if not force_refresh and cached and now < cached[0]:
        result = copy.deepcopy(cached[1])
        result["served_from_cache"] = True
        return result
    async with _lock:
        now = time.monotonic()
        cached = _cache.get(max_reports)
        if not force_refresh and cached and now < cached[0]:
            result = copy.deepcopy(cached[1])
            result["served_from_cache"] = True
            return result
        async with httpx.AsyncClient(
            timeout=TIMEOUT, follow_redirects=True,
            headers={"User-Agent": USER_AGENT},
        ) as client:
            try:
                robots_response = await client.get(ROBOTS_URL)
                robots_response.raise_for_status()
                robots = RobotFileParser()
                robots.parse(robots_response.text.splitlines())
                if not _robots_allowed(robots, ROOT_INDEX_URL):
                    return {
                        "status": "ROBOTS_DISALLOW",
                        "source_id": "MITECO_ERHIN_HISTORICAL_REPORT_ARCHIVE_2018_2026",
                        "archives": [],
                        "notice": "robots.txt disallows the official MITECO ERHIN index; no content was fetched.",
                    }
            except httpx.HTTPError:
                return {
                    "status": "ROBOTS_UNVERIFIED",
                    "source_id": "MITECO_ERHIN_HISTORICAL_REPORT_ARCHIVE_2018_2026",
                    "archives": [],
                    "notice": "MITECO robots.txt could not be verified; no archive content was fetched.",
                }
            try:
                root = await client.get(ROOT_INDEX_URL)
                root.raise_for_status()
                if len(root.content) > MAX_INDEX_BYTES:
                    raise ValueError("miteco_erhin_root_index_oversized")
                season_pages = discover_miteco_erhin_season_pages(root.text)
                if not season_pages:
                    season_pages = [{"hydrological_year": "2025-2026", "url": INDEX_URL}]
                archive_items = []
                robots_blocked_pages = 0
                year_pages_unavailable = []
                for season in season_pages:
                    if not _robots_allowed(robots, season["url"]):
                        robots_blocked_pages += 1
                        continue
                    try:
                        page = await client.get(season["url"])
                        page.raise_for_status()
                        if len(page.content) > MAX_INDEX_BYTES:
                            raise ValueError("miteco_erhin_season_page_oversized")
                        for url in discover_miteco_erhin_archive_urls(page.text, page_url=season["url"]):
                            archive_items.append({
                                "hydrological_year": season["hydrological_year"],
                                "archive_url": url,
                                "index_url": season["url"],
                            })
                    except (httpx.HTTPError, ValueError) as exc:
                        year_pages_unavailable.append({
                            "hydrological_year": season["hydrological_year"],
                            "error_code": type(exc).__name__,
                        })
                        continue
                # Deduplicate while preserving newest-season/listed-report order.
                unique_archive_items = []
                seen_archive_urls = set()
                for item in archive_items:
                    if item["archive_url"] not in seen_archive_urls:
                        seen_archive_urls.add(item["archive_url"])
                        unique_archive_items.append(item)
                archive_items = unique_archive_items
                archives_discovered_total = len(archive_items)
                # Process at most max_reports; report the total discovered and the truncation explicitly.
                archive_items = archive_items[:max_reports]
                candidate_archive_count = len(archive_items)
                archive_items = [
                    item for item in archive_items
                    if _robots_allowed(robots, item["archive_url"])
                ]
                robots_blocked_archives = candidate_archive_count - len(archive_items)
            except (httpx.HTTPError, ValueError):
                return {
                    "status": "UNAVAILABLE", "source_id": "MITECO_ERHIN_HISTORICAL_REPORT_ARCHIVE_2018_2026",
                    "archives": [], "notice": "Official MITECO ERHIN archive index could not be retrieved.",
                }
            if not archive_items:
                return {
                    "status": "ROBOTS_DISALLOW" if robots_blocked_pages or robots_blocked_archives else "UNAVAILABLE",
                    "source_id": "MITECO_ERHIN_HISTORICAL_REPORT_ARCHIVE_2018_2026",
                    "archives": [],
                    "robots_blocked_pages": robots_blocked_pages,
                    "robots_blocked_archives": robots_blocked_archives,
                    "year_pages_unavailable": year_pages_unavailable,
                    "notice": "No permitted official MITECO ERHIN ZIP/PDF archives were found.",
                }
            semaphore = asyncio.Semaphore(3)

            async def process(item: dict) -> dict:
                async with semaphore:
                    url = item["archive_url"]
                    try:
                        response = await client.get(url)
                        response.raise_for_status()
                        if len(response.content) > MAX_ARCHIVE_BYTES:
                            raise ValueError("miteco_erhin_archive_oversized")
                        if url.casefold().endswith(".zip"):
                            parsed = parse_miteco_erhin_ebro_zip(response.content)
                        else:
                            parsed = parse_miteco_erhin_ebro_pdf(response.content)
                            parsed["reports"] = [parsed] if parsed.get("basin_summaries") else []
                        return {
                            "hydrological_year": item["hydrological_year"],
                            "archive_url": url,
                            "index_url": item["index_url"],
                            **parsed,
                        }
                    except Exception as exc:
                        return {
                            "hydrological_year": item["hydrological_year"],
                            "archive_url": url,
                            "index_url": item["index_url"],
                            "status": "UNPARSED",
                            "reports": [],
                            "basin_summaries": [],
                            "error_code": type(exc).__name__,
                        }

            archives = await asyncio.gather(*(process(item) for item in archive_items))
        parsed_count = sum(item.get("status") == "PARSED" for item in archives)
        basin_summaries = [summary for item in archives for summary in item.get("basin_summaries", [])]
        seasons = sorted({item["hydrological_year"] for item in archive_items}, reverse=True)
        reports = []
        for archive_item in archives:
            nested_reports = archive_item.get("reports") or []
            if nested_reports:
                reports.extend({
                    "hydrological_year": archive_item.get("hydrological_year"),
                    "archive_url": archive_item.get("archive_url"),
                    "pdf_member": report.get("member"),
                    **report,
                } for report in nested_reports)
            elif archive_item.get("basin_summaries"):
                reports.append(archive_item)
        reports_parsed = sum(report.get("status") == "PARSED" for report in reports)
        review_count = sum(report.get("status") == "REVIEW_REQUIRED" for report in reports)
        unparsed_count = sum(report.get("status") == "UNPARSED" for report in reports)
        archives_not_selected_due_to_limit = max(0, archives_discovered_total - candidate_archive_count)
        result = {
            "status": (
                "AVAILABLE"
                if parsed_count == len(archives) and not archives_not_selected_due_to_limit
                and not robots_blocked_pages and not robots_blocked_archives
                and not year_pages_unavailable and not review_count and not unparsed_count
                else "PARTIAL" if parsed_count
                else "ROBOTS_DISALLOW" if robots_blocked_pages or robots_blocked_archives
                else "UNAVAILABLE"
            ),
            "source_id": "MITECO_ERHIN_HISTORICAL_REPORT_ARCHIVE_2018_2026",
            "source_owner": "Ministerio para la Transición Ecológica y el Reto Demográfico / Confederaciones Hidrográficas",
            "archive_index_url": ROOT_INDEX_URL,
            "seasons_discovered": seasons,
            "year_pages_unavailable": year_pages_unavailable,
            "robots_blocked_pages": robots_blocked_pages,
            "archives_found": archives_discovered_total,
            "archives_selected": candidate_archive_count,
            "archives_not_selected_due_to_limit": archives_not_selected_due_to_limit,
            "archives_processed": len(archives),
            "robots_blocked_archives": robots_blocked_archives,
            "archives_parsed": parsed_count,
            "reports_processed": len(reports),
            "reports_parsed": reports_parsed,
            "reports_review_required": review_count,
            "reports_unparsed": unparsed_count,
            "reports": reports,
            "basin_summary_count": len(basin_summaries),
            "archives": archives,
            "basin_summaries": basin_summaries,
            "license_status": "PUBLIC_ACCESS_CONFIRMED_DOCUMENT_REUSE_TERMS_TO_VALIDATE",
            "commercial_use_permitted": False,
            "notice": "MITECO seasonal ZIP/PDF archive across publicly listed hydrological seasons 2018-19 onward. robots.txt is checked before each request. At most max_reports archives are processed per request; any discovered but unselected archives are counted explicitly. VAFN, snow-covered area and equivalent water height are basin-scale ASTER model outputs, provisional and subject to review; not piste-level measurements. Unextractable PDFs remain unparsed; OCR is not attempted.",
            "served_from_cache": False,
        }
        if parsed_count:
            _cache[max_reports] = (time.monotonic() + CACHE_TTL, copy.deepcopy(result))
        return result
