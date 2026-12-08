from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph
from reportlab.pdfbase.pdfmetrics import stringWidth

from ..config import PDF_TEMPLATE as TEMPLATE_PATH

# Coordinates are measured against the supplied one-page Intel TSOW PDF.
# Values are positioned inside existing blank cells; the source page artwork
# (branding, labels, borders, proportions and footer) is retained unchanged.
PAGE_W, PAGE_H = 841.92, 594.96
PX_TO_PT_X = PAGE_W / 1404.0
PX_TO_PT_Y = PAGE_H / 992.0

CELLS = {
    "company_name": (67, 90, 489, 124),
    "product_name": (489, 90, 912, 124),
    "bu": (912, 90, 1336, 124),

    "intel_contact": (371, 167, 677, 197),
    "isv_contact": (371, 198, 677, 229),
    "crm_contact": (371, 230, 677, 260),

    "value_proposition": (67, 304, 677, 621),

    "use_case": (1011, 167, 1336, 235),
    "ai_workload": (1011, 236, 1336, 304),
    "intel_software_stack": (1011, 305, 1336, 358),
    "models": (1011, 359, 1336, 413),
    "model_optimizations": (1011, 414, 1336, 467),
    "os": (1011, 468, 1336, 521),
    "intel_target_hardware": (1011, 522, 1336, 575),

    "performance_metrics": (67, 787, 421, 911),
    "success_criteria": (421, 787, 980, 911),
    "dependencies": (980, 787, 1336, 911),
}

def _field_value(fields, key):
    item = fields.get(key, {}) if isinstance(fields, dict) else {}
    value = item.get("final_value") if isinstance(item, dict) else None
    if value is None:
        return ""
    value = str(value).strip()
    if key in ("intel_contact", "isv_contact"):   # one line "A; B", like the human-made TSOWs
        parts = [ln.strip().lstrip("-*\u2022 ").strip() for ln in value.splitlines() if ln.strip()]
        value = "; ".join(parts)
    return value

def cell_geometry(key):
    """Return PDF-point geometry and safe padding for a template cell."""
    x0, y0, x1, y1 = CELLS[key]
    left = x0 * PX_TO_PT_X + 5
    right = x1 * PX_TO_PT_X - 5
    top = PAGE_H - y0 * PX_TO_PT_Y - 2
    bottom = PAGE_H - y1 * PX_TO_PT_Y + 2
    return left, top, right-left, top-bottom


def _paragraph_markup(value):
    """Convert plain field text to safe ReportLab markup; preserve bullets/lines."""
    lines = str(value or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    rendered = []
    for line in lines:
        line = line.strip()
        if not line:
            rendered.append("<br/>")
            continue
        bullet = line.startswith(("•", "- ", "* "))
        if bullet:
            line = line[1:].strip() if line.startswith("•") else line[2:].strip()
            rendered.append("&bull; " + escape(line))
        else:
            rendered.append(escape(line))
    return "<br/>".join(rendered)


def _fit_details(key, value, preferred=10.0, minimum=5.0, step=0.5):
    """Return largest font that fits, plus overflow metadata if minimum is insufficient."""
    if not value:
        return preferred, True, 0.0, 0.0
    _, _, width, height = cell_geometry(key)
    markup = _paragraph_markup(value)
    last_h = 0.0
    size = preferred
    while size >= minimum - 1e-9:
        style = ParagraphStyle(name=f"fit_{key}_{size}", fontName="Helvetica", fontSize=size,
                               leading=size * 1.16, splitLongWords=1,
                               spaceAfter=0, spaceBefore=0, allowWidows=0, allowOrphans=0)
        para = Paragraph(markup, style)
        _, used_h = para.wrap(width, height)
        last_h = used_h
        if used_h <= height + 0.1:
            return round(size, 2), True, used_h, height
        size -= step
    return round(minimum, 2), False, last_h, height


def fit_cell_font_size(key, value, preferred=10.0, minimum=5.0):
    """Largest safe font size; never abort the entire PDF/PPTX for one long field."""
    size, _fits, _used, _available = _fit_details(key, value, preferred, minimum)
    return size


def get_export_diagnostics(fields):
    """Report field font sizes and any cells that still need shortening at min size."""
    report = {"font_sizes_pt": {}, "overflow": []}
    for key in CELLS:
        value = _field_value(fields, key)
        if not value:
            continue
        size, fits, used, available = _fit_details(key, value)
        report["font_sizes_pt"][key] = size
        if not fits:
            report["overflow"].append({"field": key, "minimum_font_pt": size,
                                       "estimated_height_pt": round(used, 1),
                                       "available_height_pt": round(available, 1),
                                       "message": "Text remains longer than the cell at minimum font size; shorten this field for a clean fit."})
    return report


def _draw_cell_text(c, key, value, rect):
    if not value:
        return
    left, top, width, height = cell_geometry(key)
    size, fits, _used, _available = _fit_details(key, value)
    markup = _paragraph_markup(value)
    style = ParagraphStyle(name=f"cell_{key}", fontName="Helvetica", fontSize=size,
                           leading=size * 1.16, textColor=HexColor("#172033"),
                           splitLongWords=1, spaceAfter=0, spaceBefore=0)
    para = Paragraph(markup, style)
    _, used_h = para.wrap(width, height)
    # Clip within the target cell. A long field cannot spill over and corrupt neighbours.
    c.saveState()
    path = c.beginPath()
    x0, y0, x1, y1 = CELLS[key]
    clip_left = x0 * PX_TO_PT_X
    clip_right = x1 * PX_TO_PT_X
    clip_top = PAGE_H - y0 * PX_TO_PT_Y
    clip_bottom = PAGE_H - y1 * PX_TO_PT_Y
    path.rect(clip_left, clip_bottom, clip_right - clip_left, clip_top - clip_bottom)
    c.clipPath(path, stroke=0, fill=0)
    para.drawOn(c, left, top - min(used_h, height))
    c.restoreState()

def create_tsow_pdf(fields, template_path=None, title="Intel AI ISV Partnerships - TSOW"):
    """Populate the supplied Intel TSOW PDF template without redesigning it."""
    source = Path(template_path) if template_path else TEMPLATE_PATH
    if not source.exists():
        raise FileNotFoundError(f"Intel TSOW template PDF not found: {source}")

    # Clone the source PDF into the writer first. This is compatible with
    # pypdf 7+, where merging/replacing content on a page owned only by a
    # PdfReader is no longer supported.
    writer = PdfWriter(clone_from=str(source))
    if len(writer.pages) != 1:
        raise ValueError("The supplied Intel TSOW template is expected to contain exactly one page.")
    page = writer.pages[0]
    width, height = float(page.mediabox.width), float(page.mediabox.height)
    if abs(width - PAGE_W) > 2 or abs(height - PAGE_H) > 2:
        raise ValueError("The supplied TSOW template page size differs from the configured Intel template.")

    if not any(_field_value(fields, key) for key in CELLS):
        out = BytesIO()
        writer.write(out)
        return out.getvalue()

    overlay_buffer = BytesIO()
    c = canvas.Canvas(overlay_buffer, pagesize=(width, height))
    for key, rect in CELLS.items():
        _draw_cell_text(c, key, _field_value(fields, key), rect)
    c.save()
    overlay_buffer.seek(0)
    overlay = PdfReader(overlay_buffer).pages[0]
    page.merge_page(overlay)

    writer.add_metadata({
        "/Title": title,
        "/Subject": "Populated using the supplied Intel TSOW template",
        "/Producer": "Intel TSOW Generator V11",
    })
    out = BytesIO()
    writer.write(out)
    return out.getvalue()
