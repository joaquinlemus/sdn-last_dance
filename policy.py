import re

OCTETO = r"(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)"      # 0-255
IP = rf"{OCTETO}(?:\.{OCTETO}){{3}}"

PERMITIDOS = [
    r"interface Ethernet0/[1-3]",          # nunca Ethernet0/0 (gestión)
    rf"ip address {IP} {IP}",
    r"no ip access-group \S+ (in|out)",
    r"ip access-group \S+ (in|out)",
    r"no ip access-list extended \S+",
    r"router ospf 1",
    rf"(no )?network {IP} {IP} area 0",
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
