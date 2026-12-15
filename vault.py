import os
import json
import base64
from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

VAULT = "vault.enc"


def _clave(frase: str, salt: bytes) -> bytes:
    kdf = Scrypt(salt=salt, length=32, n=2**15, r=8, p=1)
    return base64.urlsafe_b64encode(kdf.derive(frase.encode()))


def crear(frase: str, datos: dict):
    salt = os.urandom(16)
    token = Fernet(_clave(frase, salt)).encrypt(json.dumps(datos).encode())
    with open(VAULT, "wb") as f:
        f.write(salt + token)
    os.chmod(VAULT, 0o600)


def abrir(frase: str) -> dict:
    with open(VAULT, "rb") as f:
        raw = f.read()
    salt, token = raw[:16], raw[16:]
    try:
        return json.loads(Fernet(_clave(frase, salt)).decrypt(token))
    except InvalidToken:
        raise PermissionError("Frase maestra incorrecta")