"""Fetch and parse public MITECO/ERHIN weekly Ebro basin snow-resource reports."""
from __future__ import annotations

import asyncio
import copy
import hashlib
import re
import time
import unicodedata
import zipfile
from pathlib import PurePosixPath
from datetime import datetime, timezone
from html.parser import HTMLParser
from io import BytesIO
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import httpx
from pypdf import PdfReader

HISTORICAL_INDEX_URL = "https://www.miteco.gob.es/es/agua/temas/evaluacion-de-los-recursos-hidricos/erhin/datos-interes.html"
INDEX_URL = "https://www.miteco.gob.es/es/agua/temas/evaluacion-de-los-recursos-hidricos/erhin/datos-interes/erhin-informes-evolucion-recursos-nivales-2025-2026.html"
PDF_PREFIX = "https://www.miteco.gob.es/content/dam/miteco/es/agua/temas/evaluacion-de-los-recursos-hidricos/ERHIN/datos-interes/informes-2025-2026/"
ROBOTS_URL = "https://www.miteco.gob.es/robots.txt"
USER_AGENT = "NivoFusion-Pyrenees/0.6.1 (public MITECO ERHIN reports)"
TIMEOUT = httpx.Timeout(18.0, connect=6.0)
MAX_INDEX_BYTES = 2 * 1024 * 1024
MAX_PDF_BYTES = 18 * 1024 * 1024
MAX_ARCHIVE_BYTES = 100 * 1024 * 1024
MAX_ZIP_ENTRIES = 300
MAX_ARCHIVE_COUNT = 80
MAX_REPORTS = 30
CACHE_TTL = 86400
_cache: dict[int, tuple[float, dict]] = {}
_history_cache: dict[tuple[int, int], tuple[float, dict]] = {}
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
    records = []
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
    for basin_name in BASINS:
        marker = _normalise(basin_name)
        position = normalized.find(marker)
        if position < 0:
            continue
        next_positions = [normalized.find(_normalise(other), position + len(marker))
                          for other in BASINS if other != basin_name]
        next_positions = [item for item in next_positions if item >= 0]
        block = normalized[position:min(next_positions)] if next_positions else normalized[position:]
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
        records.append({
            "basin": basin_name.title(),
            "report_date": local_date or report_date,
            **values,
            "support":"BASIN_SCALE_ASTER_HYDROLOGICAL_MODEL",
            "measurement_scale":"BASIN",
        })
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


async def fetch_miteco_erhin_ebro_weekly_reports(*, max_reports: int = 21, force_refresh: bool = False) -> dict:
    if not isinstance(max_reports,int) or max_reports < 1 or max_reports > MAX_REPORTS:
        raise ValueError("max_reports must be between 1 and 30")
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
        async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True,
                                     headers={"User-Agent":USER_AGENT}) as client:
            try:
                robots_response = await client.get(ROBOTS_URL)
                robots_response.raise_for_status()
                robots = RobotFileParser()
                robots.parse(robots_response.text.splitlines())
                if not robots.can_fetch(USER_AGENT, INDEX_URL):
                    return {"status":"ROBOTS_DISALLOW","source_id":"MITECO_ERHIN_EBRO_BHS_2025_2026",
                            "reports":[],"notice":"robots.txt disallows the official MITECO report index; no content was fetched."}
            except httpx.HTTPError:
                return {"status":"ROBOTS_UNVERIFIED","source_id":"MITECO_ERHIN_EBRO_BHS_2025_2026",
                        "reports":[],"notice":"MITECO robots.txt could not be verified; no report content was fetched."}
            try:
                index = await client.get(INDEX_URL)
                index.raise_for_status()
                if len(index.content) > MAX_INDEX_BYTES:
                    raise ValueError("miteco_erhin_index_oversized")
            except (httpx.HTTPError, ValueError):
                return {"status":"UNAVAILABLE","source_id":"MITECO_ERHIN_EBRO_BHS_2025_2026",
                        "reports":[],"notice":"Official MITECO report index could not be retrieved."}
            parser = _PdfLinks()
            parser.feed(index.text)
            urls = []
            for href in parser.hrefs:
                url = urljoin(INDEX_URL, href)
                parsed = urlparse(url)
                if (parsed.scheme == "https" and parsed.netloc.casefold() == "www.miteco.gob.es"
                    and url.startswith(PDF_PREFIX) and re.search(r"ERHIN_Ebro_ASTER_\d+\.pdf$", url, re.I)):
                    urls.append(url)
            candidate_urls = list(dict.fromkeys(urls))[:max_reports]
            urls = [url for url in candidate_urls if robots.can_fetch(USER_AGENT, url)]
            robots_blocked = len(candidate_urls) - len(urls)
            if not urls:
                return {"status":"ROBOTS_DISALLOW" if robots_blocked else "UNAVAILABLE",
                        "source_id":"MITECO_ERHIN_EBRO_BHS_2025_2026","reports":[],
                        "robots_blocked_reports":robots_blocked,
                        "notice":"No permitted official Ebro ASTER PDF links were available in this query."}
            semaphore = asyncio.Semaphore(2)
            async def process(url: str) -> dict:
                async with semaphore:
                    try:
                        response = await client.get(url)
                        response.raise_for_status()
                        parsed = parse_miteco_erhin_ebro_pdf(response.content)
                        return {"pdf_url":url,**parsed}
                    except Exception as exc:
                        return {"pdf_url":url,"status":"UNPARSED","basin_summaries":[],
                                "error_code":type(exc).__name__}
            reports = await asyncio.gather(*(process(url) for url in urls))
        parsed_count = sum(report.get("status") == "PARSED" for report in reports)
        result = {
            "status":"AVAILABLE" if parsed_count == len(reports) and robots_blocked == 0 else "PARTIAL" if parsed_count or robots_blocked else "UNAVAILABLE",
            "source_id":"MITECO_ERHIN_EBRO_BHS_2025_2026",
            "source_owner":"Ministerio para la Transición Ecológica y el Reto Demográfico / Confederación Hidrográfica del Ebro",
            "archive_url":INDEX_URL,
            "reports_found":len(candidate_urls),
            "robots_blocked_reports":robots_blocked,
            "reports_processed":len(reports),
            "reports_parsed":parsed_count,
            "reports":reports,
            "license_status":"PUBLIC_ACCESS_CONFIRMED_DOCUMENT_REUSE_TERMS_TO_VALIDATE",
            "commercial_use_permitted":False,
            "notice":"Historical 2025-2026 Ebro reports. VAFN, snow-covered area and equivalent water height are basin-scale ASTER model outputs, provisional and subject to review; not piste-level measurements.",
            "served_from_cache":False,
        }
        if parsed_count:
            _cache[max_reports] = (time.monotonic()+CACHE_TTL,copy.deepcopy(result))
        return result


def _miteco_year_pages(html: str, page_url: str) -> list[dict]:
    parser = _PdfLinks()
    parser.feed(html)
    pages = []
    for href in parser.hrefs:
        url = urljoin(page_url, href)
        parsed = urlparse(url)
        match = re.search(
            r"erhin-informes-evolucion-recursos-nivales-(\d{4})-(\d{4})\.html$",
            parsed.path,
            re.IGNORECASE,
        )
        if parsed.scheme == "https" and parsed.netloc.casefold() == "www.miteco.gob.es" and match:
            pages.append({
                "url": url,
                "hydrological_year": f"{match.group(1)}-{match.group(2)}",
                "start_year": int(match.group(1)),
            })
    unique = {item["url"]: item for item in pages}
    return sorted(unique.values(), key=lambda item: item["start_year"], reverse=True)


def _miteco_archive_links(html: str, page_url: str, hydrological_year: str) -> list[dict]:
    parser = _PdfLinks()
    parser.feed(html)
    archives = []
    for href in parser.hrefs:
        url = urljoin(page_url, href)
        parsed = urlparse(url)
        path = parsed.path.casefold()
        suffix = ".zip" if path.endswith(".zip") else ".pdf" if path.endswith(".pdf") else None
        if (
            parsed.scheme == "https"
            and parsed.netloc.casefold() == "www.miteco.gob.es"
            and suffix
            and ("/content/dam/miteco/" in path or "informesnivales" in path)
        ):
            archives.append({
                "archive_url": url,
                "archive_type": suffix[1:].upper(),
                "hydrological_year": hydrological_year,
                "year_page_url": page_url,
                "file_name": PurePosixPath(parsed.path).name,
            })
    unique = {item["archive_url"]: item for item in archives}
    return list(unique.values())


def _parse_miteco_pdf_member(pdf_bytes: bytes, archive: dict, member_name: str | None = None) -> dict:
    parsed = parse_miteco_erhin_ebro_pdf(pdf_bytes)
    parsed.update({
        "hydrological_year": archive["hydrological_year"],
        "year_page_url": archive["year_page_url"],
        "archive_url": archive["archive_url"],
        "archive_file_name": archive["file_name"],
    })
    if member_name:
        parsed["pdf_member"] = member_name
    else:
        parsed["pdf_url"] = archive["archive_url"]
    return parsed


def parse_miteco_erhin_zip(zip_bytes: bytes, archive: dict) -> list[dict]:
    if not zip_bytes or len(zip_bytes) > MAX_ARCHIVE_BYTES:
        raise ValueError("invalid_or_oversized_miteco_erhin_zip")
    reports = []
    with zipfile.ZipFile(BytesIO(zip_bytes)) as zipped:
        entries = zipped.infolist()
        if len(entries) > MAX_ZIP_ENTRIES:
            raise ValueError("miteco_erhin_zip_entry_limit_exceeded")
        pdf_entries = [
            entry for entry in entries
            if not entry.is_dir()
            and entry.filename.casefold().endswith(".pdf")
            and entry.file_size > 0
            and entry.file_size <= MAX_PDF_BYTES
            and not PurePosixPath(entry.filename).is_absolute()
            and ".." not in PurePosixPath(entry.filename).parts
            and (entry.compress_size == 0 or entry.file_size / entry.compress_size <= 200)
        ]
        for entry in pdf_entries:
            try:
                payload = zipped.read(entry)
                reports.append(_parse_miteco_pdf_member(payload, archive, entry.filename))
            except Exception as exc:
                reports.append({
                    "status": "UNPARSED",
                    "hydrological_year": archive["hydrological_year"],
                    "year_page_url": archive["year_page_url"],
                    "archive_url": archive["archive_url"],
                    "archive_file_name": archive["file_name"],
                    "pdf_member": entry.filename,
                    "basin_summaries": [],
                    "error_code": type(exc).__name__,
                })
    if not reports:
        reports.append({
            "status": "UNPARSED",
            "hydrological_year": archive["hydrological_year"],
            "year_page_url": archive["year_page_url"],
            "archive_url": archive["archive_url"],
            "archive_file_name": archive["file_name"],
            "basin_summaries": [],
            "error_code": "NO_SAFE_PDF_MEMBERS",
        })
    return reports


async def fetch_miteco_erhin_historical_archive(
    *, max_year_pages: int = 8, max_archives: int = 60, force_refresh: bool = False
) -> dict:
    """Discover and parse all public MITECO/ERHIN seasonal archives from 2018-19 onward."""
    if not isinstance(max_year_pages, int) or not 1 <= max_year_pages <= 10:
        raise ValueError("max_year_pages must be between 1 and 10")
    if not isinstance(max_archives, int) or not 1 <= max_archives <= MAX_ARCHIVE_COUNT:
        raise ValueError("max_archives must be between 1 and 80")
    cache_key = (max_year_pages, max_archives)
    now = time.monotonic()
    cached = _history_cache.get(cache_key)
    if not force_refresh and cached and now < cached[0]:
        result = copy.deepcopy(cached[1])
        result["served_from_cache"] = True
        return result

    async with _lock:
        now = time.monotonic()
        cached = _history_cache.get(cache_key)
        if not force_refresh and cached and now < cached[0]:
            result = copy.deepcopy(cached[1])
            result["served_from_cache"] = True
            return result

        async with httpx.AsyncClient(
            timeout=TIMEOUT, follow_redirects=True, headers={"User-Agent": USER_AGENT}
        ) as client:
            try:
                robots_response = await client.get(ROBOTS_URL)
                robots_response.raise_for_status()
                robots = RobotFileParser()
                robots.parse(robots_response.text.splitlines())
                if not robots.can_fetch(USER_AGENT, HISTORICAL_INDEX_URL):
                    return {
                        "status": "ROBOTS_DISALLOW",
                        "source_id": "MITECO_ERHIN_HISTORICAL_REPORT_ARCHIVE_2018_2026",
                        "reports": [],
                        "notice": "robots.txt disallows the MITECO historical index; no content was fetched.",
                    }
            except httpx.HTTPError:
                return {
                    "status": "ROBOTS_UNVERIFIED",
                    "source_id": "MITECO_ERHIN_HISTORICAL_REPORT_ARCHIVE_2018_2026",
                    "reports": [],
                    "notice": "MITECO robots.txt could not be verified; no archive content was fetched.",
                }

            try:
                response = await client.get(HISTORICAL_INDEX_URL)
                response.raise_for_status()
                if len(response.content) > MAX_INDEX_BYTES:
                    raise ValueError("miteco_erhin_historical_index_oversized")
            except (httpx.HTTPError, ValueError):
                return {
                    "status": "UNAVAILABLE",
                    "source_id": "MITECO_ERHIN_HISTORICAL_REPORT_ARCHIVE_2018_2026",
                    "reports": [],
                    "notice": "The official MITECO historical archive index could not be retrieved.",
                }

            year_pages = _miteco_year_pages(response.text, HISTORICAL_INDEX_URL)[:max_year_pages]
            if not year_pages:
                return {
                    "status": "UNAVAILABLE",
                    "source_id": "MITECO_ERHIN_HISTORICAL_REPORT_ARCHIVE_2018_2026",
                    "reports": [],
                    "notice": "No seasonal ERHIN report pages were discovered in the official index.",
                }

            semaphore = asyncio.Semaphore(2)

            async def fetch_year_page(page: dict) -> dict:
                if not robots.can_fetch(USER_AGENT, page["url"]):
                    return {**page, "status": "ROBOTS_DISALLOW", "archives": []}
                async with semaphore:
                    try:
                        page_response = await client.get(page["url"])
                        page_response.raise_for_status()
                        if len(page_response.content) > MAX_INDEX_BYTES:
                            raise ValueError("miteco_erhin_year_page_oversized")
                        return {
                            **page,
                            "status": "AVAILABLE",
                            "archives": _miteco_archive_links(
                                page_response.text, page["url"], page["hydrological_year"]
                            ),
                        }
                    except Exception as exc:
                        return {**page, "status": "UNAVAILABLE", "archives": [], "error_code": type(exc).__name__}

            page_results = await asyncio.gather(*(fetch_year_page(page) for page in year_pages))
            archives = []
            for page in page_results:
                archives.extend(page.get("archives", []))
            unique_archives = {item["archive_url"]: item for item in archives}
            archive_candidates = list(unique_archives.values())[:max_archives]
            permitted_archives = [
                item for item in archive_candidates
                if robots.can_fetch(USER_AGENT, item["archive_url"])
            ]
            robots_blocked = len(archive_candidates) - len(permitted_archives)

            async def process_archive(archive: dict) -> list[dict]:
                async with semaphore:
                    try:
                        archive_response = await client.get(archive["archive_url"])
                        archive_response.raise_for_status()
                        payload = archive_response.content
                        if len(payload) > MAX_ARCHIVE_BYTES:
                            raise ValueError("miteco_erhin_archive_oversized")
                        archive_sha256 = hashlib.sha256(payload).hexdigest()
                        if archive["archive_type"] == "ZIP":
                            parsed_reports = parse_miteco_erhin_zip(payload, archive)
                            for item in parsed_reports:
                                item["archive_sha256"] = archive_sha256
                            return parsed_reports
                        parsed_report = _parse_miteco_pdf_member(payload, archive)
                        parsed_report["archive_sha256"] = archive_sha256
                        return [parsed_report]
                    except Exception as exc:
                        return [{
                            "status": "UNPARSED",
                            "hydrological_year": archive["hydrological_year"],
                            "year_page_url": archive["year_page_url"],
                            "archive_url": archive["archive_url"],
                            "archive_file_name": archive["file_name"],
                            "basin_summaries": [],
                            "error_code": type(exc).__name__,
                        }]

            nested_reports = await asyncio.gather(
                *(process_archive(archive) for archive in permitted_archives)
            )
            reports = [report for group in nested_reports for report in group]

        parsed_count = sum(report.get("status") == "PARSED" for report in reports)
        review_count = sum(report.get("status") == "REVIEW_REQUIRED" for report in reports)
        unparsed_count = sum(report.get("status") == "UNPARSED" for report in reports)
        year_page_issues = sum(page.get("status") != "AVAILABLE" for page in page_results)
        status = (
            "AVAILABLE"
            if parsed_count and not review_count and not unparsed_count and not robots_blocked and not year_page_issues
            else "PARTIAL"
            if parsed_count
            else "ROBOTS_DISALLOW"
            if robots_blocked or any(page.get("status") == "ROBOTS_DISALLOW" for page in page_results)
            else "UNAVAILABLE"
        )
        result = {
            "status": status,
            "source_id": "MITECO_ERHIN_HISTORICAL_REPORT_ARCHIVE_2018_2026",
            "source_owner": "Ministerio para la Transición Ecológica y el Reto Demográfico / Confederaciones Hidrográficas",
            "historical_index_url": HISTORICAL_INDEX_URL,
            "year_pages_scanned": len(page_results),
            "year_pages_with_issues": year_page_issues,
            "year_pages_robots_blocked": sum(page.get("status") == "ROBOTS_DISALLOW" for page in page_results),
            "years_discovered": [page["hydrological_year"] for page in year_pages],
            "year_pages_unavailable": [
                {"year": page["hydrological_year"], "error_code": page.get("error_code")}
                for page in page_results if page.get("status") == "UNAVAILABLE"
            ],
            "archives_found": len(unique_archives),
            "archives_processed": len(permitted_archives),
            "robots_blocked_archives": robots_blocked,
            "reports_parsed": parsed_count,
            "reports_review_required": review_count,
            "reports_unparsed": unparsed_count,
            "reports": reports,
            "license_status": "PUBLIC_ACCESS_CONFIRMED_DOCUMENT_REUSE_TERMS_TO_VALIDATE",
            "commercial_use_permitted": False,
            "notice": (
                "Public seasonal ERHIN archive, 2018-19 onward. Extracted VAFN and snow-covered area "
                "remain provisional basin-scale ASTER model outputs; they are not piste-level measurements. "
                "Scanned or structurally different reports remain REVIEW_REQUIRED/UNPARSED and are not imputed."
            ),
            "served_from_cache": False,
        }
        if reports:
            _history_cache[cache_key] = (time.monotonic() + CACHE_TTL, copy.deepcopy(result))
        return result
