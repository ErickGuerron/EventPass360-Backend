"""XML y PDF se generan desde el mismo snapshot y comparten número y totales (RN-11, CP-15)."""

import xml.etree.ElementTree as ET

from src.infrastructure.documents.builder import build_invoice_documents
from tests.factories import ISSUED_AT, snapshot


def test_xml_is_well_formed_and_carries_number_and_totals():
    documents = build_invoice_documents("FAC-000000001", ISSUED_AT, snapshot())

    root = ET.fromstring(documents.xml)

    assert root.tag == "Factura"
    assert root.findtext("Cabecera/Numero") == "FAC-000000001"
    assert root.findtext("Cabecera/Fecha") == ISSUED_AT.isoformat(timespec="seconds")
    assert root.findtext("Cliente/Nombre") == "Ana Pérez"
    assert root.findtext("Detalle/Linea/EventoNombre") == "Rock Fest"
    assert root.findtext("Detalle/Linea/Cantidad") == "3"
    assert root.findtext("Totales/Subtotal") == "75.00"
    assert root.findtext("Totales/Descuento") == "3.75"
    assert root.findtext("Totales/BaseImponible") == "71.25"
    assert root.findtext("Totales/Iva") == "10.69"
    assert root.findtext("Totales/Total") == "81.94"


def test_xml_escapes_customer_name_instead_of_concatenating():
    documents = build_invoice_documents(
        "FAC-000000002", ISSUED_AT, snapshot(cliente_nombre='Ana <&> "Pérez"')
    )

    root = ET.fromstring(documents.xml)

    assert root.findtext("Cliente/Nombre") == 'Ana <&> "Pérez"'


def test_pdf_has_pdf_header_and_shows_same_number_and_totals():
    documents = build_invoice_documents("FAC-000000001", ISSUED_AT, snapshot())

    assert documents.pdf.startswith(b"%PDF-")
    for expected in (b"FAC-000000001", b"71.25", b"10.69", b"81.94"):
        assert expected in documents.pdf
