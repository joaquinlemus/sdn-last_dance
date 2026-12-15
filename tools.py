import os
from dotenv import load_dotenv
from netmiko import ConnectHandler
from redact import ocultar

load_dotenv()

ROUTERS = {
    "R1": "192.168.50.11",
    "R2": "192.168.50.22",
    "R3": "192.168.50.33",
    "R4": "192.168.50.44",
}

SHOW_PERMITIDOS = {
    "interfaces": "show ip interface brief",
    "rutas": "show ip route",
    "ospf_vecinos": "show ip ospf neighbor",
    "acls": "show access-lists",
    "protocolos": "show ip protocols",
    "ospf_config": "show running-config | section router ospf",
    "detalle_interfaces": "show ip interface",
}

def consultar(router: str, consulta: str) -> str:
    if router not in ROUTERS or consulta not in SHOW_PERMITIDOS:
        return "ERROR: consulta no permitida"
    with ConnectHandler(
        device_type="cisco_ios",
        host=ROUTERS[router],
        username="jocasta",
        password=os.environ["ROUTER_PASS"],
    ) as conn:
        salida = conn.send_command(SHOW_PERMITIDOS[consulta])
    salida = ocultar(salida)
    return salida if salida.strip() else "(sin salida: no hay datos para esta consulta)"
