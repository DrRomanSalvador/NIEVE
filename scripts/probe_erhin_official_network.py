#!/usr/bin/env python3
"""Live probe of the official MITECO ERHIN point-network downloads.

Downloads only to a temporary directory. It does not modify production or
commit source data. The output reports the actual schema, CRS and feature
counts so the registry is not inferred from old secondary catalogues.
"""
from __future__ import annotations

import asyncio
import hashlib
import io
import json
import tempfile
import zipfile
from pathlib import Path
from typing import Any

import httpx
import shapefile

DATASETS = {
    "erhin_poles": "https://gis.miteco.gob.es/descargas/app/DescargaFichero?f=pertigas_peninsula_etrs89.zip",
    "erhin_telenivometers": "https://gis.miteco.gob.es/descargas/app/DescargaFichero?f=telenivometros_etrs89.zip",
}


def _json_value(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


async def _probe_dataset(client: httpx.AsyncClient, name: str, url: str) -> dict[str, Any]:
    response = await client.get(url)
    response.raise_for_status()
    payload = response.content
    digest = hashlib.sha256(payload).hexdigest()
    archive_bytes = io.BytesIO(payload)
    if not zipfile.is_zipfile(archive_bytes):
        return {
            "dataset": name,
            "status": "HTTP_RESPONSE_NOT_ZIP",
            "source_url": url,
            "final_url": str(response.url),
            "http_status": response.status_code,
            "content_type": response.headers.get("content-type"),
            "response_bytes": len(payload),
            "response_prefix": payload[:5000].decode("utf-8", errors="replace"),
            "response_sha256": digest,
        }
    archive_bytes.seek(0)

    with tempfile.TemporaryDirectory(prefix=f"erhin-{name}-") as directory:
        root = Path(directory)
        with zipfile.ZipFile(archive_bytes) as archive:
            members = archive.namelist()
            for member in archive.infolist():
                target = (root / member.filename).resolve()
                if root.resolve() not in target.parents and target != root.resolve():
                    raise RuntimeError(f"{name}: unsafe_zip_member")
                archive.extract(member, root)
        shapefiles = list(root.rglob("*.shp"))
        if len(shapefiles) != 1:
            raise RuntimeError(f"{name}: expected_one_shapefile found={len(shapefiles)} members={members}")
        shp_path = shapefiles[0]
        prj_path = shp_path.with_suffix(".prj")
        crs_wkt = prj_path.read_text(encoding="utf-8", errors="replace") if prj_path.exists() else None
        cpg_path = shp_path.with_suffix(".cpg")
        encoding = cpg_path.read_text(encoding="ascii", errors="ignore").strip() if cpg_path.exists() else "latin1"
        reader = shapefile.Reader(str(shp_path), encoding=encoding)
        field_names = [field[0] for field in reader.fields[1:]]
        features = []
        for record, shape in zip(reader.records(), reader.shapes()):
            properties = {
                field_names[index]: _json_value(record[index])
                for index in range(min(len(field_names), len(record)))
            }
            coordinates = list(shape.points[0]) if shape.points else None
            features.append({
                "properties": properties,
                "coordinates": coordinates,
                "bbox": list(shape.bbox) if getattr(shape, "bbox", None) else None,
            })
        return {
            "dataset": name,
            "source_url": url,
            "http_status": response.status_code,
            "archive_bytes": len(payload),
            "archive_sha256": digest,
            "archive_members": members,
            "shapefile": shp_path.name,
            "geometry_type": reader.shapeTypeName,
            "feature_count": len(features),
            "field_names": field_names,
            "crs_wkt": crs_wkt,
            "features": features,
        }


async def main() -> None:
    async with httpx.AsyncClient(
        follow_redirects=True,
        timeout=httpx.Timeout(90.0),
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; NIEVE-ERHIN-source-probe/1.0)",
            "Accept": "application/zip,application/octet-stream,*/*",
            "Referer": "https://www.miteco.gob.es/es/cartografia-y-sig/ide/descargas/agua/programa-erhin.html",
        },
    ) as client:
        results = []
        for name, url in DATASETS.items():
            results.append(await _probe_dataset(client, name, url))
    print(json.dumps({
        "probe_status": "MITECO_ERHIN_NETWORK_DOWNLOADS_VERIFIED",
        "source_attribution": "© Ministerio para la Transición Ecológica y el Reto Demográfico",
        "datasets": results,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
