"""Turn one EOC report into a printable PDF (optional download on the EOC page).

The PDF is written in English with the built-in Helvetica font, so it needs no font files.
Text that Helvetica cannot show (for example an Arabic place name typed by a citizen)
is replaced by the coordinates or by "?", so the download never fails.
"""
from datetime import datetime

from fpdf import FPDF

RISK_TEXT = {
    "ELEVATED": "Elevated Risk Indicators",
    "NOT_ELEVATED": "No Elevated Indicators",
    "UNABLE": "Unable to Assess",
}
RISK_COLOR = {"ELEVATED": (196, 92, 0), "NOT_ELEVATED": (30, 130, 76), "UNABLE": (100, 100, 100)}


def _latin(text, fallback="-"):
    """Keep text Helvetica can draw; anything else becomes '?' (or the fallback if nothing is left)."""
    text = str(text or "").replace("\u2013", "-").replace("\u2014", "-").replace("\u00d7", "x")
    clean = text.encode("latin-1", "replace").decode("latin-1")
    return fallback if not clean.strip("? ") else clean


def _time(iso):
    try:
        return datetime.fromisoformat(str(iso)).strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return _latin(iso)


def report_pdf(row: dict) -> bytes:
    """row = one item from simulation.eoc.get_report(). Returns the PDF as bytes."""
    rep = row.get("report") or {}
    region = rep.get("region") if isinstance(rep.get("region"), dict) else {}
    level = row.get("risk_level", "UNABLE")
    coords = f"{region['lat']}, {region['lon']}" if "lat" in region and "lon" in region else "-"

    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    width = pdf.w - pdf.l_margin - pdf.r_margin

    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(width, 10, "HYDRA - EOC Flood Risk Report", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(90, 90, 90)
    pdf.cell(width, 6, f"Report ID: {_latin(row.get('report_id'))}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    pdf.set_font("Helvetica", "B", 15)
    pdf.set_text_color(*RISK_COLOR.get(level, RISK_COLOR["UNABLE"]))
    pdf.cell(width, 9, RISK_TEXT.get(level, RISK_TEXT["UNABLE"]), new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0, 0, 0)
    pdf.ln(2)

    details = [
        ("Area", _latin(row.get("region_name"), fallback=coords)),
        ("Coordinates", coords),
        ("Analysis time", _time(rep.get("time"))),
        ("Received by EOC", _time(row.get("received_at"))),
        ("Approved by", _latin(row.get("reviewer"))),
        ("Data quality", _latin(rep.get("data_quality"))),
    ]
    for label, value in details:
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(45, 7, f"{label}:")
        pdf.set_font("Helvetica", "", 11)
        pdf.multi_cell(width - 45, 7, value, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    for title, items in (("Why", rep.get("reasons") or []), ("Data sources", rep.get("sources") or [])):
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(width, 8, title, new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 11)
        for item in items or ["-"]:
            pdf.multi_cell(width, 6, f"- {_latin(item)}", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2)

    pdf.ln(4)
    pdf.set_font("Helvetica", "I", 9)
    pdf.set_text_color(90, 90, 90)
    pdf.multi_cell(width, 5, "AI-assisted risk indicators for decision support. Not an official warning. "
                             "Official warnings come only from the Jordan Meteorological Department, "
                             "the Civil Defence and other authorised bodies. HYDRA is a student prototype.",
                   new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())
