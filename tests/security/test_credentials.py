import pytest

from aerostudy.security.credentials import CredentialError, Credentials


class Memory:
    def __init__(self) -> None:
        self.values: dict[tuple[str, str], str] = {}
        self.stuck = False

    def get_password(self, service: str, username: str) -> str | None:
        return self.values.get((service, username))

    def set_password(self, service: str, username: str, password: str) -> None:
        if not self.stuck:
            self.values[service, username] = password

    def delete_password(self, service: str, username: str) -> None:
        if not self.stuck:
            del self.values[service, username]


def test_store_and_verify() -> None:
    vault = Memory()
    keys = Credentials(lambda: vault)
    keys.save("openai", "alpha")
    keys.save("anthropic", "beta")
    assert vault.values == {("AeroStudy", "openai"): "alpha", ("AeroStudy", "anthropic"): "beta"}
    vault.stuck = True
    with pytest.raises(CredentialError):
        keys.save("openai", "changed")
    with pytest.raises(CredentialError, match="CredentialError"):
        keys.forget("openai")
    vault.stuck = False
    keys.forget("openai")
    keys.forget("openai")
    assert keys.read("anthropic") == "beta"
    with pytest.raises(CredentialError):
        keys.read("openai")


@pytest.mark.parametrize("value", ["", "a b", "a\r\nb", "x" * 1025, "✓"])
def test_invalid(value: str) -> None:
    vault = Memory()
    with pytest.raises(CredentialError):
        Credentials(lambda: vault).save("openai", value)
    assert not vault.values


def test_backend_error_is_sanitized() -> None:
    def fail() -> Memory:
        raise RuntimeError("sensitive-marker")

    with pytest.raises(CredentialError) as err:
        Credentials(fail).read("anthropic")
    assert err.value.__context__ is None and "sensitive-marker" not in repr(err.value)


def test_windows_backend_uses_local_persistence() -> None:
    import sys

    if sys.platform != "win32":
        pytest.skip("Windows Credential Manager only")
    from aerostudy.security.credentials import windows_vault

    backend = windows_vault()
    assert type(backend).__name__ == "WinVaultKeyring"
    assert getattr(backend, "persist", None) == 2
