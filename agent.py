import os
import sys
import anthropic
from dotenv import load_dotenv
from tools import consultar, ROUTERS, SHOW_PERMITIDOS

load_dotenv()
client = anthropic.Anthropic()          # lee ANTHROPIC_API_KEY del entorno
MODELO = os.environ.get("MODELO", "claude-haiku-5-5")
MAX_PASOS = 10

SYSTEM = (
    "Eres un agente de troubleshooting de redes. Recibes un síntoma y "
    "diagnosticas la causa usando SOLO la herramienta consultar_router. "
    "No inventes datos: basa cada conclusión en la salida de los equipos. "
    "Responde con causa probable, evidencia y corrección propuesta. "
    "No puedes aplicar cambios."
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
            model=MODELO, max_tokens=1500,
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