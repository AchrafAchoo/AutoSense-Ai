"""Génère les PDF du corpus fictif des véhicules."""

import json
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    Flowable,
    Frame,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parents[1]
SOURCE_CANDIDATES = (
    ROOT / "corpus_source" / "autodoc_vehicles_data.json",
    ROOT / "docs" / "autodoc_vehicles_data.json",
)
OUTPUT_DIR = ROOT / "data" / "corpus"
DISCLAIMER = "Document fictif – projet pédagogique"

INK = colors.HexColor("#183B56")
MUTED = colors.HexColor("#667085")
PALE = colors.HexColor("#F2F4F7")
URGENCY_COLORS = {
    "red": colors.HexColor("#C62828"),
    "orange": colors.HexColor("#E87500"),
    "green": colors.HexColor("#238636"),
}
LAMP_COLORS = {
    "rouge": colors.HexColor("#C62828"),
    "orange": colors.HexColor("#E87500"),
    "jaune": colors.HexColor("#E5B300"),
    "vert": colors.HexColor("#238636"),
    "bleu": colors.HexColor("#2463A6"),
    "blanc": colors.HexColor("#E8E8E8"),
}
URGENCY_LABELS = {"red": "Rouge", "orange": "Orange", "green": "Vert"}
DOCUMENT_LABELS = {
    "manuel_conducteur": "Manuel du conducteur",
    "carnet_entretien": "Carnet d’entretien",
    "guide_rapide": "Guide rapide",
    "fiche_voyant": "Fiche voyant",
    "fiche_verification": "Fiche de vérification",
}
_FIGURE_COUNTS: dict[int, int] = {}


def _find_font(filename: str) -> Path:
    """Trouve la police DejaVu Sans installée sur le système."""
    roots = (
        Path("/usr/share/fonts"),
        Path("/usr/local/share/fonts"),
        Path("/usr/local/lib/python3.11/site-packages"),
    )
    for root in roots:
        if root.exists():
            matches = sorted(root.rglob(filename))
            if matches:
                return matches[0]
    raise FileNotFoundError(
        f"Police DejaVu Sans introuvable : {filename}. "
        "Installez les polices DejaVu Sans pour générer les PDF."
    )


def _register_fonts() -> None:
    """Enregistre les variantes régulière et grasse de DejaVu Sans."""
    if "DejaVu" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("DejaVu", str(_find_font("DejaVuSans.ttf"))))
    if "DejaVu-Bold" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(
            TTFont("DejaVu-Bold", str(_find_font("DejaVuSans-Bold.ttf")))
        )


def _styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "CorpusTitle",
            parent=base["Title"],
            fontName="DejaVu-Bold",
            fontSize=20,
            leading=25,
            textColor=INK,
            alignment=TA_CENTER,
            spaceAfter=8,
        ),
        "subtitle": ParagraphStyle(
            "CorpusSubtitle",
            parent=base["Normal"],
            fontName="DejaVu",
            fontSize=11,
            leading=15,
            textColor=MUTED,
            alignment=TA_CENTER,
            spaceAfter=7,
        ),
        "section": ParagraphStyle(
            "CorpusSection",
            parent=base["Heading1"],
            fontName="DejaVu-Bold",
            fontSize=12,
            leading=15,
            textColor=INK,
            spaceBefore=7,
            spaceAfter=4,
            keepWithNext=True,
        ),
        "subsection": ParagraphStyle(
            "CorpusSubsection",
            parent=base["Heading2"],
            fontName="DejaVu-Bold",
            fontSize=9,
            leading=11,
            textColor=INK,
            spaceBefore=4,
            spaceAfter=2,
            keepWithNext=True,
        ),
        "body": ParagraphStyle(
            "CorpusBody",
            parent=base["BodyText"],
            fontName="DejaVu",
            fontSize=7.6,
            leading=9.4,
            spaceAfter=2,
            allowWidows=0,
            allowOrphans=0,
        ),
        "small": ParagraphStyle(
            "CorpusSmall",
            parent=base["BodyText"],
            fontName="DejaVu",
            fontSize=6.9,
            leading=8.2,
            spaceAfter=1,
        ),
        "table_header": ParagraphStyle(
            "CorpusTableHeader",
            parent=base["BodyText"],
            fontName="DejaVu-Bold",
            fontSize=7,
            leading=8.2,
            textColor=colors.white,
        ),
        "table_cell": ParagraphStyle(
            "CorpusTableCell",
            parent=base["BodyText"],
            fontName="DejaVu",
            fontSize=7,
            leading=8.4,
            spaceAfter=0,
        ),
        "badge": ParagraphStyle(
            "CorpusBadge",
            parent=base["BodyText"],
            fontName="DejaVu-Bold",
            fontSize=7,
            leading=8,
            spaceAfter=0,
        ),
        "caption": ParagraphStyle(
            "CorpusCaption",
            parent=base["BodyText"],
            fontName="DejaVu",
            fontSize=6.5,
            leading=7.5,
            alignment=TA_CENTER,
            textColor=MUTED,
            spaceAfter=1,
        ),
    }


def _p(text: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(text).replace("\n", "<br/>"), style)


def _rich(text: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(text.replace("\n", "<br/>"), style)


def _cell(text: str, styles: dict[str, ParagraphStyle]) -> Paragraph:
    return _p(text, styles["table_cell"])


def _table(
    rows: list[list[Any]],
    widths: list[float],
    *,
    repeat_rows: int = 1,
    padding: float = 3,
) -> Table:
    table = Table(rows, colWidths=widths, repeatRows=repeat_rows, hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), INK),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D0D5DD")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), padding),
                ("RIGHTPADDING", (0, 0), (-1, -1), padding),
                ("TOPPADDING", (0, 0), (-1, -1), padding),
                ("BOTTOMPADDING", (0, 0), (-1, -1), padding),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PALE]),
            ]
        )
    )
    return table


def _heading(text: str, styles: dict[str, ParagraphStyle]) -> Paragraph:
    return _p(text, styles["section"])


def _subheading(text: str, styles: dict[str, ParagraphStyle]) -> Paragraph:
    return _p(text, styles["subsection"])


def _urgency_badge(urgency: str, styles: dict[str, ParagraphStyle]) -> Table:
    color = URGENCY_COLORS[urgency]
    label = URGENCY_LABELS[urgency]
    badge = Table(
        [[_rich(f"<font color='{color.hexval()}'>●</font> {label}", styles["badge"])]],
        hAlign="LEFT",
    )
    badge.setStyle(
        TableStyle(
            [
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    badge.keepWithNext = True
    return badge


def draw_icon(canvas: Any, light: dict[str, Any]) -> None:
    """Dessine un pictogramme schématique ou charge l’icône SVG correspondante."""
    size = 17 * mm
    icon_path = ROOT / "data" / "icons" / f"{light['id']}.svg"
    if icon_path.is_file():
        try:
            from reportlab.graphics import renderPDF
            from svglib.svglib import svg2rlg
        except ImportError as exc:
            raise RuntimeError(
                f"L’icône {icon_path} existe, mais svglib est requis pour la lire."
            ) from exc
        drawing = svg2rlg(str(icon_path))
        if drawing is None or not drawing.width or not drawing.height:
            raise ValueError(f"Icône SVG invalide : {icon_path}")
        canvas.saveState()
        canvas.scale(size / drawing.width, size / drawing.height)
        renderPDF.draw(drawing, canvas, 0, 0)
        canvas.restoreState()
        return

    lamp_color = light["lamp_color"].casefold()
    if lamp_color not in LAMP_COLORS:
        raise ValueError(f"Couleur de voyant non reconnue : {light['lamp_color']}")
    canvas.setFillColor(LAMP_COLORS[lamp_color])
    canvas.setStrokeColor(colors.HexColor("#344054"))
    canvas.setLineWidth(0.8)
    canvas.circle(size / 2, size / 2, size * 0.43, stroke=1, fill=1)
    icon_code = str(light["icon_code"])
    font_size = max(3.2, min(6.5, 39 / max(len(icon_code), 1)))
    canvas.setFillColor(colors.white if lamp_color in {"rouge", "vert", "bleu"} else INK)
    canvas.setFont("DejaVu-Bold", font_size)
    canvas.drawCentredString(size / 2, size / 2 - font_size * 0.35, icon_code)


class IconFigure(Flowable):
    """Figure de voyant avec destination nommée et légende numérotée."""

    def __init__(self, light: dict[str, Any], styles: dict[str, ParagraphStyle]):
        super().__init__()
        self.light = light
        self.styles = styles
        self.width = 35 * mm
        self.height = 22 * mm
        self.element_id = ""
        self.keepWithNext = True

    def wrap(self, avail_width: float, avail_height: float) -> tuple[float, float]:
        self.width = min(self.width, avail_width)
        return self.width, self.height

    def draw(self) -> None:
        page = self.canv.getPageNumber()
        number = _FIGURE_COUNTS.get(page, 0) + 1
        _FIGURE_COUNTS[page] = number
        self.element_id = f"figure_{page}_{number}"
        self.canv.saveState()
        self.canv.translate((self.width - 17 * mm) / 2, 4.5 * mm)
        draw_icon(self.canv, self.light)
        self.canv.restoreState()
        self.canv.bookmarkHorizontalAbsolute(self.element_id, self.height)
        caption = f"Figure {page}-{number} : {self.light['name']}"
        paragraph = _p(caption, self.styles["caption"])
        _, caption_height = paragraph.wrap(self.width, self.height)
        paragraph.drawOn(self.canv, 0, 0)


class CorpusDocument(BaseDocTemplate):
    def __init__(
        self,
        path: Path,
        *,
        header: str,
        title: str,
        light_pages: dict[str, int] | None = None,
    ):
        self.header = header
        self.title = title
        self.light_pages = light_pages if light_pages is not None else {}
        self._styles = _styles()
        super().__init__(
            str(path),
            pagesize=A4,
            leftMargin=15 * mm,
            rightMargin=15 * mm,
            topMargin=17 * mm,
            bottomMargin=16 * mm,
            title=title,
            author="AutoSense Pro",
        )
        frame = Frame(
            self.leftMargin,
            self.bottomMargin,
            self.width,
            self.height,
            id="corpus",
            leftPadding=0,
            rightPadding=0,
            topPadding=0,
            bottomPadding=0,
        )
        self.addPageTemplates(
            PageTemplate(id="corpus", frames=frame, onPage=self._draw_page)
        )

    def _draw_page(self, canvas: Any, document: Any) -> None:
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor("#D0D5DD"))
        canvas.setLineWidth(0.4)
        canvas.line(15 * mm, 12 * mm, 195 * mm, 12 * mm)
        canvas.setFont("DejaVu", 7)
        canvas.setFillColor(MUTED)
        canvas.drawString(15 * mm, 7.5 * mm, DISCLAIMER)
        canvas.drawRightString(195 * mm, 7.5 * mm, f"Page {document.page}")
        canvas.setFont("DejaVu-Bold", 7)
        canvas.drawString(15 * mm, 287 * mm, self.header)
        canvas.restoreState()

    def afterFlowable(self, flowable: Flowable) -> None:
        light_id = getattr(flowable, "_light_id", None)
        if light_id is not None:
            self.light_pages[light_id] = self.page


def _source_path() -> Path:
    for path in SOURCE_CANDIDATES:
        if path.is_file():
            return path
    choices = ", ".join(str(path) for path in SOURCE_CANDIDATES)
    raise FileNotFoundError(f"Base JSON introuvable. Chemins vérifiés : {choices}")


def _index_data(data: dict[str, Any]) -> dict[str, Any]:
    vehicles = {vehicle["id"]: vehicle for vehicle in data["vehicles"]}
    lights = {light["id"]: light for light in data["warning_lights"]}
    checks = {check["id"]: check for check in data["simple_checks"]}
    for document in data["documents_to_generate"]:
        if document.get("vehicle") is not None and document["vehicle"] not in vehicles:
            raise ValueError(f"Véhicule introuvable : {document['vehicle']}")
        reference = document.get("light", document.get("check"))
        if reference is not None:
            known = lights if document["type_doc"] == "fiche_voyant" else checks
            if reference not in known:
                raise ValueError(f"Référence de document inconnue : {reference}")
    return {"vehicles": vehicles, "lights": lights, "checks": checks}


def _applicable_checks(vehicle: dict[str, Any], checks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    applicable: list[dict[str, Any]] = []
    for check in checks:
        applies_to = check["applies_to"]
        if isinstance(applies_to, list):
            applies = vehicle["id"] in applies_to
        else:
            applies = str(applies_to).startswith("tous")
            if (
                applies
                and vehicle["id"] == "veltra_trek"
                and "sauf jauge électronique du Veltra Trek" in applies_to
            ):
                applies = False
        if applies:
            applicable.append(check)
    return applicable


def _document_vehicle(document: dict[str, Any], indices: dict[str, Any]) -> dict[str, Any]:
    if "vehicle" in document:
        return indices["vehicles"][document["vehicle"]]
    if document["type_doc"] == "fiche_voyant":
        matching = [
            vehicle
            for vehicle in indices["vehicles"].values()
            if document["light"] in vehicle["lights_present"]
        ]
    else:
        check = indices["checks"][document["check"]]
        applies_to = check["applies_to"]
        if isinstance(applies_to, list):
            matching = [indices["vehicles"][vehicle_id] for vehicle_id in applies_to]
        else:
            matching = list(indices["vehicles"].values()) if str(applies_to).startswith("tous") else []
            if "sauf jauge électronique du Veltra Trek" in str(applies_to):
                matching = [vehicle for vehicle in matching if vehicle["id"] != "veltra_trek"]
    if not matching:
        raise ValueError(f"Aucun véhicule applicable au document {document['file']}")
    return matching[0]


def _paragraphs_for_list(
    label: str, values: list[str], styles: dict[str, ParagraphStyle]
) -> list[Paragraph]:
    if not values:
        return []
    text = " ; ".join(values)
    return [_rich(f"<b>{escape(label)} :</b> {escape(text)}", styles["body"])]


def _light_content(
    light: dict[str, Any], styles: dict[str, ParagraphStyle]
) -> list[Flowable]:
    content: list[Flowable] = []
    content.append(_subheading(light["name"], styles))
    content.append(_urgency_badge(light["urgency"], styles))
    content.append(IconFigure(light, styles))
    content.append(
        _rich(f"<b>Couleur du voyant :</b> {escape(light['lamp_color'])}", styles["body"])
    )
    content.append(
        _rich(f"<b>Signification :</b> {escape(light['meaning'])}", styles["body"])
    )
    content.extend(_paragraphs_for_list("Causes", light["causes"], styles))
    content.extend(_paragraphs_for_list("Que faire maintenant", light["do_now"], styles))
    content.extend(
        _paragraphs_for_list("Vérifications possibles", light["self_checks"], styles)
    )
    content.append(
        _rich(
            f"<b>Quand aller au garage :</b> {escape(light['go_to_garage_if'])}",
            styles["body"],
        )
    )
    content.append(
        _rich(
            f"<b>Que dire au mécanicien :</b> {escape(light['mechanic_script'])}",
            styles["body"],
        )
    )
    if light.get("urgency_note"):
        content.append(
            _rich(f"<b>Note d’urgence :</b> {escape(light['urgency_note'])}", styles["body"])
        )
    return content


def _manual_story(
    document: dict[str, Any],
    vehicle: dict[str, Any],
    data: dict[str, Any],
    indices: dict[str, Any],
    doc: CorpusDocument,
) -> list[Flowable]:
    styles = doc._styles
    sections = document["sections"]
    story: list[Flowable] = [
        Spacer(1, 12 * mm),
        _p(f"{vehicle['brand']} {vehicle['model']}", styles["title"]),
        _p(f"Manuel du conducteur · {vehicle['model_year']}", styles["subtitle"]),
        _p("Document fictif", styles["subtitle"]),
        Spacer(1, 3 * mm),
        _heading("Table des matières", styles),
    ]
    story.extend(_p(section, styles["body"]) for section in sections)
    story.append(PageBreak())

    story.append(_heading(sections[0], styles))
    introduction = [
        ("Marque", vehicle["brand"]),
        ("Modèle", vehicle["model"]),
        ("Année", str(vehicle["model_year"])),
        ("Carrosserie", vehicle["body"]),
        ("Nombre de places", str(vehicle["seats"])),
        ("Carburant", vehicle["fuel"]),
        ("Motorisation", vehicle["engine"]),
        ("Boîte de vitesses", vehicle["gearbox"]),
        ("Tableau de bord", vehicle["dashboard"]),
    ]
    story.append(
        _table(
            [
                [_p("Caractéristique", styles["table_header"]), _p("Valeur", styles["table_header"])],
                *[[_cell(label, styles), _cell(value, styles)] for label, value in introduction],
            ],
            [45 * mm, 135 * mm],
        )
    )
    story.append(Spacer(1, 2 * mm))

    story.append(_heading(sections[1], styles))
    present_lights = [indices["lights"][light_id] for light_id in vehicle["lights_present"]]
    summary = [
        [
            _p("Voyant", styles["table_header"]),
            _p("Couleur", styles["table_header"]),
            _p("Urgence", styles["table_header"]),
        ]
    ]
    summary.extend(
        [
            _cell(light["name"], styles),
            _cell(light["lamp_color"], styles),
            _urgency_badge(light["urgency"], styles),
        ]
        for light in present_lights
    )
    story.append(_table(summary, [105 * mm, 32 * mm, 43 * mm], padding=2))
    for light in present_lights:
        heading = _subheading(light["name"], styles)
        heading._light_id = light["id"]
        story.append(heading)
        story.append(_urgency_badge(light["urgency"], styles))
        story.append(IconFigure(light, styles))
        story.append(
            _rich(f"<b>Couleur du voyant :</b> {escape(light['lamp_color'])}", styles["small"])
        )
        story.append(_rich(f"<b>Signification :</b> {escape(light['meaning'])}", styles["small"]))
        for label, key in (
            ("Causes", "causes"),
            ("Que faire maintenant", "do_now"),
            ("Vérifications possibles", "self_checks"),
        ):
            if light[key]:
                values = " ; ".join(light[key])
                story.append(_rich(f"<b>{escape(label)} :</b> {escape(values)}", styles["small"]))
        story.append(
            _rich(
                f"<b>Quand aller au garage :</b> {escape(light['go_to_garage_if'])}",
                styles["small"],
            )
        )
        story.append(
            _rich(
                f"<b>Que dire au mécanicien :</b> {escape(light['mechanic_script'])}",
                styles["small"],
            )
        )
        if light.get("urgency_note"):
            story.append(
                _rich(f"<b>Note d’urgence :</b> {escape(light['urgency_note'])}", styles["small"])
            )

    story.extend([PageBreak(), _heading(sections[2], styles)])
    for check in _applicable_checks(vehicle, data["simple_checks"]):
        story.append(_subheading(check["title"], styles))
        story.append(_rich(f"<b>Étapes :</b> {escape(' ; '.join(check['steps']))}", styles["small"]))
        if check["warnings"]:
            story.append(
                _rich(f"<b>Précautions :</b> {escape(' ; '.join(check['warnings']))}", styles["small"])
            )
        story.append(
            _rich(f"<b>Aller au garage si :</b> {escape(check['go_to_garage_if'])}", styles["small"])
        )

    story.extend([PageBreak(), _heading(sections[3], styles)])
    for procedure in data["emergency_procedures"]:
        story.append(_subheading(procedure["title"], styles))
        story.append(_p(" ; ".join(procedure["steps"]), styles["small"]))
        if procedure.get("warnings"):
            story.append(
                _rich(f"<b>Précautions :</b> {escape(' ; '.join(procedure['warnings']))}", styles["small"])
            )
        if procedure["id"] == "flat_tyre":
            story.append(_rich(f"<b>Équipement de secours :</b> {escape(vehicle['spare'])}", styles["small"]))

    story.extend([PageBreak(), _heading(sections[4], styles)])
    story.append(
        _rich(
            f"<b>Moteur :</b> {escape(vehicle['engine'])} · "
            f"<b>Huile :</b> {escape(vehicle['oil']['spec'])}, "
            f"{vehicle['oil']['capacity_l']} L · {escape(vehicle['oil']['dipstick'])}",
            styles["small"],
        )
    )
    story.append(
        _rich(
            f"<b>Refroidissement :</b> {escape(vehicle['coolant']['type'])}, "
            f"{vehicle['coolant']['capacity_l']} L · "
            f"{escape(vehicle['coolant']['expansion_tank'])}",
            styles["small"],
        )
    )
    story.append(_rich(f"<b>Batterie :</b> {escape(vehicle['battery'])}", styles["small"]))
    tyres = vehicle["tyres"]
    story.append(
        _rich(
            f"<b>Pneus :</b> {escape(tyres['size'])} · à vide : avant "
            f"{tyres['front_bar']} bar, arrière {tyres['rear_bar']} bar · en charge : "
            f"avant {tyres['loaded_front_bar']} bar, arrière {tyres['loaded_rear_bar']} bar · "
            f"étiquette : {escape(tyres['label_location'])}",
            styles["small"],
        )
    )
    story.append(
        _rich(
            f"<b>Réservoir :</b> {vehicle['tank_l']} L · "
            f"<b>Réserve :</b> {vehicle['fuel_reserve_l']} L",
            styles["small"],
        )
    )
    adblue_fields = {
        key: value
        for key, value in vehicle.items()
        if "adblue" in key.casefold() and value is not None
    }
    if adblue_fields:
        adblue_text = " · ".join(f"{key.replace('_', ' ')} : {value}" for key, value in adblue_fields.items())
        story.append(_rich(f"<b>AdBlue :</b> {escape(adblue_text)}", styles["small"]))

    for box in vehicle["fuse_boxes"]:
        story.append(_subheading(box["location"], styles))
        rows = [
            [
                _p("Fusible", styles["table_header"]),
                _p("Ampérage", styles["table_header"]),
                _p("Circuit", styles["table_header"]),
            ]
        ]
        rows.extend(
            [_cell(fuse["id"], styles), _cell(f"{fuse['amps']} A", styles), _cell(fuse["circuit"], styles)]
            for fuse in box["fuses"]
        )
        story.append(_table(rows, [30 * mm, 35 * mm, 115 * mm], padding=2))
    if vehicle.get("dpf_note"):
        story.append(_rich(f"<b>Note FAP :</b> {escape(vehicle['dpf_note'])}", styles["small"]))

    story.extend([PageBreak(), _heading(sections[5], styles)])
    fuel = str(vehicle["fuel"]).casefold()
    for entry in data["glossary"]:
        term = entry["term"].casefold()
        if "fap" in term and fuel != "diesel":
            continue
        if "adblue" in term and not adblue_fields and fuel != "diesel":
            continue
        story.append(
            _rich(f"<b>{escape(entry['term'])} :</b> {escape(entry['def'])}", styles["small"])
        )
    return story


def _maintenance_story(
    vehicle: dict[str, Any], data: dict[str, Any], styles: dict[str, ParagraphStyle]
) -> list[Flowable]:
    rows = [
        [
            _p("Opération", styles["table_header"]),
            _p("Tous les km", styles["table_header"]),
            _p("Tous les mois", styles["table_header"]),
        ]
    ]
    for item in vehicle["maintenance"]:
        rows.append(
            [
                _cell(item["operation"], styles),
                _cell("—" if item["every_km"] is None else str(item["every_km"]), styles),
                _cell("—" if item["every_months"] is None else str(item["every_months"]), styles),
            ]
        )
    history = [
        [
            _p("Date", styles["table_header"]),
            _p("Kilométrage", styles["table_header"]),
            _p("Opération (exemple fictif)", styles["table_header"]),
            _p("Observation", styles["table_header"]),
        ]
    ]
    for item in vehicle["maintenance"][:3]:
        history.append(
            [
                _cell("[date]", styles),
                _cell("[kilométrage]", styles),
                _cell(item["operation"], styles),
                _cell("[observation]", styles),
            ]
        )
    brand = vehicle["brand"]
    assistance_key = f"assistance_{brand}"
    contacts = data["meta"]["contacts_fictifs"]
    story: list[Flowable] = [
        Spacer(1, 7 * mm),
        _p(f"{brand} {vehicle['model']}", styles["title"]),
        _p("Carnet d’entretien · Document fictif", styles["subtitle"]),
        _heading("Plan d’entretien", styles),
        _table(rows, [105 * mm, 37.5 * mm, 37.5 * mm]),
        _heading("Historique des interventions — exemples fictifs", styles),
        _table(history, [33 * mm, 34 * mm, 77 * mm, 36 * mm]),
        _heading("Garantie et assistance", styles),
        _rich(f"<b>Garantie :</b> {escape(contacts['garantie'])}", styles["body"]),
        _rich(f"<b>Assistance :</b> {escape(contacts[assistance_key])}", styles["body"]),
    ]
    return story


def _quick_guide_story(
    vehicle: dict[str, Any], indices: dict[str, Any], styles: dict[str, ParagraphStyle]
) -> list[Flowable]:
    rows = [
        [
            _p("Voyant", styles["table_header"]),
            _p("Couleur", styles["table_header"]),
            _p("Urgence", styles["table_header"]),
            _p("Action immédiate", styles["table_header"]),
        ]
    ]
    for light_id in vehicle["lights_present"]:
        light = indices["lights"][light_id]
        rows.append(
            [
                _cell(light["name"], styles),
                _cell(light["lamp_color"], styles),
                _urgency_badge(light["urgency"], styles),
                _cell(light["do_now"][0], styles),
            ]
        )
    return [
        Spacer(1, 8 * mm),
        _p(f"{vehicle['brand']} {vehicle['model']}", styles["title"]),
        _p("Guide rapide · Document fictif", styles["subtitle"]),
        _heading("Voyants présents et action immédiate", styles),
        _table(rows, [42 * mm, 22 * mm, 23 * mm, 91 * mm], padding=2),
    ]


def _vehicle_names_for_light(light_id: str, indices: dict[str, Any]) -> str:
    vehicles = [
        vehicle
        for vehicle in indices["vehicles"].values()
        if light_id in vehicle["lights_present"]
    ]
    return ", ".join(f"{vehicle['brand']} {vehicle['model']}" for vehicle in vehicles)


def _vehicles_for_check(check: dict[str, Any], vehicles: dict[str, Any]) -> str:
    applies_to = check["applies_to"]
    if isinstance(applies_to, list):
        selected = [vehicles[vehicle_id] for vehicle_id in applies_to]
    else:
        selected = list(vehicles.values()) if str(applies_to).startswith("tous") else []
        if "sauf jauge électronique du Veltra Trek" in str(applies_to):
            selected = [vehicle for vehicle in selected if vehicle["id"] != "veltra_trek"]
    return ", ".join(f"{vehicle['brand']} {vehicle['model']}" for vehicle in selected)


def _one_page_story(
    document: dict[str, Any],
    indices: dict[str, Any],
    data: dict[str, Any],
    styles: dict[str, ParagraphStyle],
) -> list[Flowable]:
    doc_type = document["type_doc"]
    if doc_type == "fiche_voyant":
        light = indices["lights"][document["light"]]
        story: list[Flowable] = [
            Spacer(1, 4 * mm),
            _p(f"Fiche voyant · {light['name']}", styles["title"]),
        ]
        story.extend(_light_content(light, styles)[1:])
        story.append(
            _rich(
                f"<b>Véhicules concernés :</b> "
                f"{escape(_vehicle_names_for_light(light['id'], indices))}",
                styles["body"],
            )
        )
        return story

    check = indices["checks"][document["check"]]
    story = [
        Spacer(1, 5 * mm),
        _p(f"Fiche de vérification · {check['title']}", styles["title"]),
        _rich(f"<b>Applicabilité :</b> {escape(str(check['applies_to']))}", styles["body"]),
        _rich(
            f"<b>Véhicules concernés :</b> "
            f"{escape(_vehicles_for_check(check, indices['vehicles']))}",
            styles["body"],
        ),
        _subheading("Étapes", styles),
    ]
    story.extend(
        _p(f"{index}. {step}", styles["body"])
        for index, step in enumerate(check["steps"], start=1)
    )
    if check["warnings"]:
        story.append(_subheading("Précautions", styles))
        story.extend(_p(f"• {warning}", styles["body"]) for warning in check["warnings"])
    story.append(
        _rich(
            f"<b>Aller au garage si :</b> {escape(check['go_to_garage_if'])}",
            styles["body"],
        )
    )
    return story


def _metadata(
    document: dict[str, Any], vehicle: dict[str, Any], title: str, page_count: int,
    light_pages: dict[str, int] | None = None,
) -> dict[str, Any]:
    result: dict[str, Any] = {
        "document_id": Path(document["file"]).stem,
        "titre": title,
        "type_doc": document["type_doc"],
        "famille": vehicle["family"],
        "modele": vehicle["model"],
        "version": vehicle["model_year"],
        "langue": "fr",
        "source": "synthétique",
        "licence": "propre (fictif)",
        "groupes_acces": ["tous"],
        "nb_pages": page_count,
    }
    if light_pages is not None:
        result["light_pages"] = dict(sorted(light_pages.items()))
    return result


def _document_title(document: dict[str, Any], vehicle: dict[str, Any], indices: dict[str, Any]) -> str:
    label = DOCUMENT_LABELS[document["type_doc"]]
    if document["type_doc"] == "fiche_voyant":
        return f"{label} — {indices['lights'][document['light']]['name']}"
    if document["type_doc"] == "fiche_verification":
        return f"{label} — {indices['checks'][document['check']]['title']}"
    return f"{label} — {vehicle['brand']} {vehicle['model']}"


def generate() -> list[dict[str, Any]]:
    """Génère chaque PDF déclaré dans le JSON et le manifeste associé."""
    _register_fonts()
    source = _source_path()
    data = json.loads(source.read_text(encoding="utf-8"))
    indices = _index_data(data)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest: list[dict[str, Any]] = []

    for document in data["documents_to_generate"]:
        vehicle = _document_vehicle(document, indices)
        _FIGURE_COUNTS.clear()
        output_path = OUTPUT_DIR / document["file"]
        title = _document_title(document, vehicle, indices)
        header = (
            title
            if document["type_doc"] in {"fiche_voyant", "fiche_verification"}
            else f"{vehicle['brand']} {vehicle['model']}"
        )
        light_pages: dict[str, int] | None = None
        pdf = CorpusDocument(
            output_path,
            header=header,
            title=title,
            light_pages={} if document["type_doc"] == "manuel_conducteur" else None,
        )

        if document["type_doc"] == "manuel_conducteur":
            light_pages = pdf.light_pages
            story = _manual_story(document, vehicle, data, indices, pdf)
        elif document["type_doc"] == "carnet_entretien":
            story = _maintenance_story(vehicle, data, pdf._styles)
        elif document["type_doc"] == "guide_rapide":
            story = _quick_guide_story(vehicle, indices, pdf._styles)
        else:
            story = _one_page_story(document, indices, data, pdf._styles)

        pdf.build(story)
        page_count = pdf.page
        if document["type_doc"] == "manuel_conducteur" and not 12 <= page_count <= 18:
            raise ValueError(
                f"{document['file']} doit compter 12 à 18 pages, reçu : {page_count}"
            )
        if document["type_doc"] in {"fiche_voyant", "fiche_verification"} and page_count != 1:
            raise ValueError(f"{document['file']} doit tenir sur une page, reçu : {page_count}")
        if document["type_doc"] == "guide_rapide" and page_count > 2:
            raise ValueError(f"{document['file']} dépasse les deux pages autorisées.")
        manifest.append(
            _metadata(document, vehicle, title, page_count, light_pages=light_pages)
        )

    manifest_path = OUTPUT_DIR / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> int:
    manifest = generate()
    print(f"{len(manifest)} PDF générés dans {OUTPUT_DIR}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
