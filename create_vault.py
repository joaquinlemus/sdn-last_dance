import sys
import getpass
from vault import crear

router_pass = getpass.getpass("Contraseña de los routers: ")
api_key = getpass.getpass("API key de Anthropic: ")
f1 = getpass.getpass("Frase maestra (mín. 12 caracteres): ")
f2 = getpass.getpass("Repite la frase maestra: ")
if f1 != f2 or len(f1) < 12:
    sys.exit("Las frases no coinciden o son demasiado cortas")
crear(f1, {"ROUTER_PASS": router_pass, "ANTHROPIC_API_KEY": api_key})
print("vault.enc creado")