"""Rutas GET /api/factura/<id>/xml y /pdf: binario con MIME y nombre seguro."""

from __future__ import annotations

from eventpass_common.auth import JwtVerifier
from flask import Blueprint, Response, request
from src.features.download_invoice.handler import DownloadInvoiceHandler
from src.web.security import authenticate


def create_download_invoice_blueprint(
    handler: DownloadInvoiceHandler, verifier: JwtVerifier | None
) -> Blueprint:
    blueprint = Blueprint("download_invoice", __name__)

    @blueprint.get("/api/factura/<int:invoice_id>/<any(xml,pdf):kind>")
    def download_invoice(invoice_id: int, kind: str):
        principal = authenticate(verifier, request.headers.get("Authorization"))
        document = handler.execute(invoice_id, principal, kind)
        return Response(
            document.content,
            mimetype=document.content_type,
            headers={
                "Content-Disposition": f'attachment; filename="{document.filename}"',
                "X-Content-Type-Options": "nosniff",
            },
        )

    return blueprint
