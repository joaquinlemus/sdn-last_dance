import os
import sys
import anthropic
from dotenv import load_dotenv
from tools import consultar, ROUTERS, SHOW_PERMITIDOS

load_dotenv()
client = anthropic.Anthropic()
MODELO = os.environ.get("MODELO", "claude-haiku-5-5")
MAX_PASOS = 10

SYSTEM = (
    "Eres un agente de troubleshooting de redes. Recibes un síntoma y "
    "diagnosticas la causa usando SOLO la herramienta consultar_router. "
    "No inventes datos: basa cada conclusión en la salida de los equipos. "
    "Compara lo que ves contra el diseño esperado de abajo. "
    "Responde de forma concisa con causa probable, evidencia y corrección "
    "propuesta. No puedes aplicar cambios.\n\n"
    "DISEÑO ESPERADO DE LA RED:\n"
    "- OSPF proceso 1, área 0, en R1-R4. La red 192.168.50.0/24 es gestión "
    "(Ethernet0/0) y no entra en OSPF.\n"
    "- Enlaces: R1-R2 10.0.12.0/30 (e0/1), R1-R3 10.0.13.0/30 (e0/2), "
    "R2-R4 10.0.24.0/30 (R2 e0/2, R4 e0/2), R3-R4 10.0.34.0/30 (R3 e0/1, R4 e0/1).\n"
    "- LAN de VPC5: 192.168.10.0/24 en R1 e0/3 (gateway 192.168.10.1).\n"
    "- LAN de VPC6: 192.168.40.0/24 en R4 e0/3 (gateway 192.168.40.1).\n"
    "- No hay ACLs en el diseño base."
)

TOOLS = [{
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
}]

def diagnosticar(sintoma: str) -> str:
    mensajes = [{"role": "user", "content": sintoma}]
    for _ in range(MAX_PASOS):
        resp = client.messages.create(
            model=MODELO, max_tokens=4000,
            system=SYSTEM, tools=TOOLS, messages=mensajes,
        )
        mensajes.append({"role": "assistant", "content": resp.content})

        if resp.stop_reason != "tool_use":
            return "".join(b.text for b in resp.content if b.type == "text")

        resultados = []
        for b in resp.content:
            if b.type == "tool_use":
                print(f"  → {b.input}")
                salida = consultar(b.input.get("router"), b.input.get("consulta"))
                resultados.append({"type": "tool_result",
                                   "tool_use_id": b.id, "content": salida})
        mensajes.append({"role": "user", "content": resultados})
    return "Límite de pasos alcanzado sin conclusión."

if __name__ == "__main__":
    print(diagnosticar(" ".join(sys.argv[1:])))