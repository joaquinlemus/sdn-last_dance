import os
import sys
import getpass
from auth import iniciar_sesion
from audit import registrar, definir_usuario
from vault import abrir
from redact import ocultar
from tools import ROUTERS
from policy import validate
from flow import ejecutar_cambio


def main():
    usuario = iniciar_sesion()
    definir_usuario(usuario)
    registrar("login_ok")

    router = input("Router (R1-R4): ").strip().upper()
    if router not in ROUTERS:
        sys.exit("Router no válido")

    print("Escribe los comandos, uno por línea. Línea vacía para terminar.")
    comandos = []
    while True:
        linea = input("> ").strip()
        if not linea:
            break
        comandos.append(linea)

    ok, motivo = validate(comandos)
    registrar("prueba_politica", router=router,
              comandos=[ocultar(c) for c in comandos], permitido=ok,
              motivo=ocultar(motivo))
    if not ok:
        print(f"\n✗ BLOQUEADO por la política: {ocultar(motivo)}")
        return
    print("\n✓ La política lo permite.")

    if input("¿Aprobar y aplicar en el router? (s/n): ").strip().lower() != "s":
        registrar("prueba_rechazada", router=router)
        print("No se aplicó nada.")
        return

    try:
        os.environ.update(abrir(getpass.getpass("Frase maestra: ")))
    except (PermissionError, FileNotFoundError) as e:
        sys.exit(f"No se pudo abrir la bóveda: {e}")

    print("\nAplicando con respaldo previo y verificación posterior...")
    r = ejecutar_cambio(router, comandos, [])
    registrar("resultado_prueba", router=router, resultado=r.get("resultado"))
    print(f"\nResultado: {r.get('resultado')}")
    if r.get("detalle"):
        print(f"Detalle: {r['detalle']}")


if __name__ == "__main__":
    main()