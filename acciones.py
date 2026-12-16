import contextlib
import os
import re
import signal
import time

import ui
from audit import registrar
from changes import conectar, respaldar, revertir
from flow import ejecutar_cambio, estado_ospf
from policy import validate
from redact import ocultar
from tools import ROUTERS

DEMO_INTERFAZ = "Ethernet0/1"                      # enlace OSPF de cada router
DEMO_VECINO = {"R1": "R2", "R2": "R1", "R3": "R4", "R4": "R3"}
PATRON = re.compile(r"backup-(R[1-4])-(\d{8})-(\d{6})\.cfg")
BASELINE = "baseline.cfg"


def _etiqueta(nombre):
    return "baseline: estado sano de referencia" if nombre == BASELINE else _legible(nombre)

@contextlib.contextmanager
def protegido():
    """Ignora Ctrl+C mientras se modifica un router, para no dejarlo a medias."""
    previo = signal.signal(signal.SIGINT, signal.SIG_IGN)
    try:
        yield
    finally:
        signal.signal(signal.SIGINT, previo)


def _router(router):
    if router is None:
        return ui.pedir_router(sorted(ROUTERS))
    if router not in ROUTERS:
        ui.info(f"Router no válido: {ocultar(str(router))[:32]}", "red")
        return None
    return router


def aplicar_aprobado(router, comandos, comprobaciones, origen="agente"):
    """Camino único para aplicar un cambio ya aprobado por una persona."""
    registrar("aprobado", router=router, origen=origen,
              comandos=[ocultar(c) for c in comandos])
    with protegido(), ui.ocupado("Aplicando: respaldo previo, cambio y verificación..."):
        r = ejecutar_cambio(router, comandos, comprobaciones)
    registrar("resultado", origen=origen, **r)
    ui.resultado(r)
    return r


def demo_rollback(router=None):
    router = _router(router)
    if not router:
        return
    comandos = [f"interface {DEMO_INTERFAZ}", "shutdown"]
    ok, motivo = validate(comandos)                # también la demo pasa por la política
    if not ok:
        ui.bloqueado(motivo)
        return
    p = {
        "router": router,
        "justificacion": (f"DEMO: tumba a propósito el enlace {router}-{DEMO_VECINO[router]} "
                          "para mostrar la reversión automática."),
        "comandos": comandos,
        "comprobaciones": [],
    }
    registrar("demo_propuesta", router=router, comandos=comandos)
    ui.cambio_propuesto(p)
    if not ui.aprobar():
        registrar("demo_rechazado", router=router)
        ui.info("No se aplicó nada.", "yellow")
        return
    aplicar_aprobado(router, comandos, [], origen="demo")


def _respaldos(router):
    if not os.path.isdir("backups"):
        return []
    nombres = [n for n in os.listdir("backups")
               if (m := PATRON.fullmatch(n)) and m.group(1) == router]
    return sorted(nombres, reverse=True)[:10]


def _legible(nombre):
    m = PATRON.fullmatch(nombre)
    f, h = m.group(2), m.group(3)
    return f"{f[:4]}-{f[4:6]}-{f[6:]} {h[:2]}:{h[2:4]}:{h[4:]}"


def restaurar(router=None):
    router = _router(router)
    if not router:
        return
    lista = _respaldos(router)
    filas = [(0, "baseline: estado sano de referencia", BASELINE)]
    filas += [(i, _legible(n), n) for i, n in enumerate(lista, 1)]
    ui.respaldos(router, filas)

    eleccion = ui.leer("Número a restaurar (0 = baseline, Enter cancela)")
    if not eleccion:
        ui.info("Cancelado.", "yellow")
        return
    if not eleccion.isdigit() or int(eleccion) > len(lista):
        ui.info("Selección no válida.", "red")
        return
    elegido = BASELINE if int(eleccion) == 0 else lista[int(eleccion) - 1]

    ui.advertencia(f"Se restaurará {router} al estado: {_etiqueta(elegido)}.\n"
                   "Esto deshace también cualquier cambio hecho después de ese punto.\n"
                   "Antes se guarda un respaldo del estado actual, para poder volver atrás.")
    registrar("reversion_manual_propuesta", router=router, respaldo=elegido)
    if not ui.aprobar("¿Aprobar la restauración?"):
        registrar("reversion_manual_rechazada", router=router, respaldo=elegido)
        ui.info("Cancelado. No se tocó nada.", "yellow")
        return

    registrar("reversion_manual_aprobada", router=router, respaldo=elegido)
    try:
        with protegido(), ui.ocupado(f"Restaurando {router}..."):
            with conectar(router) as conn:
                previo = respaldar(conn, router)
                revertir(conn, elegido)
    except Exception as e:
        detalle = ocultar(str(e))
        registrar("error", router=router, fase="reversion_manual", detalle=detalle)
        ui.info(f"Falló la restauración: {detalle}", "red")
        return
    registrar("reversion_manual", router=router, respaldo=elegido, respaldo_previo=previo)

    with ui.ocupado("Esperando a que OSPF converja..."):
        time.sleep(15)
        vecinos = estado_ospf()
    ui.estado(vecinos)

    if ui.aprobar("¿Guardar en startup-config?"):
        with protegido(), conectar(router) as conn:
            conn.send_command("write memory")
        registrar("guardado_manual", router=router)
        ui.info("Guardado.", "green")
    else:
        ui.info("No se guardó: un reinicio del router volvería a la configuración anterior.",
                "yellow")


def probar_politica():
    router = _router(None)
    if not router:
        return
    ui.info("Escribe los comandos, uno por línea. Línea vacía para terminar.")
    comandos = []
    while True:
        linea = ui.leer(">")
        if not linea:
            break
        comandos.append(linea)
    if not comandos:
        return

    ok, motivo = validate(comandos)
    registrar("prueba_politica", router=router, comandos=[ocultar(c) for c in comandos],
              permitido=ok, motivo=ocultar(motivo))
    if not ok:
        ui.bloqueado(motivo)
        return
    ui.info("✓ La política lo permite.", "green")

    p = {"router": router, "justificacion": "Prueba manual desde la consola.",
         "comandos": comandos, "comprobaciones": []}
    ui.cambio_propuesto(p)
    if not ui.aprobar():
        registrar("prueba_rechazada", router=router)
        ui.info("No se aplicó nada.", "yellow")
        return
    aplicar_aprobado(router, comandos, [], origen="prueba")