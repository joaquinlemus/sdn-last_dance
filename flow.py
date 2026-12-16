import time
from tools import ROUTERS, consultar
from changes import aplicar, revertir, conectar
from audit import registrar
from redact import ocultar


def estado_ospf():
    """Cuántos vecinos FULL ve cada router."""
    return {r: consultar(r, "ospf_vecinos").count("FULL") for r in ROUTERS}


def verificar(comprobaciones):
    """Cada comprobación: {router, consulta, debe_contener | no_debe_contener}."""
    fallos = []
    for c in comprobaciones:
        salida = consultar(c["router"], c["consulta"])
        etiqueta = f"{c['router']}/{c['consulta']}"
        if salida.startswith("ERROR"):
            fallos.append(f"{etiqueta}: consulta no válida")
            continue
        if "debe_contener" in c and c["debe_contener"] not in salida:
            fallos.append(f"{etiqueta}: falta {c['debe_contener']!r}")
        if "no_debe_contener" in c and c["no_debe_contener"] in salida:
            fallos.append(f"{etiqueta}: sigue apareciendo {c['no_debe_contener']!r}")
    return fallos


def _revertir(router, nombre, motivos, espera):
    try:
        with conectar(router) as conn:
            revertir(conn, nombre)
    except Exception as e:
        detalle = ocultar(str(e))
        registrar("reversion_fallida", router=router, respaldo=nombre,
                  motivos=motivos, detalle=detalle)
        return {"resultado": "error_critico",
                "detalle": motivos + [f"la reversión falló: {detalle}"],
                "respaldo": nombre}
    registrar("reversion", router=router, respaldo=nombre, motivos=motivos)
    time.sleep(espera)
    try:
        ospf = estado_ospf()
    except Exception as e:
        ospf = f"no disponible: {ocultar(str(e))}"
    return {"resultado": "revertido", "detalle": motivos,
            "respaldo": nombre, "ospf_tras_reversion": ospf}


def ejecutar_cambio(router, comandos, comprobaciones, espera=15):
    try:
        antes = estado_ospf()
    except Exception as e:
        detalle = ocultar(str(e))
        registrar("error", router=router, fase="estado_previo", detalle=detalle)
        return {"resultado": "error", "detalle": f"no se aplicó nada: {detalle}",
                "respaldo": None}

    try:
        ok, motivo, nombre = aplicar(router, comandos)
    except Exception as e:                      # p. ej. fallo al respaldar
        detalle = ocultar(str(e))
        registrar("error", router=router, fase="aplicacion", detalle=detalle)
        return {"resultado": "error",
                "detalle": detalle + " (si el cambio llegó a aplicarse, restaura con revert.py)",
                "respaldo": None}

    registrar("aplicacion", router=router, comandos=comandos,
              ok=ok, detalle=motivo, respaldo=nombre)
    if not ok:
        return {"resultado": "rechazado", "detalle": motivo, "respaldo": nombre}

    fallos = []
    try:
        time.sleep(espera)                      # deja converger OSPF
        fallos = verificar(comprobaciones)
        despues = estado_ospf()
        for r in ROUTERS:
            if despues[r] < antes[r]:
                fallos.append(f"{r}: vecinos OSPF FULL bajaron de {antes[r]} a {despues[r]}")
    except Exception as e:                      # si no se puede verificar, se revierte
        fallos.append(f"la verificación no pudo completarse: {ocultar(str(e))}")

    if fallos:
        return _revertir(router, nombre, fallos, espera)

    try:
        with conectar(router) as conn:
            conn.send_command("write memory")   # solo se guarda si todo verificó
    except Exception as e:
        detalle = ocultar(str(e))
        registrar("error", router=router, fase="guardado", detalle=detalle, respaldo=nombre)
        return {"resultado": "error",
                "detalle": f"el cambio verificó pero no se pudo guardar: {detalle}",
                "respaldo": nombre}
    registrar("verificado_y_guardado", router=router, respaldo=nombre)
    return {"resultado": "exitoso", "detalle": [], "respaldo": nombre}