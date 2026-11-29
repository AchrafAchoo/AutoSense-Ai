import io
import logging
import re
from pathlib import Path
from statistics import median

import pymupdf

from src.config import Settings
from src.ingestion.schemas import Chunk, DocumentMeta

logger = logging.getLogger(__name__)

_TOKEN_PATTERN = re.compile(r"\w+|[^\w\s]", flags=re.UNICODE)
_MAX_CHUNK_TOKENS = 400
_CHUNK_OVERLAP_TOKENS = 50
_MIN_TEXT_CHARACTERS = 30
_MIN_IMAGE_DIMENSION = 40


def _page_lines(page: pymupdf.Page) -> list[tuple[str, float, bool]]:
    page_data = page.get_text("dict", sort=True)
    lines: list[tuple[str, float, bool]] = []
    for block in page_data["blocks"]:
        if block.get("type") != 0:
            continue
        for line in block.get("lines", []):
            spans = line.get("spans", [])
            text = "".join(span["text"] for span in spans).strip()
            if not text:
                continue
            font_size = max((float(span["size"]) for span in spans), default=0.0)
            is_bold = any(int(span["flags"]) & 16 for span in spans)
            lines.append((text, font_size, is_bold))
    return lines


def _is_heading(line: tuple[str, float, bool], body_font_size: float) -> bool:
    text, font_size, is_bold = line
    return font_size >= body_font_size * 1.2 or (is_bold and len(text) <= 120)


def _split_sections(lines: list[tuple[str, float, bool]]) -> list[str]:
    if not lines:
        return []

    font_sizes = [size for _, size, _ in lines if size > 0]
    body_font_size = median(font_sizes) if font_sizes else 0.0
    sections: list[str] = []
    current: list[str] = []

    for line in lines:
        text = line[0]
        if current and _is_heading(line, body_font_size):
            sections.append("\n".join(current))
            current = []
        current.append(text)

    if current:
        sections.append("\n".join(current))
    return sections


def _split_by_size(text: str) -> list[str]:
    tokens = list(_TOKEN_PATTERN.finditer(text))
    if len(tokens) <= _MAX_CHUNK_TOKENS:
        return [text.strip()] if text.strip() else []

    chunks: list[str] = []
    start = 0
    while start < len(tokens):
        end = min(start + _MAX_CHUNK_TOKENS, len(tokens))
        chunk = text[tokens[start].start() : tokens[end - 1].end()].strip()
        if chunk:
            chunks.append(chunk)
        if end == len(tokens):
            break
        start = end - _CHUNK_OVERLAP_TOKENS
    return chunks


def _ocr_page(page: pymupdf.Page) -> str | None:
    try:
        from PIL import Image
        import pytesseract
    except ImportError:
        logger.info("OCR optionnel indisponible : installer Pillow et pytesseract.")
        return None

    image_data = page.get_pixmap(dpi=200).tobytes("png")
    image = Image.open(io.BytesIO(image_data))
    try:
        return pytesseract.image_to_string(image).strip()
    except pytesseract.TesseractNotFoundError:
        logger.warning("OCR indisponible : exécutable Tesseract introuvable.")
        return None


def _safe_filename(value: str) -> str:
    filename = re.sub(r"[^A-Za-z0-9._-]+", "_", value).strip("._")
    return filename or "document"


def _extract_figures(
    document: pymupdf.Document,
    page: pymupdf.Page,
    page_number: int,
    meta: DocumentMeta,
    image_dir: Path,
) -> list[Chunk]:
    figures: list[Chunk] = []
    for image_number, image_info in enumerate(page.get_images(full=True), start=1):
        xref = image_info[0]
        image_data = document.extract_image(xref)
        if (
            image_data["width"] < _MIN_IMAGE_DIMENSION
            or image_data["height"] < _MIN_IMAGE_DIMENSION
        ):
            continue

        image_dir.mkdir(parents=True, exist_ok=True)
        extension = image_data.get("ext", "bin")
        filename = (
            f"{_safe_filename(meta.document_id)}_p{page_number}_img{image_number}."
            f"{extension}"
        )
        image_path = image_dir / filename
        image_path.write_bytes(image_data["image"])
        figures.append(
            Chunk(
                document_id=meta.document_id,
                page=page_number,
                element_id=f"page-{page_number}-figure-{image_number}",
                type_element="figure",
                text="",
                image_path=str(image_path),
                groupes_acces=meta.groupes_acces,
            )
        )
    return figures


def extract_pdf(path: str | Path, meta: DocumentMeta) -> list[Chunk]:
    """Extrait le texte paginé et les figures d'un PDF."""
    chunks: list[Chunk] = []
    image_dir = Settings().FIGURES_DIR
    with pymupdf.open(path) as document:
        for page_index, page in enumerate(document):
            page_number = page_index + 1
            text = page.get_text("text", sort=True).strip()
            lines = _page_lines(page)

            if len(text) < _MIN_TEXT_CHARACTERS:
                logger.warning(
                    "Page %d « à OCR » : moins de %d caractères de texte.",
                    page_number,
                    _MIN_TEXT_CHARACTERS,
                )
                text = _ocr_page(page) or ""
                lines = [(line.strip(), 0.0, False) for line in text.splitlines()]

            text_chunk_index = 0
            for section in _split_sections(lines):
                for chunk_text in _split_by_size(section):
                    text_chunk_index += 1
                    chunks.append(
                        Chunk(
                            document_id=meta.document_id,
                            page=page_number,
                            element_id=f"page-{page_number}-text-{text_chunk_index}",
                            type_element="text",
                            text=chunk_text,
                            groupes_acces=meta.groupes_acces,
                        )
                    )

            chunks.extend(
                _extract_figures(document, page, page_number, meta, image_dir)
            )
    return chunks
