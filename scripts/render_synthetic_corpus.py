"""Génère les schémas PNG et les PDF du corpus fictif."""

import csv
import re
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image as PdfImage
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

ROOT = Path(__file__).resolve().parents[1]
CORPUS_DIR = ROOT / "docs" / "synthetic_corpus"
MARKDOWN_DIR = CORPUS_DIR / "markdown"
IMAGE_DIR = CORPUS_DIR / "images"
PDF_DIR = CORPUS_DIR / "pdfs"
CORPUS_CSV = ROOT / "docs" / "corpus.csv"
DIAGRAMS = {
    "SYN-001": ("ENGINE", "#d18b00"),
    "SYN-002": ("OIL", "#b42318"),
    "SYN-003": ("BATTERY", "#b42318"),
    "SYN-004": ("BRAKE", "#b42318"),
}
DOC_ID_PATTERN = re.compile(r"<!--\s*doc_id:\s*([A-Z0-9-]+)\s*-->")
DIAGRAM_PATTERN = re.compile(r"<!--\s*diagram:\s*[a-z-]+\s*-->")
IMAGE_PATTERN = re.compile(r"!\[([^\]]*)\]\([^)]*\)")


def _draw_diagram(document_id: str, label: str, color: str) -> Path:
    """Crée un pictogramme schématique sans image de véhicule réelle."""
    IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    output = IMAGE_DIR / f"{document_id}.png"
    image = Image.new("RGB", (900, 360), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default()
    accent = color

    draw.rounded_rectangle((12, 12, 888, 348), radius=28, outline="#d0d5dd", width=4)
    draw.ellipse((300, 30, 600, 330), outline=accent, width=18)
    if label == "ENGINE":
        draw.rounded_rectangle((365, 115, 535, 235), radius=18, outline=accent, width=14)
        draw.rectangle((410, 78, 490, 115), outline=accent, width=12)
        draw.line((365, 175, 320, 175), fill=accent, width=14)
        draw.line((535, 175, 580, 175), fill=accent, width=14)
        draw.text((405, 160), "!", fill=accent, font=font)
    elif label == "OIL":
        draw.polygon(
            [(370, 140), (430, 140), (460, 110), (500, 110), (500, 145),
             (535, 165), (525, 225), (375, 225)],
            outline=accent,
            fill=None,
        )
        draw.line((400, 185, 500, 185), fill=accent, width=12)
        draw.ellipse((530, 220, 550, 250), fill=accent)
    elif label == "BATTERY":
        draw.rounded_rectangle((370, 120, 530, 225), radius=12, outline=accent, width=14)
        draw.rectangle((400, 100, 430, 120), fill=accent)
        draw.rectangle((470, 100, 500, 120), fill=accent)
        draw.line((390, 172, 430, 172), fill=accent, width=10)
        draw.line((410, 152, 410, 192), fill=accent, width=10)
        draw.line((465, 172, 505, 172), fill=accent, width=10)
    else:
        draw.arc((375, 105, 525, 255), 35, 325, fill=accent, width=16)
        draw.line((390, 120, 510, 240), fill=accent, width=12)
        draw.line((510, 120, 390, 240), fill=accent, width=12)

    bounds = draw.textbbox((0, 0), label, font=font)
    text_width = bounds[2] - bounds[0]
    draw.text(((900 - text_width) / 2, 290), label, fill="#344054", font=font)
    image.save(output, format="PNG", optimize=True)
    return output


def _styles() -> dict[str, ParagraphStyle]:
    """Prépare les styles PDF du corpus."""
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "SyntheticTitle",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=19,
            leading=24,
            textColor=colors.HexColor("#183b56"),
            alignment=TA_CENTER,
            spaceAfter=12,
        ),
        "heading": ParagraphStyle(
            "SyntheticHeading",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=13,
            leading=17,
            textColor=colors.HexColor("#183b56"),
            spaceBefore=9,
            spaceAfter=5,
        ),
        "body": ParagraphStyle(
            "SyntheticBody",
            parent=base["BodyText"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=14,
            spaceAfter=5,
        ),
        "notice": ParagraphStyle(
            "SyntheticNotice",
            parent=base["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=8,
            leading=11,
            textColor=colors.HexColor("#9a3412"),
            backColor=colors.HexColor("#fff7ed"),
            borderColor=colors.HexColor("#fed7aa"),
            borderWidth=0.5,
            borderPadding=6,
            spaceAfter=10,
        ),
    }


def _render_pdf(markdown_path: Path, document_id: str, styles: dict[str, ParagraphStyle]) -> None:
    """Transforme une source Markdown en fiche PDF lisible."""
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    output = PDF_DIR / f"{markdown_path.stem}.pdf"
    story: list[object] = [
        Paragraph("AUTO SENSE PRO — DONNÉES DE DÉMONSTRATION", styles["title"]),
        Spacer(1, 2 * mm),
    ]

    for raw_line in markdown_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("<!--"):
            continue
        image_match = IMAGE_PATTERN.fullmatch(line)
        if image_match:
            image_path = IMAGE_DIR / f"{document_id}.png"
            if image_path.exists():
                story.extend(
                    [
                        PdfImage(str(image_path), width=130 * mm, height=52 * mm),
                        Spacer(1, 2 * mm),
                    ]
                )
            continue
        if line.startswith("# "):
            story.append(Paragraph(escape(line[2:]), styles["title"]))
        elif line.startswith("## "):
            story.append(Paragraph(escape(line[3:]), styles["heading"]))
        elif line.startswith("> "):
            story.append(Paragraph(escape(line[2:]), styles["notice"]))
        elif line.startswith("- "):
            story.append(
                Paragraph(f"&bull;&nbsp; {escape(line[2:])}", styles["body"])
            )
        elif line.startswith("|---") or set(line) <= {"|", "-", ":", " "}:
            continue
        else:
            story.append(
                Paragraph(escape(line).replace("|", " &nbsp;·&nbsp; "), styles["body"])
            )

    def add_footer(canvas: object, _document: object) -> None:
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(colors.HexColor("#667085"))
        canvas.drawString(18 * mm, 10 * mm, f"{document_id} · Fictional project data")
        canvas.drawRightString(192 * mm, 10 * mm, f"Page {canvas.getPageNumber()}")
        canvas.restoreState()

    document = SimpleDocTemplate(
        str(output),
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=17 * mm,
        bottomMargin=17 * mm,
        title=f"{document_id} synthetic demonstration document",
        author="AutoSense Pro project",
    )
    document.build(story, onFirstPage=add_footer, onLaterPages=add_footer)


def main() -> int:
    """Génère les artefacts versionnés du corpus fictif."""
    rows_by_id: dict[str, dict[str, str]] = {}
    with CORPUS_CSV.open(encoding="utf-8", newline="") as corpus_file:
        for row in csv.DictReader(corpus_file):
            rows_by_id[row["document_id"]] = row

    markdown_files = sorted(MARKDOWN_DIR.glob("SYN-*.md"))
    if not markdown_files:
        raise FileNotFoundError(f"Aucune source Markdown trouvée dans {MARKDOWN_DIR}.")

    styles = _styles()
    for markdown_path in markdown_files:
        match = DOC_ID_PATTERN.search(markdown_path.read_text(encoding="utf-8"))
        if match is None:
            raise ValueError(f"Identifiant document absent de {markdown_path}.")
        document_id = match.group(1)
        if document_id not in rows_by_id:
            raise ValueError(f"{document_id} absent de {CORPUS_CSV}.")
        diagram = DIAGRAMS.get(document_id)
        if diagram is not None:
            _draw_diagram(document_id, *diagram)
        _render_pdf(markdown_path, document_id, styles)

    print(
        f"Généré : {len(markdown_files)} PDF et "
        f"{len(DIAGRAMS)} schémas dans {CORPUS_DIR}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
