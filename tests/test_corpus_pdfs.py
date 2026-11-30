"""Vérifie les PDF générés depuis le corpus fictif."""

import json
from io import BytesIO
from pathlib import Path

import pymupdf as fitz
import pytest
from reportlab.pdfgen.canvas import Canvas

import scripts.generate_corpus_pdfs as generator
from scripts.generate_corpus_pdfs import DISCLAIMER, OUTPUT_DIR, _source_path, generate


@pytest.fixture(scope="module")
def corpus_data() -> dict:
    return json.loads(_source_path().read_text(encoding="utf-8"))


@pytest.fixture(scope="module", autouse=True)
def generated_corpus() -> None:
    generate()


def _pdf_text(path: Path) -> str:
    with fitz.open(path) as document:
        return "\n".join(page.get_text() for page in document)


def test_generated_pdfs_open_and_include_fiction_disclaimer(corpus_data: dict) -> None:
    expected_files = {document["file"] for document in corpus_data["documents_to_generate"]}
    actual_files = {path.name for path in OUTPUT_DIR.glob("*.pdf")}

    assert actual_files == expected_files
    for filename in expected_files:
        path = OUTPUT_DIR / filename
        with fitz.open(path) as document:
            assert document.page_count > 0
            for number, page in enumerate(document, start=1):
                page_text = page.get_text()
                assert DISCLAIMER in page_text
                assert f"Page {number}" in page_text
        assert "Document fictif" in _pdf_text(path)


def test_manuals_include_present_lights_and_keep_citia_fap_free(corpus_data: dict) -> None:
    vehicles = {vehicle["id"]: vehicle for vehicle in corpus_data["vehicles"]}
    lights = {light["id"]: light for light in corpus_data["warning_lights"]}
    manuals = [
        document
        for document in corpus_data["documents_to_generate"]
        if document["type_doc"] == "manuel_conducteur"
    ]

    for manual in manuals:
        vehicle = vehicles[manual["vehicle"]]
        text = _pdf_text(OUTPUT_DIR / manual["file"])
        for light_id in vehicle["lights_present"]:
            assert lights[light_id]["name"] in text
    citia_text = _pdf_text(OUTPUT_DIR / "aurea_citia_manuel_conducteur.pdf")
    assert "Filtre à particules" not in citia_text


def test_manifest_matches_generated_pdfs(corpus_data: dict) -> None:
    manifest_path = OUTPUT_DIR / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    expected = {Path(document["file"]).stem for document in corpus_data["documents_to_generate"]}

    assert len(manifest) == 32
    assert {item["document_id"] for item in manifest} == expected
    for item in manifest:
        pdf_path = OUTPUT_DIR / f"{item['document_id']}.pdf"
        with fitz.open(pdf_path) as document:
            assert item["nb_pages"] == document.page_count
        assert item["langue"] == "fr"
        assert item["source"] == "synthétique"
        assert item["licence"] == "propre (fictif)"
        assert item["groupes_acces"] == ["tous"]

    vehicle_by_model = {vehicle["model"]: vehicle for vehicle in corpus_data["vehicles"]}
    for manual in (item for item in manifest if item["type_doc"] == "manuel_conducteur"):
        vehicle = vehicle_by_model[manual["modele"]]
        assert set(manual["light_pages"]) == set(vehicle["lights_present"])
        assert all(1 <= page <= manual["nb_pages"] for page in manual["light_pages"].values())


def test_required_page_limits() -> None:
    for path in OUTPUT_DIR.glob("*.pdf"):
        with fitz.open(path) as document:
            if "_manuel_conducteur" in path.name:
                assert 12 <= document.page_count <= 18
            elif path.name.startswith("fiche_"):
                assert document.page_count == 1
            elif "_guide_rapide" in path.name:
                assert document.page_count <= 2


def test_draw_icon_uses_an_existing_svg(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    icon_directory = tmp_path / "data" / "icons"
    icon_directory.mkdir(parents=True)
    (icon_directory / "test_icon.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20">'
        '<circle cx="10" cy="10" r="8" fill="#c62828"/></svg>',
        encoding="utf-8",
    )
    monkeypatch.setattr(generator, "ROOT", tmp_path)
    generator._register_fonts()
    pdf_buffer = BytesIO()
    canvas = Canvas(pdf_buffer)

    generator.draw_icon(canvas, {"id": "test_icon"})

    canvas.save()
    assert pdf_buffer.getvalue().startswith(b"%PDF")
