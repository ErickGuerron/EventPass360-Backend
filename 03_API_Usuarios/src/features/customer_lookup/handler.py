"""Caso de uso interno: datos de contacto de un cliente para emitir la factura de su compra."""

from __future__ import annotations

from eventpass_common.errors import NotFoundError

from src.ports import CustomerProfile, UserRepository


class CustomerLookupHandler:
    def __init__(self, users: UserRepository) -> None:
        self._users = users

    def get(self, user_id: int) -> CustomerProfile:
        profile = self._users.find_customer(user_id)
        if profile is None:
            raise NotFoundError()
        return profile
