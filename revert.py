import os
import re
import sys
import time
import getpass
from auth import iniciar_sesion
from audit import registrar, definir_usuario
from vault import abrir
from redact import ocultar
from tools import ROUTERS
from changes import conectar, respaldar, revertir
from flow import estado_ospf

PATRON = re.compile(r"backup-(R[1-4])-(\d{8})-(\d{6})\.cfg")


def listar(router):
    if not os.path.isdir("backups"):
        return []
    nombres = [n for n in os.listdir("backups")
               if (m := PATRON.fullmatch(n)) and m.group(1) == router]
    return sorted(nombres, reverse=True)[:10]


def legible(nombre):
    m = PATRON.fullmatch(nombre)
    f, h = m.group(2), m.group(3)
    return f"{f[:4]}-{f[4:6]}-{f[6:]} {h[:2]}:{h[2:4]}:{h[4:]}"


def main():
    usuario = iniciar_sesion()
    definir_usuario(usuario)
    registrar("login_ok")
    try:
        os.environ.update(abrir(getpass.getpass("Frase maestra: ")))
    except PermissionError as e:
        sys.exit(str(e))

    router = (sys.argv[1] if len(sys.argv) > 1 else input("Router (R1-R4): ")).strip().upper()
    if router not in ROUTERS:
        sys.exit("Router no válido")
    lista = listar(router)
    if not lista:
        sys.exit(f"No hay respaldos de {router}")

    print(f"\nRespaldos de {router} (hora del servidor, los más recientes primero):")
    for i, n in enumerate(lista, 1):
        print(f"  {i}) {legible(n)}   {n}")
    try:
        idx = int(input("Número de respaldo a restaurar: "))
        if not 1 <= idx <= len(lista):
            raise ValueError
    except ValueError:
        sys.exit("Selección no válida")
    elegido = lista[idx - 1]

    print(f"\nSe restaurará {router} al estado de {legible(elegido)}.")
    print("Ojo: esto deshace también cualquier cambio hecho después de ese respaldo.")
    print("Antes se guarda un respaldo del estado actual, para poder volver atrás.")
    registrar("reversion_manual_propuesta", router=router, respaldo=elegido)
    if input("¿Aprobar la restauración? (s/n): ").strip().lower() != "s":
        registrar("reversion_manual_rechazada", router=router, respaldo=elegido)
        print("Cancelado. No se tocó nada.")
        return

    registrar("reversion_manual_aprobada", router=router, respaldo=elegido)
    try:
        with conectar(router) as conn:
            previo = respaldar(conn, router)
            revertir(conn, elegido)
    except Exception as e:
        detalle = ocultar(str(e))
        registrar("error", router=router, fase="reversion_manual", detalle=detalle)
        sys.exit(f"Falló la restauración: {detalle}")
    registrar("reversion_manual", router=router, respaldo=elegido, respaldo_previo=previo)

    print("Restaurado. Esperando a que OSPF converja...")
    time.sleep(15)
    print("Vecinos OSPF FULL por router:", estado_ospf())

    if input("¿Guardar en startup-config? (s/n): ").strip().lower() == "s":
        with conectar(router) as conn:
            conn.send_command("write memory")
        registrar("guardado_manual", router=router)
        print("Guardado.")
    else:
        print("No se guardó: un reinicio del router volvería a la configuración anterior.")


if __name__ == "__main__":
    main()