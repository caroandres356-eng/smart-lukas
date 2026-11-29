"""Cifrado simétrico (Fernet) de tokens con la llave CIFRADO_LLAVE."""
import os

from cryptography.fernet import Fernet, InvalidToken


class CifradoError(Exception):
    pass


def generar_llave() -> str:
    return Fernet.generate_key().decode()


def _fernet(llave: str | None) -> Fernet:
    llave = llave or os.getenv("CIFRADO_LLAVE", "")
    if not llave:
        raise CifradoError("Falta CIFRADO_LLAVE: no se pueden guardar tokens sin cifrar.")
    try:
        return Fernet(llave.encode())
    except ValueError as e:
        raise CifradoError("CIFRADO_LLAVE inválida (debe ser una llave Fernet).") from e


def cifrar(texto: str, llave: str | None = None) -> str:
    return _fernet(llave).encrypt(texto.encode()).decode()


def descifrar(cifrado: str, llave: str | None = None) -> str:
    try:
        return _fernet(llave).decrypt(cifrado.encode()).decode()
    except InvalidToken as e:
        raise CifradoError("No se pudo descifrar: llave incorrecta o dato dañado.") from e
