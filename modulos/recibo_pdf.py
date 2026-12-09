"""Genera el recibo de pago en PDF (reportlab)."""
import io
import os

from reportlab.lib import colors
from reportlab.lib.pagesizes import A5
from reportlab.lib.units import mm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER

from config import NOMBRE_COLEGIO
from views.layout import fmt_fecha, fmt_fechahora

_EMBLEMA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "emblema.png")


def _lps(v):
    return "L. " + f"{v:,.2f}"


def recibo_pdf(t):
    """t: fila de la transacción (ver caja.recibo). Devuelve bytes del PDF."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A5, leftMargin=14 * mm, rightMargin=14 * mm, topMargin=12 * mm, bottomMargin=12 * mm,
                            title=f"Recibo {t['Numero_recibo']}", author=NOMBRE_COLEGIO)
    c = ParagraphStyle("c", fontName="Helvetica", fontSize=9, alignment=TA_CENTER, textColor=colors.HexColor("#555555"))
    h = ParagraphStyle("h", fontName="Helvetica-Bold", fontSize=13, alignment=TA_CENTER, leading=16)
    n = ParagraphStyle("n", fontName="Helvetica-Bold", fontSize=11, alignment=TA_CENTER)
    est = ParagraphStyle("e", fontName="Helvetica", fontSize=9, leading=11)
    el = []
    if os.path.exists(_EMBLEMA):
        img = Image(_EMBLEMA, width=22 * mm, height=22 * mm, kind="proportional")
        img.hAlign = "CENTER"
        el += [img, Spacer(1, 3 * mm)]
    el += [Paragraph(NOMBRE_COLEGIO.replace('"', "«", 1).replace('"', "»", 1), h), Paragraph("Choluteca, Honduras", c), Spacer(1, 4 * mm),
           Paragraph("RECIBO DE PAGO", ParagraphStyle("t", parent=h, fontSize=15)), Paragraph(f"N.º {t['Numero_recibo']}", n), Spacer(1, 4 * mm)]
    filas = [["Fecha y hora", fmt_fechahora(t["Fecha_pago"])], ["Estudiante", t["estudiante"]], ["DNI", t["DNI"]],
             ["Grado", t["Num_grado"]], ["Sección", t["Cod_seccion"]],
             ["Concepto", f"{t['Tipo']} (vence {fmt_fecha(t['Fecha_limite'])})"], ["Descripción", t["Desc_pago"]],
             ["Forma de pago", t["Forma_pago"]]]
    if t["Monto_abonado"] > t["monto_base"]:
        filas += [["Monto del cobro", _lps(t["monto_base"])], ["Cargo por mora", _lps(t["Monto_abonado"] - t["monto_base"])]]
    filas.append(["Atendido por", t["cajero"]])
    tb = Table([[Paragraph(f"<b>{a}</b>", est), Paragraph(str(b).replace("&", "&amp;").replace("<", "&lt;"), est)] for a, b in filas], colWidths=[34 * mm, None])
    tb.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("BOTTOMPADDING", (0, 0), (-1, -1), 3), ("TOPPADDING", (0, 0), (-1, -1), 3),
                            ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#dddddd"))]))
    tot = Table([[Paragraph("Monto recibido", c)], [Paragraph(f"<b>{_lps(t['Monto_abonado'])}</b>", ParagraphStyle("m", fontName="Helvetica-Bold", fontSize=18, alignment=TA_CENTER, leading=22))]],
                colWidths=[None])
    tot.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 0.8, colors.black), ("LINEBELOW", (0, -1), (-1, -1), 0.8, colors.black)]))
    el += [tb, Spacer(1, 5 * mm), tot, Spacer(1, 6 * mm), Paragraph("Gracias por su pago · Conserve este comprobante", c)]
    doc.build(el)
    return buf.getvalue()
