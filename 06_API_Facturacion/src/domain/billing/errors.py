"""Errores de dominio de facturación; se traducen a 400 mediante eventpass_common."""

from eventpass_common.errors import BadRequestError


class BillingValidationError(BadRequestError):
    default_message = "Los importes de la factura no son válidos"
