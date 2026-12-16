import os
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table
from rich.text import Text

from redact import ocultar

console = Console()

COLORES = {"exitoso": "green", "revertido": "yellow", "rechazado": "red",
           "error": "red", "error_critico": "bold red"}
TITULOS = {
    "exitoso": "✔ CAMBIO APLICADO Y VERIFICADO",
    "revertido": "↩ CAMBIO REVERTIDO AUTOMÁTICAMENTE",
    "rechazado": "✖ CAMBIO RECHAZADO POR EL ROUTER",
    "error": "✖ ERROR",
    "error_critico": "‼ ERROR CRÍTICO: LA REVERSIÓN FALLÓ",
}


def _tabla():
    t = Table.grid(padding=(0, 2))
    t.add_column(style="dim", no_wrap=True)
    t.add_column()
    return t


# ---------- entrada ----------

def leer_consulta():
    return console.input("\n[bold cyan]›[/] ").strip()


def leer(texto):
    return console.input(f"[bold]{texto}:[/] ").strip()


def pedir_router(opciones):
    while True:
        r = console.input(f"[bold]Router[/] ({'/'.join(opciones)}, Enter cancela): ").strip().upper()
        if not r:
            return None
        if r in opciones:
            return r
        info("Router no válido.", "red")


def aprobar(pregunta="¿Aprobar y aplicar?"):
    return Prompt.ask(f"\n[bold]{pregunta}[/]", choices=["s", "n"],
                      default="n", console=console) == "s"


# ---------- mensajes generales ----------

def info(texto, estilo="dim"):
    console.print(Text(texto, style=estilo))


def ocupado(mensaje):
    return console.status(Text(mensaje), spinner="dots")


def advertencia(texto):
    console.print(Panel(Text(texto), title="[bold yellow]Atención[/]", border_style="yellow"))


def bloqueado(motivo):
    console.print(Text(f"\n✗ BLOQUEADO por la política: {ocultar(str(motivo))}", style="bold red"))


def banner(usuario, modelo):
    t = _tabla()
    t.add_row("Usuario", Text(str(usuario), style="bold"))
    t.add_row("Modelo", Text(str(modelo), style="bold"))
    console.print()
    console.print(Panel(t, title="[bold]Sesión[/]", border_style="cyan"))


def ayuda():
    t = Table.grid(padding=(0, 2))
    t.add_column(no_wrap=True)
    t.add_column()
    filas = [
        ("texto libre", "Describe un síntoma o haz una pregunta; el agente diagnostica (ej.: VPC5 no llega a VPC6)"),
        ("/estado", "Vecinos OSPF de los cuatro routers (comprobación directa, sin IA)"),
        ("/demo [R1-R4]", "Aplica un cambio dañino a propósito y muestra la reversión automática"),
        ("/restaurar [R1-R4]", "Restaura un router desde uno de sus respaldos"),
        ("/modelo [haiku|sonnet]", "Muestra o cambia el modelo de IA que usa el agente"),
        ("/probar", "Prueba comandos escritos a mano contra la política de seguridad"),
        ("/ayuda", "Muestra esta ayuda"),
        ("/salir", "Cierra la sesión"),
    ]
    for cmd, texto in filas:
        t.add_row(Text(cmd, style="bold cyan"), Text(texto))
    console.print(Panel(t, title="Comandos", border_style="blue"))


# ---------- diagnóstico del agente ----------

def pensando(paso, texto):
    texto = " ".join(ocultar(texto).split())      # junta saltos de línea y espacios repetidos
    console.print()
    console.print(Text.assemble("💭 ", (f"[{paso}] ", "bold cyan"), (texto, "italic")))


def razonando():
    return console.status("[dim]El agente está pensando...[/]", spinner="dots")


def consultando(router, consulta):
    return console.status(
        Text.assemble((str(router), "bold cyan"), f" · {consulta}"), spinner="dots")


def consulta_hecha(router, consulta, lineas):
    console.print(Text.assemble(("  ✓ ", "green"), (str(router), "bold"),
                                f" · {consulta} ", (f"({lineas} líneas)", "dim")))


def propone(router, comandos):
    lista = comandos if isinstance(comandos, list) else [comandos]
    console.print(Text.assemble(("  ➜ propone cambio en ", "yellow"),
                                (str(router), "bold"),
                                ": " + ocultar("; ".join(str(c) for c in lista))))


def propuesta_aceptada():
    info("    ✓ cumple la política y sus comprobaciones detectan el fallo actual", "green")


def propuesta_rechazada(motivo):
    info(f"    ✗ rechazada por el sistema: {ocultar(str(motivo))}", "red")


def informe(texto):
    console.print()
    console.print(Panel(Markdown(ocultar(texto)), title="Informe del agente",
                        border_style="cyan"))


# ---------- cambios y resultados ----------

def cambio_propuesto(p):
    comps = []
    for c in p["comprobaciones"]:
        regla = (f"debe contener {c['debe_contener']!r}" if "debe_contener" in c
                 else f"no debe contener {c.get('no_debe_contener')!r}")
        comps.append(f"{c['router']}/{c['consulta']}: {regla}")
    t = _tabla()
    t.add_row("Router", Text(p["router"], style="bold"))
    t.add_row("Justificación", Text(ocultar(p["justificacion"])))
    t.add_row("Comandos", Text("\n".join(ocultar(c) for c in p["comandos"]), style="green"))
    t.add_row("Comprobaciones", Text("\n".join(comps) if comps else
                                     "ninguna propia; la guarda de OSPF vigila los vecinos"))
    console.print()
    console.print(Panel(t, title="[bold yellow]CAMBIO PROPUESTO[/]", border_style="yellow"))


def resultado(r):
    res = r.get("resultado", "error")
    color = COLORES.get(res, "red")
    t = _tabla()
    detalle = r.get("detalle")
    if detalle:
        lineas = detalle if isinstance(detalle, list) else [detalle]
        t.add_row("Detalle", Text("\n".join(ocultar(str(x)) for x in lineas)))
    if r.get("respaldo"):
        t.add_row("Respaldo", Text(str(r["respaldo"])))
    if r.get("ospf_tras_reversion"):
        t.add_row("OSPF tras revertir", Text(str(r["ospf_tras_reversion"])))
    cuerpo = t if t.row_count else Text("Sin más detalles.", style="dim")
    console.print()
    console.print(Panel(cuerpo, title=f"[bold {color}]{TITULOS.get(res, res.upper())}[/]",
                        border_style=color))


def estado(vecinos, esperado=2):
    t = Table(title="Estado OSPF (comprobación directa, sin IA)", title_justify="left")
    t.add_column("Router")
    t.add_column("Vecinos FULL", justify="right")
    t.add_column("Estado")
    for router, n in vecinos.items():
        ok = n >= esperado
        t.add_row(router, str(n),
                  Text("✔ ok" if ok else "⚠ revisar", style="green" if ok else "yellow"))
    console.print(t)


def respaldos(router, filas):
    t = Table(title=f"Respaldos de {router} (hora del servidor)", title_justify="left")
    t.add_column("#", justify="right")
    t.add_column("Fecha")
    t.add_column("Archivo", style="dim")
    for i, fecha, nombre in filas:
        t.add_row(str(i), fecha, nombre)
    console.print(t)

LOGO = [
    "     ██╗ ██████╗  ██████╗ █████╗ ███████╗████████╗ █████╗ ",
    "     ██║██╔═══██╗██╔════╝██╔══██╗██╔════╝╚══██╔══╝██╔══██╗",
    "     ██║██║   ██║██║     ███████║███████╗   ██║   ███████║",
    "██   ██║██║   ██║██║     ██╔══██║╚════██║   ██║   ██╔══██║",
    "╚█████╔╝╚██████╔╝╚██████╗██║  ██║███████║   ██║   ██║  ██║",
    " ╚════╝  ╚═════╝  ╚═════╝╚═╝  ╚═╝╚══════╝   ╚═╝   ╚═╝  ╚═╝",
]
DEGRADADO = ["#00ff9c", "#00f08a", "#00d878", "#00c066", "#00a855", "#008f44"]


def logo():
    """Limpia la pantalla (y el historial) y muestra el logo arriba del todo."""
    os.system("clear")
    console.print()
    for linea, color in zip(LOGO, DEGRADADO):
        console.print(Text(linea, style=f"bold {color}"), highlight=False)
    console.print(Text("  agente de IA para troubleshooting de redes  ·  SDN", style="green"))

def modelos(opciones, actual):
    t = Table(title="Modelos disponibles", title_justify="left")
    t.add_column("Alias")
    t.add_column("Modelo")
    t.add_column("Notas")
    t.add_column("")
    for alias, (modelo, nota) in opciones.items():
        t.add_row(alias, modelo, nota,
                  Text("● activo" if modelo == actual else "", style="green"))
    console.print(t)