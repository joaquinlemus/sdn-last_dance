import pytest
from policy import validate

VALIDOS = [
    ["interface Ethernet0/1", "shutdown"],
    ["interface Ethernet0/3", "ip address 192.168.10.1 255.255.255.0"],
    ["interface Ethernet0/3", "no ip access-group FILTRO-LAN in"],
    ["no ip access-list extended FILTRO-LAN"],
    ["router ospf 1", "network 192.168.40.0 0.0.0.255 area 0"],
]

BLOQUEADOS = [
    ["username hacker privilege 15 secret x"],
    ["enable secret x"],
    ["interface Ethernet0/0", "shutdown"],            # la gestión nunca se toca
    ["interface Ethernet0/4"],
    ["write erase"],
    ["reload"],
    ["end"],
    ["copy running-config tftp://10.0.0.1/x"],
    ["interface Ethernet0/3", "ip address 192.168.10.999 255.255.255.0"],   # octeto > 255
    ["interface Ethernet0/3", "ip address 192.168.10.1"],                   # falta máscara
    ["interface Ethernet0/1\nusername x secret y"],   # inyección con salto de línea
    ["interface Ethernet0/1", "shutdown", "write erase"],   # uno malo invalida la lista
    [],
]


@pytest.mark.parametrize("cmds", VALIDOS)
def test_permite_comandos_validos(cmds):
    ok, _ = validate(cmds)
    assert ok


@pytest.mark.parametrize("cmds", BLOQUEADOS)
def test_bloquea_comandos_no_permitidos(cmds):
    ok, motivo = validate(cmds)
    assert not ok
    assert motivo