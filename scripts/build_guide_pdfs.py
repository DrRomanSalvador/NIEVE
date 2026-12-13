#!/usr/bin/env python3
"""Build language-specific NIEVE guide PDFs and a traceable partial release bundle."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import sys
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, ListFlowable, ListItem,
    Preformatted, PageBreak,
)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "release"
LANGS = ("es", "en", "fr")


def inline_markup(text: str) -> str:
    value = escape(text)
    value = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", value)
    value = re.sub(r"`([^`]+)`", r'<font name="Courier">\1</font>', value)
    return value


def render_markdown(md: str, output: Path, lang: str) -> None:
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="GuideTitle", parent=styles["Title"], fontSize=20, leading=24, textColor=colors.HexColor("#17364a"), alignment=TA_CENTER, spaceAfter=12))
    styles.add(ParagraphStyle(name="GuideH1", parent=styles["Heading1"], fontSize=16, leading=19, textColor=colors.HexColor("#17364a"), spaceBefore=10, spaceAfter=7))
    styles.add(ParagraphStyle(name="GuideH2", parent=styles["Heading2"], fontSize=12, leading=15, textColor=colors.HexColor("#24536b"), spaceBefore=9, spaceAfter=5))
    styles.add(ParagraphStyle(name="GuideBody", parent=styles["BodyText"], fontSize=8.5, leading=12, spaceAfter=5))
    styles.add(ParagraphStyle(name="GuideSmall", parent=styles["BodyText"], fontSize=7, leading=9, textColor=colors.HexColor("#52636d")))
    story = []
    bullet_buffer = []
    number_buffer = []

    def flush_lists():
        nonlocal bullet_buffer, number_buffer
        if bullet_buffer:
            story.append(ListFlowable([ListItem(Paragraph(inline_markup(x), styles["GuideBody"])) for x in bullet_buffer], bulletType="bullet", leftIndent=14))
            bullet_buffer = []
        if number_buffer:
            story.append(ListFlowable([ListItem(Paragraph(inline_markup(x), styles["GuideBody"])) for x in number_buffer], bulletType="1", leftIndent=18))
            number_buffer = []

    for raw in md.splitlines():
        line = raw.strip()
        if not line:
            flush_lists()
            continue
        if line.startswith("- "):
            if number_buffer: flush_lists()
            bullet_buffer.append(line[2:])
            continue
        match = re.match(r"^\d+\.\s+(.*)$", line)
        if match:
            if bullet_buffer: flush_lists()
            number_buffer.append(match.group(1))
            continue
        flush_lists()
        if line.startswith("# "):
            story.append(Paragraph(inline_markup(line[2:]), styles["GuideTitle"]))
        elif line.startswith("## "):
            story.append(Paragraph(inline_markup(line[3:]), styles["GuideH1"]))
        elif line.startswith("### "):
            story.append(Paragraph(inline_markup(line[4:]), styles["GuideH2"]))
        elif line.startswith("**") and line.endswith("**"):
            story.append(Paragraph(inline_markup(line), styles["GuideSmall"]))
        else:
            story.append(Paragraph(inline_markup(line), styles["GuideBody"]))
    flush_lists()

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(colors.HexColor("#52636d"))
        canvas.drawString(18 * mm, 10 * mm, "NIEVE · DOCUMENTO EXPERIMENTAL · " + lang.upper())
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, str(doc.page))
        canvas.restoreState()

    doc = SimpleDocTemplate(str(output), pagesize=A4, rightMargin=18*mm, leftMargin=18*mm, topMargin=17*mm, bottomMargin=17*mm, title="NIEVE Guide " + lang, author="NivoFusion-Pyrenees")
    doc.build(story, onFirstPage=footer, onLaterPages=footer)


def main() -> None:
    OUT.mkdir(exist_ok=True)
    (OUT / "guide").mkdir(exist_ok=True)
    for lang in LANGS:
        source = ROOT / "docs" / "guide" / lang / "README.md"
        if not source.is_file():
            raise SystemExit(f"missing guide: {source}")
        target_dir = OUT / "guide" / lang
        target_dir.mkdir(parents=True, exist_ok=True)
        render_markdown(source.read_text(encoding="utf-8"), target_dir / f"NIEVE-Guide-{lang}.pdf", lang)

    sys.path.insert(0, str(ROOT / "backend"))
    from app.main import app
    openapi_path = OUT / "openapi.json"
    openapi_path.write_text(json.dumps(app.openapi(), ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")

    site_target = OUT / "site"
    if site_target.exists():
        shutil.rmtree(site_target)
    shutil.copytree(ROOT / "frontend" / "site", site_target)
    for name in ("index.html", "app.js", "style.css", "pwa.js", "sw.js", "manifest.webmanifest", "icon.svg"):
        source = ROOT / "frontend" / name
        if source.exists():
            shutil.copy2(source, site_target / name)

    status = """# Release status — partial build

This artifact is a documentation/site build, not a production release.
- MapLibre and local PMTiles are not packaged.
- No accepted resort geometry or sector time series is included.
- Browser screenshots and accessibility/performance reports are separate CI evidence and may be absent.
- S1b–S3 release gates must be green before tagging v0.6.2.
- No production deployment is performed by this script.
"""
    (OUT / "STATUS.md").write_text(status, encoding="utf-8")
    files = sorted(p for p in OUT.rglob("*") if p.is_file() and p.name != "MANIFEST_RELEASE.sha256")
    lines = []
    for path in files:
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        lines.append(f"{digest}  {path.relative_to(OUT).as_posix()}")
    (OUT / "MANIFEST_RELEASE.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
