import os
import sys
import json
import time
import hmac
import hashlib
import getpass
from audit import registrar

USERS = "users.json"


def _hash(password: str, salt: bytes) -> str:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32).hex()


def _cargar() -> dict:
    if not os.path.exists(USERS):
        return {}
    with open(USERS) as f:
        return json.load(f)


def crear_usuario(usuario: str, password: str):
    datos = _cargar()
    salt = os.urandom(16)
    datos[usuario] = {"salt": salt.hex(), "hash": _hash(password, salt)}
    with open(USERS, "w") as f:
        json.dump(datos, f, indent=2)
    os.chmod(USERS, 0o600)


def verificar_credenciales(usuario: str, password: str) -> bool:
    u = _cargar().get(usuario)
    salt = bytes.fromhex(u["salt"]) if u else bytes(16)   # mismo trabajo exista o no
    candidato = _hash(password, salt)
    return u is not None and hmac.compare_digest(candidato, u["hash"])


def iniciar_sesion(intentos: int = 3) -> str:
    for _ in range(intentos):
        usuario = input("Usuario: ").strip()
        password = getpass.getpass("Contraseña: ")
        if verificar_credenciales(usuario, password):
            return usuario
        registrar("login_fallido", usuario_intentado=usuario[:32])
        time.sleep(1)
        print("Credenciales incorrectas.")
    registrar("login_bloqueado")
    sys.exit("Demasiados intentos fallidos.")