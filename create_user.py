import sys
import getpass
from auth import crear_usuario

usuario = input("Nuevo usuario: ").strip()
p1 = getpass.getpass("Contraseña (mín. 10 caracteres): ")
p2 = getpass.getpass("Repite la contraseña: ")
if not usuario or p1 != p2 or len(p1) < 10:
    sys.exit("Usuario vacío, contraseñas distintas o demasiado cortas")
crear_usuario(usuario, p1)
print(f"Usuario {usuario} creado")