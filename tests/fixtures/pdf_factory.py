from pathlib import Path

from PIL import Image
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas


def create_sample_pdf(path: Path) -> Path:
    """Génère un PDF de test avec du texte, une page à OCR et deux images."""
    pdf = canvas.Canvas(str(path))
    pdf.setFont("Helvetica-Bold", 18)
    pdf.drawString(40, 790, "ENGINE OVERVIEW")
    pdf.setFont("Helvetica", 8)
    body = " ".join(f"diagnostic{i}" for i in range(450))
    for line_number in range(50):
        pdf.drawString(
            40,
            770 - line_number * 9,
            " ".join(body.split()[line_number * 9 : (line_number + 1) * 9]),
        )
    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawString(40, 290, "SERVICE NOTES")
    pdf.setFont("Helvetica", 10)
    pdf.drawString(40, 270, "Inspect the engine warning indicator.")
    pdf.showPage()

    pdf.setFont("Helvetica", 10)
    pdf.drawString(40, 790, "tiny")
    pdf.showPage()

    for size, color, x in (
        (40, (255, 0, 0), 40),
        (39, (0, 0, 255), 100),
    ):
        image = Image.new("RGB", (size, size), color)
        pdf.drawImage(ImageReader(image), x, 700, width=size, height=size)
    pdf.save()
    return path
