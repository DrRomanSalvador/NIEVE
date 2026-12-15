#!/usr/bin/env python3
"""Generate the eight-slide deck and one-page pilot PDF from Markdown."""
from __future__ import annotations

import argparse
import hashlib
import re
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import (BaseDocTemplate, Frame, PageTemplate, Paragraph,
                                Image as ReportLabImage, PageBreak, SimpleDocTemplate)


ROOT = Path(__file__).resolve().parents[1]
DECK_MD = ROOT / "docs" / "SALES_DECK_8_SLIDES.md"
ONE_PAGER_MD = ROOT / "docs" / "ONE_PAGER_STATION_PILOT.md"
GUIDE_MD = ROOT / "docs" / "GUIA_USUARIO_ES.md"


def plain(text: str) -> str:
    text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
    text = re.sub(r"\x60([^\x60]+)\x60", r"\1", text)
    text = re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", text)
    return text.strip()


def parse_sections(path: Path) -> list[tuple[str, list[str]]]:
    sections: list[tuple[str, list[str]]] = []
    current_title = None
    current_lines: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("# "):
            continue
        if line.startswith("## "):
            if current_title is not None:
                sections.append((current_title, current_lines))
            current_title = line[3:].strip()
            current_lines = []
        elif current_title is not None and line.strip():
            current_lines.append(line.strip())
    if current_title is not None:
        sections.append((current_title, current_lines))
    return sections


def build_deck(output: Path) -> None:
    sections = parse_sections(DECK_MD)
    if len(sections) != 8:
        raise ValueError(f"Expected exactly 8 slide sections, found {len(sections)}")
    presentation = Presentation()
    presentation.slide_width = Inches(13.333)
    presentation.slide_height = Inches(7.5)
    for index, (heading, lines) in enumerate(sections, start=1):
        slide = presentation.slides.add_slide(presentation.slide_layouts[6])
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = RGBColor(9, 23, 34)
        title_box = slide.shapes.add_textbox(Inches(0.7), Inches(0.45), Inches(11.9), Inches(0.8))
        title_frame = title_box.text_frame
        title_frame.clear()
        title_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
        title_paragraph = title_frame.paragraphs[0]
        title_paragraph.text = f"{index:02d}  {plain(heading)}"
        title_paragraph.font.name = "Aptos Display"
        title_paragraph.font.size = Pt(27)
        title_paragraph.font.bold = True
        title_paragraph.font.color.rgb = RGBColor(210, 239, 249)

        body_box = slide.shapes.add_textbox(Inches(0.9), Inches(1.55), Inches(11.5), Inches(5.15))
        body_frame = body_box.text_frame
        body_frame.clear()
        body_frame.word_wrap = True
        first = True
        for line in lines:
            bullet = line.startswith("- ")
            text = plain(line[2:] if bullet else line)
            paragraph = body_frame.paragraphs[0] if first else body_frame.add_paragraph()
            first = False
            paragraph.text = ("•  " if bullet else "") + text
            paragraph.font.name = "Aptos"
            paragraph.font.size = Pt(16 if bullet else 14)
            paragraph.font.color.rgb = RGBColor(236, 242, 245)
            paragraph.space_after = Pt(10)
        footer = slide.shapes.add_textbox(Inches(0.75), Inches(7.05), Inches(11.8), Inches(0.2))
        footer_paragraph = footer.text_frame.paragraphs[0]
        footer_paragraph.text = "NivoFusion-Pyrenees · Prototipo experimental · 13 diciembre 2026"
        footer_paragraph.alignment = PP_ALIGN.RIGHT
        footer_paragraph.font.size = Pt(8)
        footer_paragraph.font.color.rgb = RGBColor(153, 177, 190)
    presentation.save(output)


class OnePageDoc(BaseDocTemplate):
    def __init__(self, filename: str):
        super().__init__(filename, pagesize=A4, leftMargin=13*mm, rightMargin=13*mm,
                         topMargin=11*mm, bottomMargin=10*mm)
        self.page_count = 0
        frame = Frame(self.leftMargin, self.bottomMargin, self.width, self.height, id="normal")
        self.addPageTemplates([PageTemplate(id="onepage", frames=[frame])])

    def afterPage(self):
        self.page_count += 1


def build_one_pager(output: Path) -> None:
    styles = getSampleStyleSheet()
    title = ParagraphStyle("PilotTitle", parent=styles["Title"], fontName="Helvetica-Bold",
                           fontSize=13, leading=14, alignment=TA_LEFT, textColor=colors.HexColor("#153449"),
                           spaceAfter=5)
    heading = ParagraphStyle("PilotHeading", parent=styles["Heading2"], fontName="Helvetica-Bold",
                             fontSize=8.4, leading=9.2, textColor=colors.HexColor("#24536A"),
                             spaceBefore=4, spaceAfter=2)
    body = ParagraphStyle("PilotBody", parent=styles["BodyText"], fontName="Helvetica",
                          fontSize=7.1, leading=8.2, textColor=colors.HexColor("#202B33"),
                          spaceAfter=2)
    bullet = ParagraphStyle("PilotBullet", parent=body, leftIndent=9, firstLineIndent=-6, spaceAfter=1.5)
    story = []
    for line in ONE_PAGER_MD.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        if line.startswith("# "):
            story.append(Paragraph(plain(line[2:]), title))
        elif line.startswith("## "):
            story.append(Paragraph(plain(line[3:]), heading))
        elif line.startswith("- "):
            story.append(Paragraph("• " + plain(line[2:]), bullet))
        else:
            story.append(Paragraph(plain(line), body))
    doc = OnePageDoc(str(output))
    doc.build(story)
    if doc.page_count != 1:
        raise ValueError(f"One-pager must fit on one page; generated {doc.page_count} pages")



def build_user_guide(output: Path, screenshots_dir: Path, require_screenshots: bool) -> None:
    styles = getSampleStyleSheet()
    title = ParagraphStyle("GuideTitle", parent=styles["Title"], fontName="Helvetica-Bold",
                           fontSize=20, leading=24, textColor=colors.HexColor("#153449"),
                           spaceAfter=8)
    heading = ParagraphStyle("GuideHeading", parent=styles["Heading2"], fontName="Helvetica-Bold",
                             fontSize=12, leading=15, textColor=colors.HexColor("#24536A"),
                             spaceBefore=8, spaceAfter=4)
    body = ParagraphStyle("GuideBody", parent=styles["BodyText"], fontName="Helvetica",
                          fontSize=9, leading=13, textColor=colors.HexColor("#202B33"),
                          spaceAfter=5)
    bullet = ParagraphStyle("GuideBullet", parent=body, leftIndent=12, firstLineIndent=-7,
                            spaceAfter=3)
    caption = ParagraphStyle("GuideCaption", parent=body, fontSize=8, leading=10,
                             textColor=colors.HexColor("#53636D"), spaceAfter=7)
    screenshots = [
        ("Vista principal — revisión de hoy", "what-to-review-today-after.png",
         "Captura Playwright de CI; fixture sintético para comprobar la interfaz, no datos reales de estación."),
        ("Detalle de pista — factores y procedencia", "why-this-piste-after.png",
         "Captura Playwright de CI; las cifras pertenecen al fixture de prueba."),
        ("Sector en móvil", "sector-22-mobile-after.png",
         "Captura Playwright de CI para comprobar el ajuste del catálogo en un viewport móvil.")
    ]
    available = [(label, screenshots_dir / filename, note)
                 for label, filename, note in screenshots
                 if (screenshots_dir / filename).is_file()]
    if require_screenshots and len(available) != len(screenshots):
        missing = [filename for _, filename, _ in screenshots
                   if not (screenshots_dir / filename).is_file()]
        raise FileNotFoundError("Required Playwright screenshots missing: " + ", ".join(missing))

    story = [Paragraph("NIEVE — Guía de usuario", title),
             Paragraph("MVP de evaluación en modo sombra · Ámbito Formigal", body)]
    for section_title, lines in parse_sections(GUIDE_MD):
        story.append(Paragraph(plain(section_title), heading))
        for line in lines:
            if line.startswith("- "):
                story.append(Paragraph("• " + plain(line[2:]), bullet))
            else:
                story.append(Paragraph(plain(line), body))
    if available:
        story.append(PageBreak())
        story.append(Paragraph("Pantallas de referencia", heading))
        story.append(Paragraph(
            "Capturas generadas en CI con Playwright. Son fixtures deterministas, no evidencia meteorológica ni nivológica real.",
            body
        ))
        for label, path, note in available:
            width, height = ImageReader(str(path)).getSize()
            scale = min((170 * mm) / width, (112 * mm) / height)
            story.append(Paragraph(plain(label), heading))
            story.append(ReportLabImage(str(path), width=width * scale, height=height * scale))
            story.append(Paragraph(plain(note), caption))
    doc = SimpleDocTemplate(str(output), pagesize=A4, leftMargin=18*mm, rightMargin=18*mm,
                            topMargin=16*mm, bottomMargin=16*mm, title="NIEVE — Guía de usuario")
    doc.build(story)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=ROOT / "release")
    parser.add_argument("--screenshots-dir", type=Path, default=ROOT / "artifacts" / "s9j" / "chromium-mobile")
    parser.add_argument("--require-screenshots", action="store_true")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    deck = args.output_dir / "NivoFusion-Pyrenees_Sales_Deck_8_Slides.pptx"
    pdf = args.output_dir / "NivoFusion-Pyrenees_One_Pager.pdf"
    guide = args.output_dir / "NivoFusion-Pyrenees_Guia_Usuario_ES.pdf"
    build_deck(deck)
    build_one_pager(pdf)
    build_user_guide(guide, args.screenshots_dir, args.require_screenshots)
    manifest = args.output_dir / "BUILD_MANIFEST.txt"
    manifest.write_text(
        "\n".join(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}"
                  for path in (deck, pdf, guide)) + "\n",
        encoding="utf-8",
    )
    print("slides=8")
    print("one_pager_pages=1")
    print(f"deck={deck}")
    print(f"pdf={pdf}")
    print(f"guide={guide}")
    print(f"manifest={manifest}")


if __name__ == "__main__":
    main()
