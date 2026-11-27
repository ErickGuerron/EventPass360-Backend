"""XML de factura generado con ElementTree (nunca por concatenación de cadenas)."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from datetime import datetime

from src.domain.billing.money import format_amount
from src.domain.billing.snapshot import InvoiceSnapshot


def render_invoice_xml(numero: str, fecha: datetime, snapshot: InvoiceSnapshot) -> bytes:
    root = ET.Element("Factura")

    header = ET.SubElement(root, "Cabecera")
    _add(header, "Numero", numero)
    _add(header, "Fecha", fecha.isoformat(timespec="seconds"))
    _add(header, "CompraId", str(snapshot.compra_id))
    _add(header, "UsuarioId", str(snapshot.usuario_id))

    customer = ET.SubElement(root, "Cliente")
    _add(customer, "Nombre", snapshot.cliente.nombre)
    _add(customer, "Correo", snapshot.cliente.correo)

    details = ET.SubElement(root, "Detalle")
    for line in snapshot.lineas:
        item = ET.SubElement(details, "Linea")
        _add(item, "EventoNombre", line.evento_nombre)
        _add(item, "TipoNombre", line.tipo_nombre)
        _add(item, "Cantidad", str(line.cantidad))
        _add(item, "PrecioUnitario", format_amount(line.precio_unitario))
        _add(item, "Subtotal", format_amount(line.subtotal))

    totals = ET.SubElement(root, "Totales")
    _add(totals, "Subtotal", format_amount(snapshot.subtotal))
    _add(totals, "Descuento", format_amount(snapshot.descuento))
    _add(totals, "BaseImponible", format_amount(snapshot.base_imponible))
    _add(totals, "Iva", format_amount(snapshot.iva))
    _add(totals, "Total", format_amount(snapshot.total))

    return ET.tostring(root, encoding="UTF-8", xml_declaration=True)


def _add(parent: ET.Element, tag: str, text: str) -> None:
    ET.SubElement(parent, tag).text = text
