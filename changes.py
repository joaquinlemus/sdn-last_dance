import os
import re
import datetime
from dotenv import load_dotenv
from netmiko import ConnectHandler
from tools import ROUTERS
from policy import validate

load_dotenv()
BACKUP_DIR = "backups"


def conectar(router):
    return ConnectHandler(
        device_type="cisco_ios", host=ROUTERS[router],
        username="jocasta", password=os.environ["ROUTER_PASS"],
    )


def respaldar(conn, router):
    ts = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    nombre = f"backup-{router}-{ts}.cfg"

    # 1) copia dentro del router (la usa configure replace)
    out = conn.send_command_timing(f"copy running-config unix:{nombre}")
    if "Destination filename" in out:
        out += conn.send_command_timing("\n")
    if "%Error" in out or "Invalid" in out:
        raise RuntimeError(f"No se pudo respaldar en el router: {out.strip()}")

    # 2) copia fuera del router, en el server
    os.makedirs(BACKUP_DIR, exist_ok=True)
    ruta = os.path.join(BACKUP_DIR, nombre)
    with open(ruta, "w") as f:
        f.write(conn.send_command("show running-config"))
    os.chmod(ruta, 0o600)
    return nombre


def revertir(conn, nombre):
    return conn.send_command_timing(
        f"configure replace unix:{nombre} force", read_timeout=90
    )


def aplicar(router, comandos):
    comandos = [c.strip() for c in comandos]     # se envía exactamente lo validado
    ok, motivo = validate(comandos)
    if not ok:
        return False, motivo, None

    with conectar(router) as conn:
        nombre = respaldar(conn, router)          # sin respaldo, no hay cambio
        salida = conn.send_config_set(comandos)
        if re.search(r"^% ", salida, re.M):       # IOS marca los errores con '%'
            revertir(conn, nombre)
            return False, f"IOS rechazó un comando; se revirtió: {salida.strip()}", nombre
    return True, "aplicado", nombre
