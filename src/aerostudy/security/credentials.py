"""Online credentials, isolated from Moodle and configuration (ADR-006, ADR-057)."""

from __future__ import annotations

import sys
from collections.abc import Callable
from typing import Protocol, cast

from aerostudy.core.errors import AeroStudyError

SERVICE = "AeroStudy"
ACCOUNTS = ("openai", "anthropic")


class CredentialError(AeroStudyError):
    default_message_key = "online.vaultError"


class Vault(Protocol):
    def get_password(self, service: str, username: str, /) -> str | None: ...
    def set_password(self, service: str, username: str, password: str, /) -> None: ...
    def delete_password(self, service: str, username: str, /) -> None: ...


def windows_vault() -> Vault:
    if sys.platform != "win32":
        raise CredentialError()
    from keyring.backends.Windows import WinVaultKeyring

    vault = WinVaultKeyring()
    # Restrict persistence to this account on this computer, without roaming.
    vault.persist = "local machine"
    return cast(Vault, vault)


def valid_secret(value: str) -> bool:
    return (
        0 < len(value) <= 1024
        and value.isascii()
        and value.isprintable()
        and not any(c.isspace() for c in value)
    )


class Credentials:
    def __init__(self, factory: Callable[[], Vault] = windows_vault) -> None:
        self.factory = factory

    def _access(self, account: str, operation: str, secret: str = "") -> str | None:
        if account not in ACCOUNTS:
            raise CredentialError()
        try:
            vault = self.factory()
            if operation == "save":
                vault.set_password(SERVICE, account, secret)
            elif operation == "forget" and vault.get_password(SERVICE, account) is not None:
                vault.delete_password(SERVICE, account)
            return vault.get_password(SERVICE, account)
        except Exception:  # noqa: BLE001 - never include backend details in a traceback
            pass
        raise CredentialError()

    def read(self, account: str) -> str:
        value = self._access(account, "read")
        if not value or not valid_secret(value):
            raise CredentialError(message_key="online.missing")
        return value

    def save(self, account: str, secret: str) -> None:
        if not valid_secret(secret):
            raise CredentialError(message_key="online.invalid")
        if self._access(account, "save", secret) != secret:
            raise CredentialError()

    def forget(self, account: str) -> None:
        if self._access(account, "forget") is not None:
            raise CredentialError(message_key="online.deleteError")
