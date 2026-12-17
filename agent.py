import os
import sys
import anthropic
import getpass
import ui
from vault import abrir
from dotenv import load_dotenv
from tools import consultar, ROUTERS, SHOW_PERMITIDOS
from policy import validate
from flow import verificar, estado_ospf
from auth import iniciar_sesion
from audit import registrar, definir_usuario
from redact import ocultar
from acciones import aplicar_aprobado, demo_rollback, restaurar, probar_politica

load_dotenv()
client = None   # se crea al arrancar, cuando la bóveda ya está abierta
MODELO = os.environ.get("MODELO", "claude-haiku-5-5")
MODELOS = {
    "haiku": ("claude-haiku-5-5", "rápido y barato; para ensayar"),
    "sonnet": ("claude-sonnet-5-5", "razona mejor; para grabar el video"),
}
MAX_PASOS = 10

SYSTEM = (
    "Eres un agente de troubleshooting de redes. Recibes un síntoma y "
    "diagnosticas la causa usando SOLO las herramientas disponibles. "
    "No inventes datos: basa cada conclusión en la salida de los equipos. "
    "Compara lo que ves contra el diseño esperado de abajo. "
    "Responde de forma concisa con causa probable y evidencia.\n"
    "REGLAS DE DIAGNÓSTICO:\n"
    "- Distingue hechos de inferencias. Solo afirma que algo falla si la "
    "evidencia lo demuestra. No puedes probar conectividad extremo a extremo "
    "desde un host: si no encuentras ninguna falla, di 'no encontré evidencia "
    "de fallas' e indica qué no pudiste verificar.\n"
    "- Una ACL definida pero no aplicada a ninguna interfaz no filtra tráfico. "
    "Los contadores de coincidencias son históricos y no prueban un bloqueo actual.\n"
    "- Si no hay una falla demostrada, NO llames a proponer_cambio.\n"
    "- Antes de cada llamada a una herramienta, escribe una frase breve "
    "(máximo 2 líneas) con la hipótesis que compruebas y qué esperas ver.\n"
    "- Propón UN solo cambio por consulta: el que ataque la causa principal del "
    "síntoma. Si hay más hallazgos, descríbelos en el informe; se tratarán después.\n"
    "- Las comprobaciones deben poder cumplirse después del cambio: no uses textos "
    "que aparezcan por otros motivos (por ejemplo, 'administratively down' en una "
    "salida donde hay interfaces sin usar siempre apagadas). Prefiere el vecino OSPF "
    "o la ruta concreta.\n"
    "Cuando conozcas la causa, llama a proponer_cambio con los comandos "
    "exactos de configuración y con comprobaciones de solo lectura que "
    "demuestren que el problema quedó resuelto. proponer_cambio NO aplica "
    "nada: una persona debe aprobarlo. Solo puedes proponer comandos sobre "
    "interfaces Ethernet0/1-3, ip address, ip access-group, router ospf 1, "
    "network, shutdown y 'no ip access-list extended <nombre>'. "
    "Nunca toques Ethernet0/0 (gestión).\n\n"
    "DISEÑO ESPERADO DE LA RED:\n"
    "- OSPF proceso 1, área 0, en R1-R4. La red 192.168.50.0/24 es gestión "
    "(Ethernet0/0) y no entra en OSPF.\n"
    "- Enlaces: R1-R2 10.0.12.0/30 (e0/1), R1-R3 10.0.13.0/30 (e0/2), "
    "R2-R4 10.0.24.0/30 (R2 e0/2, R4 e0/2), R3-R4 10.0.34.0/30 (R3 e0/1, R4 e0/1).\n"
    "- LAN de VPC5: 192.168.10.0/24 en R1 e0/3 (gateway 192.168.10.1).\n"
    "- LAN de VPC6: 192.168.40.0/24 en R4 e0/3 (gateway 192.168.40.1).\n"
    "- No hay ACLs en el diseño base."
)

TOOLS = [
    {
        "name": "consultar_router",
        "description": "Ejecuta una consulta de solo lectura en un router.",
        "input_schema": {
            "type": "object",
            "properties": {
                "router": {"type": "string", "enum": list(ROUTERS)},
                "consulta": {"type": "string", "enum": list(SHOW_PERMITIDOS)},
            },
            "required": ["router", "consulta"],
        },
    },
    {
        "name": "proponer_cambio",
        "description": ("Propone un cambio de configuración. NO lo aplica: "
                        "queda pendiente de aprobación humana."),
        "input_schema": {
            "type": "object",
            "properties": {
                "router": {"type": "string", "enum": list(ROUTERS)},
                "comandos": {"type": "array", "items": {"type": "string"}},
                "justificacion": {"type": "string"},
                "comprobaciones": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "router": {"type": "string", "enum": list(ROUTERS)},
                            "consulta": {"type": "string", "enum": list(SHOW_PERMITIDOS)},
                            "debe_contener": {"type": "string"},
                            "no_debe_contener": {"type": "string"},
                        },
                        "required": ["router", "consulta"],
                    },
                },
            },
            "required": ["router", "comandos", "justificacion", "comprobaciones"],
        },
    },
]


def propuesta_valida(p):
    """El schema no garantiza nada: se valida la estructura en código."""
    if p.get("router") not in ROUTERS:
        return False, "router inválido o ausente"
    cmds = p.get("comandos")
    if not isinstance(cmds, list) or not cmds or not all(isinstance(c, str) for c in cmds):
        return False, "comandos debe ser una lista de textos no vacía"
    just = p.get("justificacion")
    if not isinstance(just, str) or not just.strip():
        return False, "falta la justificación"
    if "<parameter" in just or "</" in just:
        return False, "la justificación contiene marcas de formato; escribe solo texto"
    comps = p.get("comprobaciones")
    if not isinstance(comps, list) or not comps:
        return False, "falta comprobaciones (lista no vacía)"
    for c in comps:
        if (not isinstance(c, dict) or c.get("router") not in ROUTERS
                or c.get("consulta") not in SHOW_PERMITIDOS):
            return False, "alguna comprobación tiene router o consulta no válidos"
        if "debe_contener" not in c and "no_debe_contener" not in c:
            return False, "cada comprobación necesita debe_contener o no_debe_contener"
    return True, "ok"


def diagnosticar(sintoma: str):
    registrar("sintoma", sintoma=ocultar(sintoma), modelo=MODELO)
    mensajes = [{"role": "user", "content": sintoma}]
    propuesta = None
    for paso in range(1, MAX_PASOS + 1):
        with ui.razonando():
            resp = client.messages.create(
                model=MODELO, max_tokens=4000,
                system=SYSTEM, tools=TOOLS, messages=mensajes,
            )
        mensajes.append({"role": "assistant", "content": resp.content})

        if resp.stop_reason != "tool_use":
            informe = "".join(b.text for b in resp.content if b.type == "text")
            return informe, propuesta

        for b in resp.content:                  # lo que el agente piensa antes de actuar
            if b.type == "text" and b.text.strip():
                ui.pensando(paso, b.text.strip())
                registrar("razonamiento", paso=paso, texto=ocultar(b.text.strip())[:1500])

        resultados = []
        for b in resp.content:
            if b.type != "tool_use":
                continue
            if b.name == "consultar_router":
                router, consulta = b.input.get("router"), b.input.get("consulta")
                registrar("consulta", router=router, consulta=consulta)
                with ui.consultando(router, consulta):
                    contenido = consultar(router, consulta)
                ui.consulta_hecha(router, consulta, len(contenido.splitlines()))
                resultados.append({"type": "tool_result", "tool_use_id": b.id,
                                   "content": contenido})
            elif b.name == "proponer_cambio":
                ui.propone(b.input.get("router"), b.input.get("comandos"))
                if propuesta is not None:
                    ok, motivo = False, ("ya hay una propuesta registrada en esta consulta; "
                                         "solo se tramita un cambio por vez. Menciona el "
                                         "resto de hallazgos en tu informe.")
                else:
                    ok, motivo = propuesta_valida(b.input)
                    if ok:
                        ok, motivo = validate(b.input["comandos"])
                    if ok and not verificar(b.input["comprobaciones"]):
                        ok, motivo = False, (
                            "ninguna comprobación falla en el estado actual, así que "
                            "no demuestran que el cambio arregle algo; reformúlalas "
                            "para que detecten el problema presente")
                if ok:
                    propuesta = b.input
                    ui.propuesta_aceptada()
                    registrar("propuesta", router=b.input.get("router"),
                              comandos=b.input.get("comandos"),
                              justificacion=b.input.get("justificacion"),
                              comprobaciones=b.input.get("comprobaciones"))
                    msg = "Propuesta registrada. Pendiente de aprobación humana."
                else:
                    ui.propuesta_rechazada(motivo)
                    registrar("propuesta_rechazada_por_politica",
                              router=b.input.get("router"),
                              comandos=b.input.get("comandos"), motivo=motivo)
                    if propuesta is not None:
                        msg = (f"Propuesta rechazada: {motivo}. No vuelvas a llamar a "
                               "proponer_cambio: termina con tu informe.")
                    else:
                        msg = (f"Propuesta rechazada: {motivo}. "
                               "Corrígela y vuelve a llamar a proponer_cambio.")
                resultados.append({"type": "tool_result", "tool_use_id": b.id,
                                   "content": msg, "is_error": not ok})
        mensajes.append({"role": "user", "content": resultados})
    return "Límite de pasos alcanzado sin conclusión.", propuesta


def pedir_aprobacion(p) -> bool:
    ui.cambio_propuesto(p)
    return ui.aprobar()


def atender(sintoma: str):
    informe, propuesta = diagnosticar(sintoma)
    ui.informe(informe)
    if not propuesta:
        return
    if pedir_aprobacion(propuesta):
        aplicar_aprobado(propuesta["router"], propuesta["comandos"],
                         propuesta["comprobaciones"], origen="agente")
    else:
        registrar("rechazado", router=propuesta["router"],
                  comandos=propuesta["comandos"])
        ui.info("Cambio NO aprobado. No se modificó nada.", "yellow")


def cambiar_modelo(arg):
    global MODELO
    if arg is None:
        ui.modelos(MODELOS, MODELO)
        arg = ui.leer("Modelo (haiku/sonnet, Enter cancela)")
        if not arg:
            return
    alias = arg.lower()
    if alias not in MODELOS:
        ui.info("Modelo no válido. Usa haiku o sonnet.", "red")
        return
    anterior, MODELO = MODELO, MODELOS[alias][0]
    registrar("modelo_cambiado", anterior=anterior, nuevo=MODELO)
    ui.info(f"Modelo cambiado: {anterior} → {MODELO}", "green")


def manejar_comando(entrada: str):
    partes = entrada.split()
    cmd = partes[0].lower()
    arg = partes[1].upper() if len(partes) > 1 else None
    registrar("comando", nombre=ocultar(cmd)[:32], argumento=ocultar(arg)[:32] if arg else None)
    if cmd == "/ayuda":
        ui.ayuda()
    elif cmd == "/estado":
        with ui.ocupado("Consultando vecinos OSPF en los cuatro routers..."):
            vecinos = estado_ospf()
        ui.estado(vecinos)
    elif cmd == "/demo":
        demo_rollback(arg)
    elif cmd == "/restaurar":
        restaurar(arg)
    elif cmd == "/probar":
        probar_politica()
    elif cmd == "/modelo":
        cambiar_modelo(arg)
    else:
        ui.info("Comando desconocido. Escribe /ayuda.", "red")


def consola(usuario: str, primera: str = ""):
    ui.logo()
    ui.banner(usuario, MODELO)
    ui.ayuda()
    pendiente = primera
    while True:
        if pendiente:
            entrada, pendiente = pendiente, ""
            ui.info(f"› {entrada}", "bold cyan")
        else:
            try:
                entrada = ui.leer_consulta()
            except (EOFError, KeyboardInterrupt):
                break
        if not entrada:
            continue
        if entrada.lower() in ("/salir", "/exit", "salir", "exit"):
            break
        try:
            if entrada.startswith("/"):
                manejar_comando(entrada)
            else:
                atender(entrada)
        except KeyboardInterrupt:
            ui.info("\nOperación cancelada.", "yellow")
        except Exception as e:                 # un fallo no debe tumbar la consola
            detalle = ocultar(str(e))
            registrar("error", fase="consola", detalle=detalle)
            ui.info(f"Error: {detalle}", "red")
    registrar("sesion_cerrada")
    ui.info("\nSesión cerrada.")


if __name__ == "__main__":
    usuario = iniciar_sesion()
    definir_usuario(usuario)
    registrar("login_ok")
    try:
        os.environ.update(abrir(getpass.getpass("Frase maestra: ")))
    except (PermissionError, FileNotFoundError) as e:
        sys.exit(f"No se pudo abrir la bóveda: {e}")
    client = anthropic.Anthropic()
    consola(usuario, " ".join(sys.argv[1:]))