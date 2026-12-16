import copy
import pytest
from agent import propuesta_valida

VALIDA = {
    "router": "R1",
    "comandos": ["interface Ethernet0/3", "no ip access-group FILTRO-LAN in"],
    "justificacion": "La ACL FILTRO-LAN aplicada en entrada filtra el tráfico de VPC5.",
    "comprobaciones": [
        {"router": "R1", "consulta": "acls", "no_debe_contener": "FILTRO-LAN"},
    ],
}


def con(**cambios):
    p = copy.deepcopy(VALIDA)
    p.update(cambios)
    return p


def test_acepta_propuesta_valida():
    ok, _ = propuesta_valida(VALIDA)
    assert ok


@pytest.mark.parametrize("p", [
    con(router="R9"),
    con(router=None),
    con(comandos=[]),
    con(comandos="shutdown"),
    con(comandos=[1, 2]),
    con(justificacion=""),
    con(justificacion="texto <parameter name='x'>"),   # fuga de marcas del modelo
    con(justificacion="fin </invoke>"),
    con(comprobaciones=[]),
    con(comprobaciones=[{"router": "R1", "consulta": "acls"}]),                     # sin regla
    con(comprobaciones=[{"router": "R1", "consulta": "no_existe", "debe_contener": "x"}]),
    con(comprobaciones=[{"router": "R9", "consulta": "acls", "debe_contener": "x"}]),
])
def test_rechaza_propuestas_malformadas(p):
    ok, motivo = propuesta_valida(p)
    assert not ok
    assert motivo


def test_rechaza_propuesta_sin_campos():
    ok, _ = propuesta_valida({})
    assert not ok