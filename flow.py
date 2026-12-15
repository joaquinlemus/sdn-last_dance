import time
from tools import ROUTERS, consultar
from changes import aplicar, revertir, conectar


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


def ejecutar_cambio(router, comandos, comprobaciones, espera=40):
    antes = estado_ospf()
    ok, motivo, nombre = aplicar(router, comandos)
    if not ok:
        return {"resultado": "rechazado", "detalle": motivo, "respaldo": nombre}

    time.sleep(espera)                       # deja converger OSPF
    fallos = verificar(comprobaciones)
    despues = estado_ospf()
    for r in ROUTERS:
        if despues[r] < antes[r]:
            fallos.append(f"{r}: vecinos OSPF FULL bajaron de {antes[r]} a {despues[r]}")

    if fallos:
        with conectar(router) as conn:
            revertir(conn, nombre)
        time.sleep(espera)
        return {"resultado": "revertido", "detalle": fallos,
                "respaldo": nombre, "ospf_tras_reversion": estado_ospf()}

    with conectar(router) as conn:
        conn.send_command("write memory")    # solo se guarda si todo verificó
    return {"resultado": "exitoso", "detalle": [], "respaldo": nombre}