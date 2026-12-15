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
from zipfile import BadZipFile, ZipFile
from urllib.parse import urljoin, urlparse, unquote

import httpx
from pypdf import PdfReader

INDEX_URL = "https://www.miteco.gob.es/es/agua/temas/evaluacion-de-los-recursos-hidricos/erhin/datos-interes/erhin-informes-evolucion-recursos-nivales-2025-2026.html"
ARCHIVE_PREFIX = "https://www.miteco.gob.es/content/dam/miteco/es/agua/temas/evaluacion-de-los-recursos-hidricos/ERHIN/datos-interes/informes-2025-2026/"
TIMEOUT = httpx.Timeout(18.0, connect=6.0)
MAX_INDEX_BYTES = 2 * 1024 * 1024
MAX_PDF_BYTES = 18 * 1024 * 1024
MAX_ARCHIVE_BYTES = 32 * 1024 * 1024
MAX_ARCHIVE_ENTRIES = 100
MAX_TOTAL_UNCOMPRESSED_BYTES = 80 * 1024 * 1024
MAX_REPORTS = 30
CACHE_TTL = 86400
_cache: dict[int, tuple[float, dict]] = {}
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


def parse_miteco_erhin_ebro_zip(zip_bytes: bytes, *, archive_url: str) -> dict:
    """Parse bounded PDF members from one public MITECO weekly ZIP archive in memory."""
    if not zip_bytes or len(zip_bytes) > MAX_ARCHIVE_BYTES or not zip_bytes.startswith(b"PK"):
        raise ValueError("invalid_or_oversized_miteco_erhin_zip")
    try:
        archive = ZipFile(BytesIO(zip_bytes))
    except BadZipFile as exc:
        raise ValueError("invalid_miteco_erhin_zip") from exc
    with archive:
        members = archive.infolist()
        if len(members) > MAX_ARCHIVE_ENTRIES:
            raise ValueError("miteco_erhin_zip_entry_limit_exceeded")
        pdf_members = [
            item for item in members
            if not item.is_dir() and item.filename.casefold().endswith(".pdf")
        ]
        if not pdf_members:
            return {
                "status": "NO_PDF_MEMBERS",
                "archive_url": archive_url,
                "archive_sha256": hashlib.sha256(zip_bytes).hexdigest(),
                "pdf_members_found": 0,
                "reports": [],
            }
        total_uncompressed = 0
        reports = []
        for member in pdf_members:
            parts = member.filename.replace("\\", "/").split("/")
            if member.filename.startswith("/") or ".." in parts:
                raise ValueError("unsafe_miteco_erhin_zip_member_path")
            if member.flag_bits & 0x1:
                reports.append({
                    "status": "UNPARSED",
                    "archive_member": member.filename,
                    "error_code": "encrypted_pdf_member",
                    "basin_summaries": [],
                })
                continue
            total_uncompressed += member.file_size
            if member.file_size > MAX_PDF_BYTES or total_uncompressed > MAX_TOTAL_UNCOMPRESSED_BYTES:
                raise ValueError("miteco_erhin_zip_uncompressed_size_limit_exceeded")
            if member.compress_size and member.file_size / member.compress_size > 100:
                raise ValueError("miteco_erhin_zip_compression_ratio_limit_exceeded")
            try:
                parsed = parse_miteco_erhin_ebro_pdf(archive.read(member))
                reports.append({
                    "archive_url": archive_url,
                    "archive_member": member.filename,
                    **parsed,
                })
            except Exception as exc:
                reports.append({
                    "status": "UNPARSED",
                    "archive_url": archive_url,
                    "archive_member": member.filename,
                    "error_code": type(exc).__name__,
                    "basin_summaries": [],
                })
    parsed_count = sum(item.get("status") == "PARSED" for item in reports)
    return {
        "status": "PARSED" if parsed_count == len(reports) else "PARTIAL" if parsed_count else "REVIEW_REQUIRED",
        "archive_url": archive_url,
        "archive_sha256": hashlib.sha256(zip_bytes).hexdigest(),
        "pdf_members_found": len(pdf_members),
        "pdf_members_processed": len(reports),
        "reports_parsed": parsed_count,
        "reports": reports,
    }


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
                                     headers={"User-Agent":"NivoFusion-Pyrenees/0.6.1 (public MITECO ERHIN reports)"}) as client:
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
                archive_name = unquote(parsed.path.rsplit("/", 1)[-1])
                if (parsed.scheme == "https" and parsed.netloc.casefold() == "www.miteco.gob.es"
                    and url.startswith(ARCHIVE_PREFIX)
                    and re.fullmatch(r"Informes nivales \d{8}\.zip", archive_name, re.I)):
                    urls.append(url)
            urls = list(dict.fromkeys(urls))[:max_reports]
            if not urls:
                return {"status":"UNAVAILABLE","source_id":"MITECO_ERHIN_EBRO_BHS_2025_2026",
                        "reports":[],"notice":"No official MITECO weekly ZIP archives were found in the index."}
            semaphore = asyncio.Semaphore(2)
            async def process(url: str) -> dict:
                async with semaphore:
                    try:
                        response = await client.get(url)
                        response.raise_for_status()
                        if len(response.content) > MAX_ARCHIVE_BYTES:
                            raise ValueError("miteco_erhin_archive_oversized")
                        return parse_miteco_erhin_ebro_zip(response.content, archive_url=url)
                    except Exception as exc:
                        return {"archive_url":url,"status":"UNPARSED","reports":[],
                                "error_code":type(exc).__name__}
            archives = await asyncio.gather(*(process(url) for url in urls))
        reports = [item for archive in archives for item in archive.get("reports", [])]
        parsed_count = sum(report.get("status") == "PARSED" for report in reports)
        all_archives_parsed = len(archives) == len(urls) and all(item.get("status") == "PARSED" for item in archives)
        result = {
            "status":"AVAILABLE" if parsed_count and parsed_count == len(reports) and all_archives_parsed else "PARTIAL" if parsed_count else "UNAVAILABLE",
            "source_id":"MITECO_ERHIN_EBRO_BHS_2025_2026",
            "source_owner":"Ministerio para la Transición Ecológica y el Reto Demográfico / Confederación Hidrográfica del Ebro",
            "archive_url":INDEX_URL,
            "archives_found":len(urls),
            "archives_processed":len(archives),
            "pdf_members_found":sum(item.get("pdf_members_found", 0) for item in archives),
            "reports_found":sum(item.get("pdf_members_found", 0) for item in archives),
            "reports_processed":len(reports),
            "reports_parsed":parsed_count,
            "archives":archives,
            "reports":reports,
            "license_status":"PUBLIC_ACCESS_CONFIRMED_DOCUMENT_REUSE_TERMS_TO_VALIDATE",
            "commercial_use_permitted":False,
            "notice":"Historical 2025-2026 Ebro reports. VAFN, snow-covered area and equivalent water height are basin-scale ASTER model outputs, provisional and subject to review; not piste-level measurements.",
            "served_from_cache":False,
        }
        if parsed_count:
            _cache[max_reports] = (time.monotonic()+CACHE_TTL,copy.deepcopy(result))
        return result
