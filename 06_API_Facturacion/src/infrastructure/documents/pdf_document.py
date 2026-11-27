"""PDF de factura con ReportLab, generado desde el mismo snapshot que el XML.

Se usa pageCompression desactivada e invariant para que la salida sea reproducible y verificable.
El encabezado es textual: el repositorio no incluye un archivo de logotipo.
"""

from __future__ import annotations

from datetime import datetime
from io import BytesIO

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from src.domain.billing.money import format_amount
from src.domain.billing.snapshot import InvoiceSnapshot

_LEFT = 50
_TOP = 800
_BOTTOM = 80


def render_invoice_pdf(numero: str, fecha: datetime, snapshot: InvoiceSnapshot) -> bytes:
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4, pageCompression=0, invariant=1)
    pdf.setTitle(f"Factura {numero}")
    y = _TOP

    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawString(_LEFT, y, "EventPass 360")
    y -= 24
    pdf.setFont("Helvetica", 10)
    for label, value in (
        ("Número", numero),
        ("Fecha", fecha.isoformat(timespec="seconds")),
        ("Cliente", snapshot.cliente.nombre),
        ("Correo", snapshot.cliente.correo),
    ):
        pdf.drawString(_LEFT, y, f"{label}: {value}")
        y -= 14

    y -= 16
    pdf.setFont("Helvetica-Bold", 10)
    y = _draw_row(pdf, y, ("Evento", "Tipo", "Cant.", "Precio", "Importe"))
    pdf.setFont("Helvetica", 10)
    for line in snapshot.lineas:
        if y < _BOTTOM:
            pdf.showPage()
            pdf.setFont("Helvetica", 10)
            y = _TOP
        y = _draw_row(
            pdf,
            y,
            (
                line.evento_nombre,
                line.tipo_nombre,
                str(line.cantidad),
                format_amount(line.precio_unitario),
                format_amount(line.subtotal),
            ),
        )

    y -= 16
    for label, value in (
        ("Subtotal", snapshot.subtotal),
        ("Descuento", snapshot.descuento),
        ("Base imponible", snapshot.base_imponible),
        ("IVA (15%)", snapshot.iva),
        ("Total", snapshot.total),
    ):
        pdf.drawRightString(_LEFT + 430, y, f"{label}:")
        pdf.drawRightString(_LEFT + 480, y, format_amount(value))
        y -= 14

    pdf.save()
    return buffer.getvalue()


def _draw_row(pdf: canvas.Canvas, y: float, cells: tuple[str, ...]) -> float:
    columns = (_LEFT, _LEFT + 200, _LEFT + 300, _LEFT + 360, _LEFT + 430)
    for x, cell in zip(columns, cells, strict=True):
        pdf.drawString(x, y, cell)
    return y - 14
