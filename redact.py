import os
import re

PATRONES = [
    # contraseñas, claves y comunidades SNMP en configuraciones
    (re.compile(r"(?i)\b(secret|password|key-string|authentication-key)\s+(\d\s+)?\S+"),
     r"\1 [OCULTO]"),
    (re.compile(r"(?i)\b(message-digest-key\s+\d+\s+md5)\s+(\d\s+)?\S+"), r"\1 [OCULTO]"),
    (re.compile(r"(?i)\b(snmp-server community)\s+\S+"), r"\1 [OCULTO]"),
    # hashes tipo $1$..., $5$..., $9$...
    (re.compile(r"\$\d\$[\w./$]+"), "[OCULTO]"),
    # claves de la API de Anthropic
    (re.compile(r"sk-ant-[\w-]+"), "[OCULTO]"),
]

def ocultar(texto: str) -> str:
    # la contraseña real de los routers, si apareciera tal cual
    clave = os.environ.get("ROUTER_PASS")
    if clave:
        texto = texto.replace(clave, "[OCULTO]")
    for patron, reemplazo in PATRONES:
        texto = patron.sub(reemplazo, texto)
    return texto
