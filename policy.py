import re

# Cada patrón debe coincidir con el comando COMPLETO (fullmatch).
PERMITIDOS = [
    r"interface Ethernet0/[1-3]",          # nunca Ethernet0/0 (gestión)
    r"ip address \d{1,3}(\.\d{1,3}){3} \d{1,3}(\.\d{1,3}){3}",
    r"no ip access-group \S+ (in|out)",
    r"ip access-group \S+ (in|out)",
    r"no ip access-list extended \S+",
    r"router ospf 1",
    r"(no )?network \d{1,3}(\.\d{1,3}){3} \d{1,3}(\.\d{1,3}){3} area 0",
    r"(no )?shutdown",
]

def validate(comandos: list[str]) -> tuple[bool, str]:
    if not comandos:
        return False, "No hay comandos que aplicar"
    for c in comandos:
        c = c.strip()
        if "\n" in c or "\r" in c or not any(re.fullmatch(p, c) for p in PERMITIDOS):
            return False, f"Comando no permitido: {c!r}"
    return True, "ok"
