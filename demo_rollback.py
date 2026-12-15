import os
import sys
import getpass
from auth import iniciar_sesion
from audit import registrar, definir_usuario
from vault import abrir
from flow import ejecutar_cambio

ROUTER = "R1"
COMANDOS = ["interface Ethernet0/1", "shutdown"]   # tumba el enlace R1-R2


def main():
    usuario = iniciar_sesion()
    definir_usuario(usuario)
    registrar("login_ok")
    try:
        os.environ.update(abrir(getpass.getpass("Frase maestra: ")))
    except PermissionError as e:
        sys.exit(str(e))

    print("\n=== DEMO: cambio dañino con reversión automática ===")
    print(f"Router : {ROUTER}")
    print("Comandos:")
    for c in COMANDOS:
        print(f"   {c}")
    print("Efecto esperado: cae el vecino OSPF de R1 con R2.\n")

    registrar("demo_propuesta", router=ROUTER, comandos=COMANDOS)
    if input("¿Aprobar este cambio? (s/n): ").strip().lower() != "s":
        registrar("demo_rechazado", router=ROUTER)
        print("Cambio rechazado. No se tocó nada.")
        return

    registrar("demo_aprobado", router=ROUTER)
    print("\nAplicando con respaldo previo y verificación posterior...")
    r = ejecutar_cambio(ROUTER, COMANDOS, [])
    registrar("demo_resultado", router=ROUTER, resultado=r.get("resultado"))

    print(f"\nResultado: {r.get('resultado')}")
    if r.get("resultado") == "revertido":
        print("La verificación detectó la caída de adyacencias y la red volvió al estado anterior.")


if __name__ == "__main__":
    main()